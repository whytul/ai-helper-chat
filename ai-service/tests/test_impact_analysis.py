"""W15 /api/dev/impact e2e — backend + search_service + LLM 모두 monkey-patch.

W4 callers BFS 의 fake_callers (W12 fake_chains 의 callees 반대 방향) 활용. search_code
는 빈 결과 (1차 — w4_callers 만 검증). LLM 도 fake.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.impact_analysis import AffectedCaller
from ai_helper_ai.schemas.search import SearchResult
from ai_helper_ai.services.dev import impact_analysis

_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"
_W9_JAVA_DIR = Path(__file__).parent / "eval" / "w9_corpus"


# W12 fake_chains 반대 방향 — callee → callers 매핑.
# UserService.findByEmail 의 callers = OrderService.createOrder
# OrderService.createOrder 의 callers = OrderController.createOrder
_FAKE_CALLERS: dict[str, list[dict[str, Any]]] = {
    "com.example.user.UserValidator.validate": [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserValidator.validate",
            "resolved": True,
            "kind": "method",
        }
    ],
    "com.example.user.UserService.createUser": [
        {
            "callerFqId": "com.example.user.UserController.createUser",
            "calleeFqId": "com.example.user.UserService.createUser",
            "resolved": True,
            "kind": "method",
        }
    ],
    "com.example.user.UserService.findByEmail": [
        {
            "callerFqId": "com.example.order.OrderService.createOrder",
            "calleeFqId": "com.example.user.UserService.findByEmail",
            "resolved": True,
            "kind": "method",
        }
    ],
    "com.example.order.OrderService.createOrder": [
        {
            "callerFqId": "com.example.order.OrderController.createOrder",
            "calleeFqId": "com.example.order.OrderService.createOrder",
            "resolved": True,
            "kind": "method",
        }
    ],
}


class _FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def post(self, path: str, json: Any = None) -> _FakeResponse:
        if path == "/api/analyze/call-graph":
            return _FakeResponse({"runId": 1, "edges": []})
        raise AssertionError(f"unexpected POST: {path}")

    async def get(self, path: str) -> _FakeResponse:
        prefix = "/api/analyze/callers/"
        assert path.startswith(prefix), f"unexpected GET: {path}"
        callee_fq = path[len(prefix) :]
        return _FakeResponse(_FAKE_CALLERS.get(callee_fq, []))


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(impact_analysis.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.fixture(autouse=True)
def _patch_search(monkeypatch: pytest.MonkeyPatch):
    """search_code 는 빈 결과 — w4_callers 만 검증 (1차)."""

    async def fake_search(req):
        return SearchResult(hits=[])

    monkeypatch.setattr(impact_analysis.search_service, "search", fake_search)


@pytest.fixture
def _patch_llm(monkeypatch: pytest.MonkeyPatch):
    """LLM call → 모든 caller 에 risk='medium' 부여."""

    async def fake(target_fq_id: str, callers: list[AffectedCaller]):
        return (
            [
                {
                    "caller_fq_id": c.caller_fq_id,
                    "risk_level": "medium",
                    "rationale": "test",
                }
                for c in callers
            ],
            False,
        )

    monkeypatch.setattr(impact_analysis, "_call_llm_risk_assessment", fake)


def _load_sources() -> list[str]:
    return [
        (_W7_JAVA_DIR / "UserController.java").read_text(),
        (_W7_JAVA_DIR / "UserService.java").read_text(),
        (_W7_JAVA_DIR / "OrderController.java").read_text(),
        (_W7_JAVA_DIR / "OrderService.java").read_text(),
        (_W7_JAVA_DIR / "UserValidator.java").read_text(),
    ]


# ===== e2e =====


def test_impact_endpoint_tier1_single_caller(_patch_llm: None) -> None:
    """UserValidator.validate (max_depth=1) → 1 direct caller (UserService.createUser).

    max_depth=1 명시 — 직접 caller 만 검증. (default max_depth=3 시는 indirect
    UserController.createUser 도 포함됨.)
    """
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserValidator.validate",
            "java_sources": _load_sources(),
            "max_depth": 1,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    callers = body["affected_callers"]
    assert len(callers) == 1
    assert callers[0]["caller_fq_id"] == "com.example.user.UserService.createUser"
    assert callers[0]["depth"] == 1
    assert callers[0]["discovered_via"] == "w4_callers"


def test_impact_endpoint_tier3_cross_domain_depth2(_patch_llm: None) -> None:
    """UserService.findByEmail → 2 callers (OrderService.createOrder depth=1, OrderController depth=2)."""  # noqa: E501
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserService.findByEmail",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()
    callers = body["affected_callers"]
    assert len(callers) == 2

    by_fq = {c["caller_fq_id"]: c for c in callers}
    assert by_fq["com.example.order.OrderService.createOrder"]["depth"] == 1
    assert by_fq["com.example.order.OrderController.createOrder"]["depth"] == 2


def test_impact_endpoint_includes_risk_assessment(_patch_llm: None) -> None:
    """LLM risk assessment + confidence 휴리스틱 박힘."""
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()
    caller = body["affected_callers"][0]
    assert caller["impact"]["risk_level"] in {"high", "medium", "low"}
    assert 0.0 <= caller["impact"]["confidence"] <= 1.0
    # UserController.createUser → annotation @RestController → confidence ↑
    assert caller["impact"]["confidence"] >= 0.5


def test_impact_endpoint_renders_markdown(_patch_llm: None) -> None:
    """markdown — 요약 + 표 + Mermaid graph + 메타."""
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserService.findByEmail",
            "java_sources": _load_sources(),
        },
    )
    md = resp.json()["markdown"]
    assert "# 변경 영향 분석" in md
    assert "영향 요약" in md
    assert "영향 받은 caller list" in md
    assert "```mermaid" in md
    assert "graph LR" in md
    assert "Generation Metadata" in md


def test_impact_endpoint_max_depth_truncation(_patch_llm: None) -> None:
    """max_depth=1 → depth=1 caller 만 (depth=2 는 잘림)."""
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserService.findByEmail",
            "java_sources": _load_sources(),
            "max_depth": 1,
        },
    )
    callers = resp.json()["affected_callers"]
    # depth=1 인 OrderService.createOrder 만, depth=2 OrderController 미포함
    depths = [c["depth"] for c in callers]
    assert all(d <= 1 for d in depths)
    assert any(c["caller_fq_id"] == "com.example.order.OrderService.createOrder" for c in callers)


def test_impact_endpoint_llm_failure_falls_back_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM 실패 → callers 정형 보존, risk=medium default + llm_fallback_used=True."""

    async def fake_fail(target_fq_id, callers):
        return [], True

    monkeypatch.setattr(impact_analysis, "_call_llm_risk_assessment", fake_fail)
    client = TestClient(app)
    resp = client.post(
        "/api/dev/impact",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()
    assert body["generation_metadata"]["llm_fallback_used"] is True
    # callers 는 그대로 보존 (정형 truth)
    assert len(body["affected_callers"]) == 1


def test_w15_dataset_loads(_patch_llm: None) -> None:
    """w15_dataset.json sanity — 3 case 가 fake_callers 와 정합."""
    ds_path = Path(__file__).parent / "eval" / "w15_dataset.json"
    with ds_path.open() as f:
        ds = json.load(f)

    assert len(ds["cases"]) == 3
    tier_3 = ds["cases"][2]
    assert tier_3["target_method_fq_id"] == "com.example.user.UserService.findByEmail"
    expected_fqs = {c["fq_id"] for c in tier_3["expected_callers"]}
    assert "com.example.order.OrderService.createOrder" in expected_fqs
    assert "com.example.order.OrderController.createOrder" in expected_fqs
