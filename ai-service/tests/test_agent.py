"""W7 /api/agent e2e — 실 인덱싱 + LLM tool 호출.

전제: Qdrant + bge-m3 + Ollama gemma4:e4b. backend(Java) 는 get_call_chain tool 호출 시 필요
하지만 LLM 이 항상 호출하는 건 아님. backend 미가용 시 tool 호출에서 tool_error 가능.

검증 포인트:
- 응답 200 + 모든 메타 키 존재 (Optional 회피).
- iterations >= 1, tool_calls 추적성 (최소 search_code 1회는 호출돼야 의미 있음).
- stopped_reason 은 모델 의존이라 형식만 확인.
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from qdrant_client.http.models import FieldCondition, Filter, FilterSelector, MatchValue

from ai_helper_ai.main import app
from ai_helper_ai.schemas.agent import AgentStoppedReason
from ai_helper_ai.vectorstore.qdrant import (
    ensure_collections,
    get_client,
    reset_client_for_test,
)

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


def test_agent_basic_flow_returns_all_meta(test_run_id: str) -> None:
    """LLM 이 search_code 호출 후 답변. 메타 키 모두 존재 검증.

    한국어 query → 영어 reasoning 변환 가능성(D17 (3))은 자연 — 의미적 검색 동작 확인이 목적.
    """
    client = TestClient(app)

    items = [
        {
            "id": f"java_method:com.example.UserService.createUser#{test_run_id}",
            "text": "public User createUser(UserDto dto) { return repo.save(dto.toEntity()); }",
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
        {
            "id": f"java_method:com.example.UserService.findByEmail#{test_run_id}",
            "text": (
                "public Optional<User> findByEmail(String email) "
                "{ return repo.findByEmail(email); }"
            ),
            "payload": {"type": "java_method", "_test_run": test_run_id},
        },
    ]
    res = client.post("/api/index", json={"collection": _COLLECTION, "items": items})
    assert res.status_code == 200, res.text

    res = client.post(
        "/api/agent",
        json={
            "collection": _COLLECTION,
            "query": "사용자 생성 메서드를 찾아줘",
            "max_iterations": 3,
            "filter": [{"key": _TEST_RUN_KEY, "value": test_run_id}],
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()

    # D9 일관 6개 + W7 신규 3개 = 9개 키 모두 항상 존재 (Optional 회피).
    for key in [
        "answer",
        "citations",
        "chunks_in_context",
        "context_token_count",
        "truncated",
        "hallucinated_citations",
        "tool_calls",
        "iterations",
        "stopped_reason",
    ]:
        assert key in body, f"missing key {key!r}"

    assert isinstance(body["answer"], str)
    assert isinstance(body["citations"], list)
    assert isinstance(body["tool_calls"], list)
    assert isinstance(body["iterations"], int) and body["iterations"] >= 1
    # stopped_reason 은 enum value — 6개 중 하나.
    assert body["stopped_reason"] in {r.value for r in AgentStoppedReason}, body["stopped_reason"]


def test_agent_unknown_collection_graceful_handling(test_run_id: str) -> None:
    """search_code 가 ValueError(unknown collection) 던지면 agent loop 가 catch — 500 안 남.

    LLM 의 retry/포기 패턴은 모델 의존이라 stopped_reason 까지 강제 X. error path 의 stopped
    분류 정확성은 모킹 unit (test_agent_service.test_value_error_from_tool_treated_as_invalid_argument)
    에서 더 정확히 검증. e2e 는 graceful 만.
    """  # noqa: E501
    client = TestClient(app)
    res = client.post(
        "/api/agent",
        json={
            "collection": "no_such_collection",
            "query": "find user creation",
            "max_iterations": 3,
        },
    )
    # 200 + 메타 또는 400(router 가 위로 던졌다면). 500 안 남는 게 핵심.
    assert res.status_code in {200, 400}, res.text
    if res.status_code == 200:
        body = res.json()
        # 6개 enum 중 하나 (LLM 이 어떻게 대응했나에 따라 다양).
        assert body["stopped_reason"] in {r.value for r in AgentStoppedReason}


def test_agent_validates_max_iterations_upper_bound() -> None:
    """schema sanity — max_iterations > 15 은 422."""
    client = TestClient(app)
    res = client.post(
        "/api/agent",
        json={"collection": _COLLECTION, "query": "x", "max_iterations": 99},
    )
    assert res.status_code == 422
