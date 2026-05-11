"""W6-1B: 인덱싱·검색 e2e.

전제: Qdrant 가 ``localhost:6333/6334`` 에 떠 있어야 함 (compose: ``docker compose up qdrant``).
모델: bge-m3 다운로드 필요 (embedding 마커 동반).

테스트는 컬렉션을 만들었다 지우는 방식이 아니라, ``code_chunks`` 컬렉션을 ensure 한 뒤
임시 ``payload._test_run`` 키로 격리 → 종료 시 해당 run 의 point 만 cleanup.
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

# 둘 다 무거움. embedding 모델 로드 + qdrant 컨테이너 필요.
pytestmark = [pytest.mark.qdrant, pytest.mark.embedding]

_COLLECTION = "code_chunks"
_TEST_RUN_KEY = "_test_run"


@pytest.fixture(scope="module", autouse=True)
def _qdrant_ensure() -> None:
    # 테스트 conftest 가 ensure 를 꺼뒀으니, 이 마커 테스트에서만 직접 ensure.
    # client 를 한번 리셋해야 conftest 환경변수 변경이 반영됨 (싱글톤이라).
    os.environ["QDRANT_AUTO_ENSURE"] = "true"
    reset_client_for_test()
    ensure_collections()


@pytest.fixture
def test_run_id() -> str:
    """이 테스트 함수 실행에 한정된 격리 키. cleanup 시 같은 키 point 만 삭제."""
    return uuid.uuid4().hex


@pytest.fixture(autouse=True)
def _cleanup_after(test_run_id: str):
    yield
    # payload._test_run == 이번 run 인 point 만 삭제 — 격리.
    client = get_client()
    client.delete(
        collection_name=_COLLECTION,
        points_selector=FilterSelector(
            filter=Filter(
                must=[FieldCondition(key=_TEST_RUN_KEY, match=MatchValue(value=test_run_id))]
            )
        ),
    )


def test_index_then_search_recovers_top_hit(test_run_id: str) -> None:
    client = TestClient(app)

    items = [
        {
            "id": f"java_method:OrderService:createOrder#{test_run_id}",
            "text": "public Order createOrder(OrderDto dto) { ... }",
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
        {
            "id": f"java_method:UserService:findUser#{test_run_id}",
            "text": "public User findUser(Long id) { ... }",
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
        {
            "id": f"mybatis_stmt:OrderMapper:insertOrder#{test_run_id}",
            "text": "INSERT INTO orders (user_id, amount) VALUES (?, ?)",
            "payload": {"type": "mybatis_stmt", "_test_run": test_run_id},
        },
    ]

    res = client.post("/api/index", json={"collection": _COLLECTION, "items": items})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["indexed"] == 3
    assert body["ids"] == [it["id"] for it in items]

    res = client.post(
        "/api/search",
        json={
            "collection": _COLLECTION,
            "query": "주문 생성",
            "top_k": 3,
            "filter": [{"key": _TEST_RUN_KEY, "value": test_run_id}],
        },
    )
    assert res.status_code == 200, res.text
    hits = res.json()["hits"]
    assert len(hits) >= 1
    # createOrder 가 가장 관련 — top hit 으로 회수돼야.
    top_id = hits[0]["id"]
    assert "createOrder" in top_id, f"expected createOrder top hit, got {top_id} (hits={hits})"
    # payload 의 _external_id 는 응답에서 제거되고 hit.id 로 복원됨.
    assert "_external_id" not in hits[0]["payload"]
    # _text 는 별도 hit.text 필드로 노출되고 payload 에선 제거됨.
    assert "_text" not in hits[0]["payload"]
    assert hits[0]["text"] == "public Order createOrder(OrderDto dto) { ... }"
    # 운영 메타 자동 박힘 — 사후 추가 불가한 시점 정보 + 추적성.
    p = hits[0]["payload"]
    indexed_at = p.get("_indexed_at")
    assert isinstance(indexed_at, str) and "T" in indexed_at, indexed_at
    assert p.get("_embedding_model") == "bge-m3"
    assert isinstance(p.get("_model_version"), str) and p["_model_version"]
    assert isinstance(p.get("_token_count"), int) and p["_token_count"] > 0
    # X-User-Id 헤더 없으면 dev fallback.
    assert p.get("_ingestion_user") == "dev"
    # 사용자가 박은 type 은 그대로 살아있음.
    assert p.get("type") == "java_method"


def test_index_unknown_collection_returns_400(test_run_id: str) -> None:
    client = TestClient(app)
    res = client.post(
        "/api/index",
        json={
            "collection": "no_such_collection",
            "items": [{"id": "x", "text": "y", "payload": {}}],
        },
    )
    assert res.status_code == 400


def test_search_unknown_collection_returns_400() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/search",
        json={"collection": "no_such_collection", "query": "x", "top_k": 5},
    )
    assert res.status_code == 400


def test_filter_only_returns_matching(test_run_id: str) -> None:
    """payload 필터 only 로 다른 run 의 point 가 회수되지 않는지 확인 — 격리 검증."""
    client = TestClient(app)
    other_run = uuid.uuid4().hex

    # 두 run 에 같은 텍스트 인덱싱.
    for run, suffix in [(test_run_id, "A"), (other_run, "B")]:
        client.post(
            "/api/index",
            json={
                "collection": _COLLECTION,
                "items": [
                    {
                        "id": f"isolation_{suffix}#{run}",
                        "text": "hello world",
                        "payload": {"_test_run": run},
                    }
                ],
            },
        )

    res = client.post(
        "/api/search",
        json={
            "collection": _COLLECTION,
            "query": "hello",
            "top_k": 10,
            "filter": [{"key": _TEST_RUN_KEY, "value": test_run_id}],
        },
    )
    assert res.status_code == 200
    hits = res.json()["hits"]
    assert len(hits) == 1
    assert hits[0]["id"].startswith("isolation_A")

    # other_run cleanup (이번 fixture 가 정리하는 건 test_run_id 만이라 직접 정리).
    qclient = get_client()
    qclient.delete(
        collection_name=_COLLECTION,
        points_selector=FilterSelector(
            filter=Filter(must=[FieldCondition(key=_TEST_RUN_KEY, match=MatchValue(value=other_run))])
        ),
    )
