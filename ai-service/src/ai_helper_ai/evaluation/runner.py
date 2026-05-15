"""RAG baseline runner — corpus 인덱싱 + queries 검색 + 점수 산출.

설계:
- 컬렉션은 `eval_corpus` (config.COLLECTIONS 에 정의). startup ensure 가 만듦.
- 인덱싱은 ai-service 의 index_service 호출 (실 운영과 동일 경로 — 공정 baseline).
- 검색은 search_service 호출. RRF fusion / payload 자동 메타 모두 그대로.
- query 1개당 점수 산출 후 평균 = run-level metric.
- W6-2: ``run_ab`` 가 한 인덱싱 상태에서 rerank=False / True 두 번 측정 → 묶음 반환.
  pytest 1회 실행으로 baseline + reranker A/B 동시 수집.
"""

from __future__ import annotations

import asyncio
import re
from collections import Counter
from dataclasses import dataclass, field

from ai_helper_ai.evaluation.dataset import EvalDataset
from ai_helper_ai.evaluation.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from ai_helper_ai.schemas.agent import AgentRequest
from ai_helper_ai.schemas.ask import AskRequest
from ai_helper_ai.schemas.index import IndexItem, IndexRequest
from ai_helper_ai.schemas.search import SearchRequest
from ai_helper_ai.services import ask_service, index_service, search_service
from ai_helper_ai.services.agent import service as agent_service


@dataclass(frozen=True)
class QueryResult:
    query: str
    retrieved_ids: list[str]
    relevant_ids: list[str]
    recall_at_10: float
    ndcg_at_10: float
    mrr: float


@dataclass(frozen=True)
class EvalResult:
    label: str  # "baseline" / "rerank" — 보고서 캡션·로깅 키.
    collection: str
    num_corpus: int
    num_queries: int
    top_k: int
    avg_recall_at_10: float
    avg_ndcg_at_10: float
    avg_mrr: float
    per_query: list[QueryResult]


@dataclass(frozen=True)
class ABResult:
    """W6-2 A/B 묶음 — 한 인덱싱 상태에서 두 번 측정한 결과 페어."""

    baseline: EvalResult
    rerank: EvalResult


async def _run_queries(
    dataset: EvalDataset,
    collection: str,
    top_k: int,
    rerank: bool,
    label: str,
) -> EvalResult:
    """이미 인덱싱된 컬렉션에 대해 queries 만 실행 + 점수 집계."""
    per_query: list[QueryResult] = []
    for q in dataset.queries:
        res = await search_service.search(
            SearchRequest(
                collection=collection,
                query=q.query,
                top_k=top_k,
                rerank=rerank,
                # rerank_candidates 는 None → search_service 가 top_k×4 로 채움.
            )
        )
        retrieved = [hit.id for hit in res.hits]
        per_query.append(
            QueryResult(
                query=q.query,
                retrieved_ids=retrieved,
                relevant_ids=q.relevant_ids,
                recall_at_10=recall_at_k(retrieved, q.relevant_ids, 10),
                ndcg_at_10=ndcg_at_k(retrieved, q.relevant_ids, 10),
                mrr=reciprocal_rank(retrieved, q.relevant_ids),
            )
        )

    n = len(per_query) or 1  # divide-by-zero 가드.
    return EvalResult(
        label=label,
        collection=collection,
        num_corpus=len(dataset.corpus),
        num_queries=len(dataset.queries),
        top_k=top_k,
        avg_recall_at_10=sum(r.recall_at_10 for r in per_query) / n,
        avg_ndcg_at_10=sum(r.ndcg_at_10 for r in per_query) / n,
        avg_mrr=sum(r.mrr for r in per_query) / n,
        per_query=per_query,
    )


async def _index_corpus(dataset: EvalDataset, collection: str) -> None:
    items = [IndexItem(id=c.id, text=c.text, payload=c.payload) for c in dataset.corpus]
    await index_service.index(IndexRequest(collection=collection, items=items))


async def run_baseline(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> EvalResult:
    """W6-1D — retrieval-only baseline 단일 측정."""
    await _index_corpus(dataset, collection)
    return await _run_queries(dataset, collection, top_k, rerank=False, label="baseline")


async def run_ab(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> ABResult:
    """W6-2 — 같은 인덱싱 상태에서 rerank=False / True 두 번 측정.

    A/B 의미가 공정해지려면 동일 corpus·query·인덱싱 시점이어야 함 — 한 함수에서 묶음.
    """
    await _index_corpus(dataset, collection)
    baseline = await _run_queries(dataset, collection, top_k, rerank=False, label="baseline")
    rerank = await _run_queries(dataset, collection, top_k, rerank=True, label="rerank")
    return ABResult(baseline=baseline, rerank=rerank)


def run_baseline_sync(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> EvalResult:
    """동기 wrapper — pytest 의 동기 테스트에서도 호출 가능."""
    return asyncio.run(run_baseline(dataset, collection, top_k))


def run_ab_sync(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> ABResult:
    """동기 wrapper — pytest 의 동기 테스트에서도 호출 가능."""
    return asyncio.run(run_ab(dataset, collection, top_k))


# ===== W7 (b1) — D9 ask · W7 agent 평가 =====
# 같은 corpus / 같은 query 로 retrieval Δ 측정. agent 특유 메타(iterations, stopped_reason
# 분포, 한국어→영어 query 변환) 도 자동 측정.


# search_code tool 의 result_summary 형식에서 hit id 추출 — tools.py 의 lines.append 포맷:
# "[N] id={chunk_id} | function_id=... | score=..."
_SEARCH_HIT_ID_RE = re.compile(r"id=([^\s|]+)")

# 한국어→영어 변환 측정: query argument 가 ASCII-only 면 영어 변환됐다고 가정 (rough heuristic).
_ASCII_ONLY_RE = re.compile(r"^[\x00-\x7f]*$")


@dataclass(frozen=True)
class AgentQueryResult:
    query: str
    retrieved_ids: list[str]  # 평가용 — tool_calls 의 search_code result 에서 추출
    relevant_ids: list[str]
    recall_at_k: float
    ndcg_at_k: float
    mrr: float
    iterations: int
    stopped_reason: str
    num_tool_calls: int
    used_call_chain: bool  # tool_calls 에 get_call_chain 포함됐나
    # search_code 첫 호출 query 가 ASCII only 였나(한국어 변환 신호).
    query_arg_ascii_only: bool | None


@dataclass(frozen=True)
class AgentEvalResult:
    label: str  # "ask" / "agent"
    collection: str
    num_corpus: int
    num_queries: int
    top_k: int
    avg_recall: float
    avg_ndcg: float
    avg_mrr: float
    avg_iterations: float
    stopped_reason_dist: dict[str, int]
    query_arg_ascii_ratio: float  # NaN 가능 — agent 만
    per_query: list[AgentQueryResult] = field(default_factory=list)


def _extract_ids_from_search_summary(summary: str) -> list[str]:
    """search_code tool 의 result_summary 텍스트에서 hit id 들 추출 (순서 보존)."""
    return _SEARCH_HIT_ID_RE.findall(summary)


async def _run_ask_query(
    dataset: EvalDataset, collection: str, top_k: int
) -> AgentEvalResult:
    """D9 ask endpoint 평가 — chunks_in_context (LLM 이 본 청크) 로 retrieval metric."""
    per_query: list[AgentQueryResult] = []
    for q in dataset.queries:
        # rerank=True 로 켜서 W6-2 가치 반영 (D9 는 opt-in default False 지만 평가는 명시 on).
        res = await ask_service.ask(
            AskRequest(collection=collection, query=q.query, top_k=top_k, rerank=True)
        )
        retrieved = res.chunks_in_context  # citations 의 prefix.
        per_query.append(
            AgentQueryResult(
                query=q.query,
                retrieved_ids=retrieved,
                relevant_ids=q.relevant_ids,
                recall_at_k=recall_at_k(retrieved, q.relevant_ids, top_k),
                ndcg_at_k=ndcg_at_k(retrieved, q.relevant_ids, top_k),
                mrr=reciprocal_rank(retrieved, q.relevant_ids),
                iterations=0,  # ask 는 loop 없음
                stopped_reason="completed",  # 항상 단일 LLM 호출
                num_tool_calls=0,
                used_call_chain=False,
                query_arg_ascii_only=None,  # ask 는 LLM 이 query 변환 안 함 — N/A
            )
        )
    return _aggregate(
        per_query,
        label="ask",
        collection=collection,
        num_corpus=len(dataset.corpus),
        top_k=top_k,
    )


async def _run_agent_query(
    dataset: EvalDataset, collection: str, top_k: int, max_iterations: int = 5
) -> AgentEvalResult:
    """W7 agent endpoint 평가 — tool_calls 의 search_code result 에서 id 추출."""
    per_query: list[AgentQueryResult] = []
    for q in dataset.queries:
        res = await agent_service.run(
            AgentRequest(
                collection=collection,
                query=q.query,
                max_iterations=max_iterations,
                include_reasoning=False,
            )
        )

        # search_code 호출의 result_summary 에서 hit id 모음 (호출 순서대로 dedupe).
        seen: set[str] = set()
        retrieved: list[str] = []
        search_calls = [tc for tc in res.tool_calls if tc.tool_name == "search_code"]
        for tc in search_calls:
            for hid in _extract_ids_from_search_summary(tc.result_summary):
                if hid not in seen:
                    seen.add(hid)
                    retrieved.append(hid)

        # 첫 search_code 호출의 query argument — 한국어→영어 변환 신호.
        query_arg_ascii: bool | None = None
        if search_calls:
            first_query = str(search_calls[0].arguments.get("query", ""))
            query_arg_ascii = bool(_ASCII_ONLY_RE.match(first_query))

        per_query.append(
            AgentQueryResult(
                query=q.query,
                retrieved_ids=retrieved,
                relevant_ids=q.relevant_ids,
                recall_at_k=recall_at_k(retrieved, q.relevant_ids, top_k),
                ndcg_at_k=ndcg_at_k(retrieved, q.relevant_ids, top_k),
                mrr=reciprocal_rank(retrieved, q.relevant_ids),
                iterations=res.iterations,
                stopped_reason=res.stopped_reason.value,
                num_tool_calls=len(res.tool_calls),
                used_call_chain=any(tc.tool_name == "get_call_chain" for tc in res.tool_calls),
                query_arg_ascii_only=query_arg_ascii,
            )
        )
    return _aggregate(
        per_query, label="agent", collection=collection, num_corpus=len(dataset.corpus), top_k=top_k
    )


def _aggregate(
    per_query: list[AgentQueryResult],
    *,
    label: str,
    collection: str,
    num_corpus: int,
    top_k: int,
) -> AgentEvalResult:
    n = len(per_query) or 1
    stopped_dist = Counter(r.stopped_reason for r in per_query)
    # query_arg_ascii_only 는 None 가능(ask 의 경우 전부 None) — 측정 불가 시 NaN 으로 보고.
    ascii_samples = [
        r.query_arg_ascii_only for r in per_query if r.query_arg_ascii_only is not None
    ]
    ascii_ratio = (
        sum(1 for v in ascii_samples if v) / len(ascii_samples) if ascii_samples else float("nan")
    )
    return AgentEvalResult(
        label=label,
        collection=collection,
        num_corpus=num_corpus,
        num_queries=len(per_query),
        top_k=top_k,
        avg_recall=sum(r.recall_at_k for r in per_query) / n,
        avg_ndcg=sum(r.ndcg_at_k for r in per_query) / n,
        avg_mrr=sum(r.mrr for r in per_query) / n,
        avg_iterations=sum(r.iterations for r in per_query) / n,
        stopped_reason_dist=dict(stopped_dist),
        query_arg_ascii_ratio=ascii_ratio,
        per_query=per_query,
    )


@dataclass(frozen=True)
class ThreeWayEvalResult:
    """retrieval baseline(W6-1D rerank on) + ask(D9) + agent(W7) 동시 측정."""

    baseline_rerank: EvalResult  # W6-1D 와 동일 형식 (rerank=True)
    ask: AgentEvalResult
    agent: AgentEvalResult


async def run_three_way(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
    max_iterations: int = 5,
) -> ThreeWayEvalResult:
    """한 인덱싱 상태에서 baseline / ask / agent 세 번 측정 — A/B/C 공정성."""
    await _index_corpus(dataset, collection)
    baseline = await _run_queries(dataset, collection, top_k, rerank=True, label="baseline_rerank")
    ask = await _run_ask_query(dataset, collection, top_k)
    agent = await _run_agent_query(dataset, collection, top_k, max_iterations=max_iterations)
    return ThreeWayEvalResult(baseline_rerank=baseline, ask=ask, agent=agent)


def run_three_way_sync(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
    max_iterations: int = 5,
) -> ThreeWayEvalResult:
    return asyncio.run(run_three_way(dataset, collection, top_k, max_iterations))


# ===== W7 (b2) — agentic 시나리오 평가 =====
# w7_dataset.W7EvalDataset 입력. multi-hop metric:
#   - retrieval_recall: chunks_in_context (search_code 회수) 가 relevant_ids 포함률
#   - multi_hop_recall: search + call_chain 의 모든 candidate set 의 relevant_ids 포함률
#   - tool_pattern_match: agent 가 expected_tool_pattern 의 필수 호출 했나
# Tier 별 정성 분석 위주 — 5개 query 라 통계 일반화는 (b3) 시점.

from ai_helper_ai.evaluation.w7_dataset import (  # noqa: E402 — 순환 import 회피용 lazy 위치.
    W7EvalDataset,
)

# get_call_chain tool 의 result_summary 형식: "  - {caller} → {callee} [kind=..., resolved=...]"
# 양쪽 fqId 모두 추출 (multi_hop_recall 의 candidate set).
_CALL_CHAIN_FQID_RE = re.compile(r"^\s+-\s+(\S+)\s+→\s+(\S+)\s+\[", re.MULTILINE)


def _classify_actual_tool_pattern(tool_calls: list) -> str:
    """agent 의 tool_calls trace 에서 실제 호출 패턴 분류.

    Returns:
        "search_only" / "search+callers" / "search+callees" / "search+both" / "no_search".
    """
    has_search = any(tc.tool_name == "search_code" for tc in tool_calls)
    chain_dirs: set[str] = set()
    for tc in tool_calls:
        if tc.tool_name == "get_call_chain":
            d = tc.arguments.get("direction", "both")
            chain_dirs.add(d)

    if not has_search:
        return "no_search"
    if not chain_dirs:
        return "search_only"
    # "both" 가 있거나 callers + callees 둘 다 호출 → "search+both"
    if "both" in chain_dirs or ("callers" in chain_dirs and "callees" in chain_dirs):
        return "search+both"
    if "callers" in chain_dirs:
        return "search+callers"
    if "callees" in chain_dirs:
        return "search+callees"
    return "search_only"  # fallback


def _pattern_satisfies_expected(actual: str, expected: str) -> bool:
    """actual 이 expected 의 필수 호출을 모두 했는지. 더 호출은 OK (subset 비교)."""
    if expected == actual:
        return True
    # search+both 는 callers / callees 둘 다 만족.
    return actual == "search+both" and expected in {"search+callers", "search+callees"}


def _extract_call_chain_fqids(summary: str) -> list[str]:
    """get_call_chain result_summary 에서 caller/callee fqId 모두 추출."""
    ids: list[str] = []
    for m in _CALL_CHAIN_FQID_RE.finditer(summary):
        ids.extend([m.group(1), m.group(2)])
    return ids


def _function_id_to_chunk_id(function_id: str) -> str:
    """W4 call graph fqId → W6-1C-1 청크 자연 키 (tools.chunk_id_to_function_id 역방향)."""
    return f"java_method:{function_id}"


@dataclass(frozen=True)
class W7AgentQueryResult:
    tier: int
    query: str
    expected_tool_pattern: str
    actual_tool_pattern: str
    pattern_match: bool
    retrieved_ids: list[str]  # search_code 회수 (chunks_in_context 가 비면 trace 파싱)
    call_chain_candidates: list[str]  # call_chain 에서 추가로 들어온 청크 id 후보
    relevant_ids: list[str]
    retrieval_recall: float  # retrieved_ids ∩ relevant 비율
    multi_hop_recall: float  # (retrieved + call_chain) ∩ relevant 비율
    iterations: int
    stopped_reason: str
    num_tool_calls: int


@dataclass(frozen=True)
class W7EvalSummary:
    num_queries: int
    avg_retrieval_recall: float
    avg_multi_hop_recall: float
    pattern_match_count: int
    pattern_match_rate: float
    avg_iterations: float
    stopped_reason_dist: dict[str, int]
    per_query: list[W7AgentQueryResult]


async def _index_w7_corpus(dataset: W7EvalDataset, collection: str) -> None:
    items = [IndexItem(id=c.id, text=c.text, payload=c.payload) for c in dataset.corpus]
    await index_service.index(IndexRequest(collection=collection, items=items))


async def run_w7_agentic_eval(
    dataset: W7EvalDataset,
    collection: str = "w7_corpus",
    top_k: int = 5,
    max_iterations: int = 5,
) -> W7EvalSummary:
    """w7_corpus 인덱싱 + 5 query 에 agent 호출 + metric 집계.

    호출자가 backend get_call_chain 을 monkey-patch (fixture 단계) 했다고 가정 —
    이 함수는 인덱싱·평가만 담당. fixture / patch 는 test 계층.
    """
    await _index_w7_corpus(dataset, collection)

    per_query: list[W7AgentQueryResult] = []
    for q in dataset.queries:
        res = await agent_service.run(
            AgentRequest(
                collection=collection,
                query=q.query,
                max_iterations=max_iterations,
                include_reasoning=False,
            )
        )

        # search_code 회수 — tool_calls 의 result_summary 파싱.
        retrieved: list[str] = []
        seen: set[str] = set()
        for tc in res.tool_calls:
            if tc.tool_name == "search_code":
                for hid in _SEARCH_HIT_ID_RE.findall(tc.result_summary):
                    if hid not in seen:
                        seen.add(hid)
                        retrieved.append(hid)

        # call_chain 후보 — fqId → chunk_id 변환.
        chain_ids: list[str] = []
        chain_seen: set[str] = set()
        for tc in res.tool_calls:
            if tc.tool_name == "get_call_chain":
                for fqid in _extract_call_chain_fqids(tc.result_summary):
                    cid = _function_id_to_chunk_id(fqid)
                    if cid not in chain_seen:
                        chain_seen.add(cid)
                        chain_ids.append(cid)

        actual_pattern = _classify_actual_tool_pattern(res.tool_calls)
        pattern_ok = _pattern_satisfies_expected(actual_pattern, q.expected_tool_pattern)

        relevant_set = set(q.relevant_ids)
        retrieval_recall = (
            len(relevant_set & set(retrieved)) / len(relevant_set) if relevant_set else 0.0
        )
        multi_hop_recall = (
            len(relevant_set & (set(retrieved) | set(chain_ids))) / len(relevant_set)
            if relevant_set
            else 0.0
        )

        per_query.append(
            W7AgentQueryResult(
                tier=q.tier,
                query=q.query,
                expected_tool_pattern=q.expected_tool_pattern,
                actual_tool_pattern=actual_pattern,
                pattern_match=pattern_ok,
                retrieved_ids=retrieved,
                call_chain_candidates=chain_ids,
                relevant_ids=q.relevant_ids,
                retrieval_recall=retrieval_recall,
                multi_hop_recall=multi_hop_recall,
                iterations=res.iterations,
                stopped_reason=res.stopped_reason.value,
                num_tool_calls=len(res.tool_calls),
            )
        )

    n = len(per_query) or 1
    stopped_dist = Counter(r.stopped_reason for r in per_query)
    pattern_match_count = sum(1 for r in per_query if r.pattern_match)
    return W7EvalSummary(
        num_queries=len(per_query),
        avg_retrieval_recall=sum(r.retrieval_recall for r in per_query) / n,
        avg_multi_hop_recall=sum(r.multi_hop_recall for r in per_query) / n,
        pattern_match_count=pattern_match_count,
        pattern_match_rate=pattern_match_count / n,
        avg_iterations=sum(r.iterations for r in per_query) / n,
        stopped_reason_dist=dict(stopped_dist),
        per_query=per_query,
    )


def run_w7_agentic_eval_sync(
    dataset: W7EvalDataset,
    collection: str = "w7_corpus",
    top_k: int = 5,
    max_iterations: int = 5,
) -> W7EvalSummary:
    return asyncio.run(run_w7_agentic_eval(dataset, collection, top_k, max_iterations))
