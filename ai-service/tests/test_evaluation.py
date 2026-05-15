"""RAG 평가 — W6-1D baseline + W6-2 reranker A/B 동시 측정.

전제: Qdrant 띄움 + bge-m3 + bge-reranker-v2-m3 캐시.
실행: ``pytest -m eval -v -s`` (-s 로 점수 출력 보임).

임계값 assertion 없음 — baseline·A/B 측정·기록이 목적.
한 인덱싱 상태에서 rerank=False / True 두 번 측정 → A/B 공정성 보존.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_helper_ai.evaluation.dataset import load_dataset
from ai_helper_ai.evaluation.runner import (
    AgentEvalResult,
    EvalResult,
    run_ab_sync,
    run_three_way_sync,
    run_w7_agentic_eval_sync,
)
from ai_helper_ai.evaluation.w7_dataset import (
    check_dataset_java_consistency,
    find_callees,
    find_callers,
    load_w7_dataset,
)
from ai_helper_ai.vectorstore.qdrant import (
    ensure_collections,
    get_client,
    reset_client_for_test,
)

pytestmark = [pytest.mark.eval, pytest.mark.embedding, pytest.mark.qdrant]

_COLLECTION = "eval_corpus"
_DATASET_PATH = Path(__file__).parent / "eval" / "dataset.json"


@pytest.fixture(scope="module", autouse=True)
def _ensure_eval_collection() -> None:
    # conftest 가 ensure 를 꺼뒀으니, 이 모듈에서 직접 ensure.
    os.environ["QDRANT_AUTO_ENSURE"] = "true"
    reset_client_for_test()
    ensure_collections()


@pytest.fixture(scope="module", autouse=True)
def _cleanup_eval_collection(_ensure_eval_collection: None):
    yield
    # 평가 끝나면 eval_corpus 비움 — 같은 dataset 으로 매번 깨끗 baseline.
    from qdrant_client.http.models import Filter, FilterSelector

    client = get_client()
    client.delete(
        collection_name=_COLLECTION,
        points_selector=FilterSelector(filter=Filter(must=[])),
    )


def _print_result(r: EvalResult) -> None:
    print(f"\n[{r.label}] corpus={r.num_corpus} queries={r.num_queries} top_k={r.top_k}")
    print(
        f"  avg Recall@10: {r.avg_recall_at_10:.4f}  "
        f"nDCG@10: {r.avg_ndcg_at_10:.4f}  MRR: {r.avg_mrr:.4f}"
    )


def _print_per_query_compare(baseline: EvalResult, rerank: EvalResult) -> None:
    """A/B per-query 비교 — 같은 query 의 점수 변화 가시화."""
    print("\nper query — baseline → rerank (Δ):")
    by_q_base = {r.query: r for r in baseline.per_query}
    by_q_rerk = {r.query: r for r in rerank.per_query}
    for q in by_q_base:
        b = by_q_base[q]
        r = by_q_rerk.get(q)
        if r is None:
            continue
        d_recall = r.recall_at_10 - b.recall_at_10
        d_ndcg = r.ndcg_at_10 - b.ndcg_at_10
        d_mrr = r.mrr - b.mrr
        marker = "↑" if (d_ndcg > 0 or d_mrr > 0) else ("↓" if (d_ndcg < 0 or d_mrr < 0) else "=")
        print(
            f"  {marker} R={b.recall_at_10:.2f}→{r.recall_at_10:.2f}({d_recall:+.2f}) "
            f"nDCG={b.ndcg_at_10:.2f}→{r.ndcg_at_10:.2f}({d_ndcg:+.2f}) "
            f"MRR={b.mrr:.2f}→{r.mrr:.2f}({d_mrr:+.2f}) | {q}"
        )


def test_ab_baseline_vs_rerank() -> None:
    dataset = load_dataset(_DATASET_PATH)
    ab = run_ab_sync(dataset, collection=_COLLECTION, top_k=10)

    print("\n" + "=" * 78)
    print("W6-2 A/B — bge-m3 RRF (baseline) vs +bge-reranker-v2-m3 (rerank)")
    print("=" * 78)
    _print_result(ab.baseline)
    _print_result(ab.rerank)

    # 요약 Δ
    print("\n" + "-" * 78)
    print(
        f"Δ avg Recall@10: {ab.rerank.avg_recall_at_10 - ab.baseline.avg_recall_at_10:+.4f}"
    )
    print(
        f"Δ avg nDCG@10:   {ab.rerank.avg_ndcg_at_10 - ab.baseline.avg_ndcg_at_10:+.4f}"
    )
    print(
        f"Δ avg MRR:       {ab.rerank.avg_mrr - ab.baseline.avg_mrr:+.4f}"
    )

    _print_per_query_compare(ab.baseline, ab.rerank)
    print("=" * 78)

    # 형식 sanity 만 — 임계값 assertion 없음 (점수 측정·기록이 목적).
    assert ab.baseline.num_corpus > 0
    assert ab.rerank.num_corpus == ab.baseline.num_corpus
    assert ab.baseline.num_queries == ab.rerank.num_queries
    for r in (ab.baseline, ab.rerank):
        assert 0.0 <= r.avg_recall_at_10 <= 1.0
        assert 0.0 <= r.avg_ndcg_at_10 <= 1.0
        assert 0.0 <= r.avg_mrr <= 1.0


def _print_agent_result(r: AgentEvalResult) -> None:
    print(f"\n[{r.label}] corpus={r.num_corpus} queries={r.num_queries} top_k={r.top_k}")
    print(
        f"  avg Recall@{r.top_k}: {r.avg_recall:.4f}  "
        f"nDCG@{r.top_k}: {r.avg_ndcg:.4f}  MRR: {r.avg_mrr:.4f}"
    )
    is_nan = r.query_arg_ascii_ratio != r.query_arg_ascii_ratio
    ascii_part = "N/A" if is_nan else f"{r.query_arg_ascii_ratio:.2%}"
    print(
        f"  avg iterations: {r.avg_iterations:.2f}  "
        f"stopped: {r.stopped_reason_dist}  "
        f"query→ASCII: {ascii_part}"
    )


def test_three_way_baseline_ask_agent() -> None:
    """W7 (b1) — 동일 dataset / 동일 인덱싱 상태에서 3way 측정.

    1) baseline_rerank — W6-2 rerank on, retrieval-only.
    2) ask (D9) — 단순 RAG (rerank on), chunks_in_context 로 retrieval metric.
    3) agent (W7) — multi-turn tool loop. tool_calls 의 search_code result 에서 hit id 추출.
    """
    dataset = load_dataset(_DATASET_PATH)
    res = run_three_way_sync(dataset, collection=_COLLECTION, top_k=10, max_iterations=5)

    print("\n" + "=" * 78)
    print("W7 (b1) 3way — baseline(rerank) vs ask(D9) vs agent(W7)")
    print("=" * 78)
    _print_result(res.baseline_rerank)
    _print_agent_result(res.ask)
    _print_agent_result(res.agent)

    # Δ 표 — baseline_rerank 대비.
    print("\n" + "-" * 78)
    b = res.baseline_rerank
    for label, r in (("ask", res.ask), ("agent", res.agent)):
        print(
            f"Δ {label} vs baseline_rerank: "
            f"Recall {r.avg_recall - b.avg_recall_at_10:+.4f} / "
            f"nDCG {r.avg_ndcg - b.avg_ndcg_at_10:+.4f} / "
            f"MRR {r.avg_mrr - b.avg_mrr:+.4f}"
        )

    # 한국어→영어 변환 운영 부채 측정.
    print("\n한국어 query → search_code argument ASCII ratio (agent only):")
    print(f"  agent: {res.agent.query_arg_ascii_ratio:.2%}")
    print("  (ratio 가 높을수록 LLM 이 query 를 영어로 변환 — 한국어 청크 매칭 약화 위험)")

    # per-query 비교 — agent 의 tool_call 패턴 + iterations 가시화.
    print("\nper query — ask vs agent:")
    by_q_ask = {r.query: r for r in res.ask.per_query}
    by_q_agent = {r.query: r for r in res.agent.per_query}
    for q in by_q_ask:
        a = by_q_ask[q]
        g = by_q_agent.get(q)
        if g is None:
            continue
        chain = " +chain" if g.used_call_chain else ""
        print(
            f"  ask R={a.recall_at_k:.2f} | "
            f"agent R={g.recall_at_k:.2f} iter={g.iterations} "
            f"tools={g.num_tool_calls}{chain} stop={g.stopped_reason} | {q}"
        )
    print("=" * 78)

    # sanity assertion — 임계값 없음.
    assert res.baseline_rerank.num_corpus > 0
    assert res.ask.num_queries == res.baseline_rerank.num_queries
    assert res.agent.num_queries == res.baseline_rerank.num_queries
    for r in (res.ask, res.agent):
        assert 0.0 <= r.avg_recall <= 1.0
        assert 0.0 <= r.avg_ndcg <= 1.0
        assert 0.0 <= r.avg_mrr <= 1.0


# ===== W7 (b2) agentic 시나리오 평가 =====

_W7_COLLECTION = "w7_corpus"
_W7_DATASET_PATH = Path(__file__).parent / "eval" / "w7_dataset.json"
_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"


def _fake_call_edges_to_callerview(edge) -> dict:
    """W7CallEdge → backend CallEdgeView dict (GetCallChainTool._fetch 가 받는 형식)."""
    return {
        "id": 0,  # 평가에선 의미 X
        "analysisRunId": 0,
        "callerFqId": edge.callerFqId,
        "calleeFqId": edge.calleeFqId,
        "kind": edge.kind,
        "resolved": edge.resolved,
    }


@pytest.fixture(scope="module")
def _w7_dataset():
    ds = load_w7_dataset(_W7_DATASET_PATH)
    # Sanity check — dataset 의 corpus/call_edges 가 .java 와 일치하는지.
    check_dataset_java_consistency(ds, _W7_JAVA_DIR)
    return ds


@pytest.fixture(scope="module", autouse=True)
def _patch_get_call_chain(_w7_dataset):
    """GetCallChainTool._fetch monkey-patch — backend HTTP 우회.

    (b2) 평가 한정 — ai-helper backend 미가용 환경에서 agent 의 chaining 행동 측정.
    backend e2e 는 W4 단계에서 이미 검증. 여기는 agent 의 multi-hop 가치만 보는 게 목적.
    """
    from ai_helper_ai.services.agent import tools as tools_module

    real_fetch = tools_module.GetCallChainTool._fetch

    async def fake_fetch(self, client, kind, function_id):
        if kind == "callers":
            edges = find_callers(_w7_dataset.call_edges, function_id)
        elif kind == "callees":
            edges = find_callees(_w7_dataset.call_edges, function_id)
        else:
            edges = []
        return [_fake_call_edges_to_callerview(e) for e in edges]

    tools_module.GetCallChainTool._fetch = fake_fetch
    yield
    tools_module.GetCallChainTool._fetch = real_fetch


@pytest.fixture(scope="module", autouse=True)
def _cleanup_w7_collection(_ensure_eval_collection):
    yield
    from qdrant_client.http.models import Filter, FilterSelector

    client = get_client()
    client.delete(
        collection_name=_W7_COLLECTION,
        points_selector=FilterSelector(filter=Filter(must=[])),
    )


def test_w7_agentic_scenario(_w7_dataset) -> None:
    """(b2) — agentic dataset (5 query, multi-hop) 측정.

    backend get_call_chain 은 monkey-patch fixture 로 dataset.call_edges 응답.
    Tier 별 정성 분석 위주(5 query 통계 일반화는 (b3) 시점).
    """
    summary = run_w7_agentic_eval_sync(
        _w7_dataset, collection=_W7_COLLECTION, top_k=5, max_iterations=5
    )

    print("\n" + "=" * 78)
    print("W7 (b2) Agentic — 5 query / Tier 1+2+2+3+4")
    print("=" * 78)
    print(f"queries: {summary.num_queries}")
    print(f"avg retrieval_recall   : {summary.avg_retrieval_recall:.4f}")
    print(f"avg multi_hop_recall   : {summary.avg_multi_hop_recall:.4f}")
    print(
        f"pattern_match          : {summary.pattern_match_count}/{summary.num_queries} "
        f"({summary.pattern_match_rate:.2%})"
    )
    print(f"avg iterations         : {summary.avg_iterations:.2f}")
    print(f"stopped_reason         : {summary.stopped_reason_dist}")

    print("\nper query:")
    for r in summary.per_query:
        match = "✓" if r.pattern_match else "✗"
        print(
            f"  T{r.tier} {match} "
            f"R(retrieval)={r.retrieval_recall:.2f} R(multi-hop)={r.multi_hop_recall:.2f} "
            f"iter={r.iterations} tools={r.num_tool_calls} stop={r.stopped_reason}"
        )
        print(f"     pattern: expected={r.expected_tool_pattern} / actual={r.actual_tool_pattern}")
        print(f"     query: {r.query}")
        missing = set(r.relevant_ids) - set(r.retrieved_ids) - set(r.call_chain_candidates)
        if missing:
            short = [m.split(":", 1)[1] for m in missing]  # 가독성 — type prefix 제거.
            print(f"     missing: {short}")
    print("=" * 78)

    # sanity assertion — 임계값 없음(측정·기록 목적).
    assert summary.num_queries == 5
    assert 0.0 <= summary.avg_retrieval_recall <= 1.0
    assert 0.0 <= summary.avg_multi_hop_recall <= 1.0
    assert 0.0 <= summary.pattern_match_rate <= 1.0
