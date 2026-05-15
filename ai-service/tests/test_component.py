"""W13 /api/spec/component e2e — backend + LLM 모두 monkey-patch (W11/W12 패턴 일관).

backend `/api/analyze/call-graph` 의 multi-file resolve 결과를 fake response 로 흉내.
w7+w9 corpus 의 정답 dependency edges (w13_dataset.json) 와 일치.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.component import Component
from ai_helper_ai.services.spec import component_spec

_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"
_W9_JAVA_DIR = Path(__file__).parent / "eval" / "w9_corpus"


# w7+w9 corpus 의 multi-file resolve 결과 흉내. resolved=True 만 — unresolved (?.X.method)
# 는 W4 backend 가 자동 박지만 W13 aggregation 에서 무시.
_FAKE_EDGES = [
    {
        "callerFqId": "com.example.user.UserController.createUser",
        "calleeFqId": "com.example.user.UserService.createUser",
        "resolved": True,
        "kind": "method",
    },
    {
        "callerFqId": "com.example.user.UserService.createUser",
        "calleeFqId": "com.example.user.UserValidator.validate",
        "resolved": True,
        "kind": "method",
    },
    {
        "callerFqId": "com.example.order.OrderController.createOrder",
        "calleeFqId": "com.example.order.OrderService.createOrder",
        "resolved": True,
        "kind": "method",
    },
    {
        "callerFqId": "com.example.order.OrderService.createOrder",
        "calleeFqId": "com.example.user.UserService.findByEmail",
        "resolved": True,
        "kind": "method",
    },
    # unresolved — aggregation 에서 무시 (resolved=False)
    {
        "callerFqId": "com.example.user.UserService.createUser",
        "calleeFqId": "?.UserRepository.save",
        "resolved": False,
        "kind": "method",
    },
]


class _FakeResponse:
    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> "_FakeAsyncClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def post(self, path: str, json: Any = None) -> _FakeResponse:
        # /api/analyze/call-graph — W4 multi-file resolve 흉내.
        return _FakeResponse({"runId": 1, "edges": _FAKE_EDGES})


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(component_spec.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.fixture
def _patch_llm_descriptions(monkeypatch: pytest.MonkeyPatch):
    """LLM 호출 → fake static descriptions. 빠른 e2e + 결정성."""

    async def fake(components: list[Component]):
        return (
            [
                {"component_id": c.id, "description": f"{c.layer} 컴포넌트"}
                for c in components
            ],
            False,  # llm_failed
        )

    monkeypatch.setattr(component_spec, "_call_llm_descriptions", fake)


def _load_corpus_sources() -> list[str]:
    files = [
        _W7_JAVA_DIR / "UserController.java",
        _W7_JAVA_DIR / "UserService.java",
        _W7_JAVA_DIR / "OrderController.java",
        _W7_JAVA_DIR / "OrderService.java",
        _W7_JAVA_DIR / "UserValidator.java",
        _W9_JAVA_DIR / "User.java",
        _W9_JAVA_DIR / "Order.java",
        _W9_JAVA_DIR / "Cart.java",
        _W9_JAVA_DIR / "Category.java",
        _W9_JAVA_DIR / "Payment.java",
    ]
    return [p.read_text() for p in files]


# ===== e2e =====


def test_component_endpoint_returns_full_matrix(_patch_llm_descriptions: None) -> None:
    """w7+w9 corpus → domain × layer 매트릭스. 정답 component set 매칭."""
    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    assert resp.status_code == 200, resp.text
    body = resp.json()

    component_ids = {c["id"] for c in body["components"]}

    # Tier 정답 components (w13_dataset.json)
    assert "User.Controller" in component_ids
    assert "User.Service" in component_ids
    assert "User.Other" in component_ids  # UserValidator
    assert "User.Entity" in component_ids
    assert "Order.Controller" in component_ids
    assert "Order.Service" in component_ids
    assert "Order.Entity" in component_ids
    assert "Cart.Entity" in component_ids
    assert "Product.Entity" in component_ids  # Category — package com.example.product
    assert "Payment.Entity" in component_ids


def test_component_endpoint_detects_cross_domain_edge(
    _patch_llm_descriptions: None,
) -> None:
    """OrderService → UserService 가 cross-domain edge 로 박힘."""
    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    body = resp.json()

    cross_edges = [d for d in body["dependencies"] if d["cross_domain"]]
    assert any(
        d["from_component"] == "Order.Service" and d["to_component"] == "User.Service"
        for d in cross_edges
    ), f"cross-domain Order.Service → User.Service 없음. found: {cross_edges}"


def test_component_endpoint_skips_unresolved_edges(
    _patch_llm_descriptions: None,
) -> None:
    """fake edges 의 unresolved 1개 → meta.unresolved_edges_skipped == 1."""
    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    body = resp.json()
    assert body["generation_metadata"]["unresolved_edges_skipped"] == 1


def test_component_endpoint_renders_mermaid_and_markdown(
    _patch_llm_descriptions: None,
) -> None:
    """Mermaid graph LR + markdown (ToC/매트릭스/상세/cross-domain/메타)."""
    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    body = resp.json()

    assert body["mermaid"].startswith("graph LR")
    assert "subgraph user" in body["mermaid"]
    assert "subgraph order" in body["mermaid"]
    # cross-domain 점선
    assert "-.->|cross|" in body["mermaid"]

    md = body["markdown"]
    assert "# 컴포넌트 설계서" in md
    assert "컴포넌트 매트릭스" in md
    assert "Cross-domain dependencies" in md
    assert "Generation Metadata" in md


def test_component_endpoint_llm_failure_falls_back_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM 실패 → component 정형 유지, description 빈 상태. llm_fallback_used=True."""

    async def fake_fail(components: list[Component]):
        return [], True

    monkeypatch.setattr(component_spec, "_call_llm_descriptions", fake_fail)
    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    assert resp.status_code == 200
    body = resp.json()
    assert body["generation_metadata"]["llm_fallback_used"] is True
    # description 빈 상태 — 정형 components 는 보존
    assert len(body["components"]) > 0
    assert all(c["description"] == "" for c in body["components"])


def test_w13_dataset_matches_expected_components(_patch_llm_descriptions: None) -> None:
    """w13_dataset.json 의 정답 component set 이 실 출력과 일치 — sanity."""
    ds_path = Path(__file__).parent / "eval" / "w13_dataset.json"
    with ds_path.open() as f:
        ds = json.load(f)

    expected_ids = {c["id"] for c in ds["expected_components"]}

    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    actual_ids = {c["id"] for c in resp.json()["components"]}

    assert expected_ids == actual_ids, f"diff: {expected_ids ^ actual_ids}"


def test_w13_dataset_matches_expected_dependencies(
    _patch_llm_descriptions: None,
) -> None:
    """w13_dataset.json 의 정답 dependency set 매칭."""
    ds_path = Path(__file__).parent / "eval" / "w13_dataset.json"
    with ds_path.open() as f:
        ds = json.load(f)

    expected = {(d["from"], d["to"], d["cross_domain"]) for d in ds["expected_dependencies"]}

    sources = _load_corpus_sources()
    client = TestClient(app)
    resp = client.post("/api/spec/component", json={"java_sources": sources})
    actual = {
        (d["from_component"], d["to_component"], d["cross_domain"])
        for d in resp.json()["dependencies"]
    }

    assert expected == actual, f"diff: {expected ^ actual}"
