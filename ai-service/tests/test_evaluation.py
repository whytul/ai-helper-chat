"""W6-1D RAG baseline 평가 (bge-m3 dense+sparse RRF, no reranker).

전제: Qdrant 띄움 + bge-m3 캐시.
실행: ``pytest -m eval -v -s`` (-s 로 점수 출력 보임).

임계값 assertion 없음 — baseline 측정·기록이 목적. W6-2 reranker A/B 시 비교 기준.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from ai_helper_ai.evaluation.dataset import load_dataset
from ai_helper_ai.evaluation.runner import run_baseline_sync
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
    # 컬렉션 drop 대신 모든 point 삭제 (컬렉션 spec 보존).
    from qdrant_client.http.models import Filter, FilterSelector

    client = get_client()
    client.delete(
        collection_name=_COLLECTION,
        points_selector=FilterSelector(filter=Filter(must=[])),
    )


def test_baseline_recall_ndcg_mrr() -> None:
    dataset = load_dataset(_DATASET_PATH)
    result = run_baseline_sync(dataset, collection=_COLLECTION, top_k=10)

    # 콘솔 출력 — pytest -s 로 가시화. 결과 markdown 기록은 별 단계.
    print("\n" + "=" * 70)
    print("W6-1D baseline (bge-m3 dense+sparse RRF, no reranker)")
    print("=" * 70)
    print(f"corpus: {result.num_corpus} chunks | queries: {result.num_queries} | top_k: {result.top_k}")
    print(f"avg Recall@10: {result.avg_recall_at_10:.4f}")
    print(f"avg nDCG@10:   {result.avg_ndcg_at_10:.4f}")
    print(f"avg MRR:       {result.avg_mrr:.4f}")
    print("-" * 70)
    print("per query:")
    for qr in result.per_query:
        marker = "✓" if qr.recall_at_10 == 1.0 else ("△" if qr.recall_at_10 > 0 else "✗")
        print(
            f"  {marker} R={qr.recall_at_10:.2f} nDCG={qr.ndcg_at_10:.2f} "
            f"MRR={qr.mrr:.2f}  | {qr.query}"
        )
        if qr.recall_at_10 < 1.0:
            missing = [r for r in qr.relevant_ids if r not in qr.retrieved_ids[:10]]
            if missing:
                print(f"      missing: {missing}")
    print("=" * 70)

    # 데이터셋이 비어있지 않고 결과 형식이 맞는지만 sanity 검증 — 임계값 assertion 없음.
    assert result.num_corpus > 0
    assert result.num_queries > 0
    assert 0.0 <= result.avg_recall_at_10 <= 1.0
    assert 0.0 <= result.avg_ndcg_at_10 <= 1.0
    assert 0.0 <= result.avg_mrr <= 1.0
