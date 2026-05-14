"""D9 — /api/ask e2e (실 인덱싱 + 검색 + LLM 호출).

전제: Qdrant + bge-m3 캐시 + Ollama gemma4:e4b 가능 (LLM_BASE_URL 도달).
LLM 미가용 시 chat 호출이 timeout/error → ask 가 500 또는 LLMUpstreamError. 이 케이스는
embedding+qdrant 마커만 박고 별도 ``ollama`` 마커 도입은 W17 으로 미룸 — 현 dev 가정.
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from qdrant_client.http.models import FieldCondition, Filter, FilterSelector, MatchValue

from ai_helper_ai.main import app
from ai_helper_ai.vectorstore.qdrant import (
    ensure_collections,
    get_client,
    reset_client_for_test,
)

# embedding(bge-m3) + qdrant + LLM(Ollama) 동시 필요. LLM 미가용이면 fail 가능.
pytestmark = [pytest.mark.qdrant, pytest.mark.embedding]

_COLLECTION = "code_chunks"
_TEST_RUN_KEY = "_test_run"


@pytest.fixture(scope="module", autouse=True)
def _qdrant_ensure() -> None:
    os.environ["QDRANT_AUTO_ENSURE"] = "true"
    reset_client_for_test()
    ensure_collections()


@pytest.fixture
def test_run_id() -> str:
    return uuid.uuid4().hex


@pytest.fixture(autouse=True)
def _cleanup_after(test_run_id: str):
    yield
    client = get_client()
    client.delete(
        collection_name=_COLLECTION,
        points_selector=FilterSelector(
            filter=Filter(
                must=[FieldCondition(key=_TEST_RUN_KEY, match=MatchValue(value=test_run_id))]
            )
        ),
    )


def test_ask_returns_citations_and_meta(test_run_id: str) -> None:
    """citations·chunks_in_context·context_token_count·truncated·hallucinated_citations
    응답 키 모두 항상 존재. LLM 답변 본문 sanity 는 모델 의존이라 형식만 검증."""
    client = TestClient(app)

    items = [
        {
            "id": f"java_method:OrderService:createOrder#{test_run_id}",
            "text": "public Order createOrder(OrderDto dto) { return repo.save(dto.toEntity()); }",
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
        {
            "id": f"java_method:OrderService:cancelOrder#{test_run_id}",
            "text": "public void cancelOrder(Long id) { Order o = repo.find(id); o.cancel(); }",
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
    ]
    res = client.post("/api/index", json={"collection": _COLLECTION, "items": items})
    assert res.status_code == 200, res.text

    res = client.post(
        "/api/ask",
        json={
            "collection": _COLLECTION,
            "query": "주문을 생성하는 메서드는 무엇인가요?",
            "top_k": 2,
            "filter": [{"key": _TEST_RUN_KEY, "value": test_run_id}],
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()

    # 항상 존재 6개 키 + Optional 회피.
    assert "answer" in body and isinstance(body["answer"], str)
    assert isinstance(body["citations"], list) and len(body["citations"]) >= 1
    assert isinstance(body["chunks_in_context"], list)
    assert isinstance(body["context_token_count"], int) and body["context_token_count"] > 0
    assert isinstance(body["truncated"], bool)
    assert isinstance(body["hallucinated_citations"], list)

    # citations 의 첫 hit 형식 — id/text/score/retrieval_score(null)/payload.
    c = body["citations"][0]
    assert "createOrder" in c["id"] or "cancelOrder" in c["id"]
    assert isinstance(c["text"], str) and c["text"]
    assert isinstance(c["score"], float)
    assert c["retrieval_score"] is None  # rerank=False default.
    # chunks_in_context 는 citations 의 prefix (subset, 순서 일치).
    expected_prefix = [h["id"] for h in body["citations"][: len(body["chunks_in_context"])]]
    assert body["chunks_in_context"] == expected_prefix


def test_ask_unknown_collection_returns_400() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/ask",
        json={"collection": "no_such_collection", "query": "x", "top_k": 2},
    )
    assert res.status_code == 400


def test_ask_validates_top_k_upper_bound() -> None:
    """schema sanity bound — top_k > 20 은 422."""
    client = TestClient(app)
    res = client.post(
        "/api/ask",
        json={"collection": _COLLECTION, "query": "x", "top_k": 99},
    )
    assert res.status_code == 422
