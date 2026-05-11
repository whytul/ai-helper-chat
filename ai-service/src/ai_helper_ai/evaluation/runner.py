"""W6-1D baseline runner — corpus 인덱싱 + queries 검색 + 점수 산출.

설계:
- 컬렉션은 `eval_corpus` (config.COLLECTIONS 에 정의). startup ensure 가 만듦.
- 인덱싱은 ai-service 의 index_service 호출 (실 운영과 동일 경로 — 공정 baseline).
- 검색은 search_service 호출. RRF fusion / payload 자동 메타 모두 그대로.
- query 1개당 점수 산출 후 평균 = run-level metric.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from ai_helper_ai.evaluation.dataset import EvalDataset
from ai_helper_ai.evaluation.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from ai_helper_ai.schemas.index import IndexItem, IndexRequest
from ai_helper_ai.schemas.search import SearchRequest
from ai_helper_ai.services import index_service, search_service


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
    collection: str
    num_corpus: int
    num_queries: int
    top_k: int
    avg_recall_at_10: float
    avg_ndcg_at_10: float
    avg_mrr: float
    per_query: list[QueryResult]


async def run_baseline(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> EvalResult:
    # 1) corpus 인덱싱 — 한 batch 로(<=128 청크 가정. 더 크면 IndexRequest max_length 갈음).
    items = [
        IndexItem(id=c.id, text=c.text, payload=c.payload) for c in dataset.corpus
    ]
    await index_service.index(IndexRequest(collection=collection, items=items))

    # 2) queries 실행 + 점수.
    per_query: list[QueryResult] = []
    for q in dataset.queries:
        res = await search_service.search(
            SearchRequest(collection=collection, query=q.query, top_k=top_k)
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

    n = len(per_query) or 1  # divide-by-zero 가드 — 빈 데이터셋이면 0.0 으로 떨어짐.
    avg_recall = sum(r.recall_at_10 for r in per_query) / n
    avg_ndcg = sum(r.ndcg_at_10 for r in per_query) / n
    avg_mrr = sum(r.mrr for r in per_query) / n

    return EvalResult(
        collection=collection,
        num_corpus=len(dataset.corpus),
        num_queries=len(dataset.queries),
        top_k=top_k,
        avg_recall_at_10=avg_recall,
        avg_ndcg_at_10=avg_ndcg,
        avg_mrr=avg_mrr,
        per_query=per_query,
    )


def run_baseline_sync(
    dataset: EvalDataset,
    collection: str = "eval_corpus",
    top_k: int = 10,
) -> EvalResult:
    """동기 wrapper — pytest 의 동기 테스트에서도 호출 가능."""
    return asyncio.run(run_baseline(dataset, collection, top_k))
