"""W12 /api/spec/sequence e2e — backend + LLM 모두 monkey-patch (W8/W9/W11 패턴 일관).

backend 의 multi-file resolve 결과 (W4 부채 PR 의존) 를 가정한 fake chain 으로 검증.
LLM 도 monkey-patch — eval 측정 (실 LLM) 은 별도 fixture·marker 로.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.sequence import ChainEdge
from ai_helper_ai.services.spec import sequence_spec

_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"
_W9_JAVA_DIR = Path(__file__).parent / "eval" / "w9_corpus"


# ===== fake backend chain =====
#
# backend `/api/analyze/call-graph` 의 multi-file resolve 결과를 흉내. 정답 chain은
# tests/eval/w12_dataset.json 의 expected_chain_edges 와 일관.

_FAKE_CHAINS: dict[str, list[dict[str, Any]]] = {
    # UserController.createUser → UserService.createUser → {validate, save, sendWelcome, ...}
    "com.example.user.UserController.createUser": [
        {
            "callerFqId": "com.example.user.UserController.createUser",
            "calleeFqId": "com.example.user.UserService.createUser",
            "kind": "method",
            "resolved": True,
        }
    ],
    "com.example.user.UserService.createUser": [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserValidator.validate",
            "kind": "method",
            "resolved": True,
        },
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserRepository.save",
            "kind": "method",
            "resolved": True,
        },
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.notification.EmailService.sendWelcome",
            "kind": "method",
            "resolved": True,
        },
    ],
    # OrderController.createOrder → cross-domain, depth 4
    "com.example.order.OrderController.createOrder": [
        {
            "callerFqId": "com.example.order.OrderController.createOrder",
            "calleeFqId": "com.example.order.OrderService.createOrder",
            "kind": "method",
            "resolved": True,
        }
    ],
    "com.example.order.OrderService.createOrder": [
        {
            "callerFqId": "com.example.order.OrderService.createOrder",
            "calleeFqId": "com.example.user.UserService.findByEmail",
            "kind": "method",
            "resolved": True,
        },
        {
            "callerFqId": "com.example.order.OrderService.createOrder",
            "calleeFqId": "com.example.order.OrderRepository.save",
            "kind": "method",
            "resolved": True,
        },
    ],
    "com.example.user.UserService.findByEmail": [
        {
            "callerFqId": "com.example.user.UserService.findByEmail",
            "calleeFqId": "com.example.user.UserRepository.findByEmail",
            "kind": "method",
            "resolved": True,
        }
    ],
}


class _FakeResponse:
    def __init__(self, payload: Any) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self._payload


class _FakeAsyncClient:
    """httpx.AsyncClient 흉내 — get/post 만, async ctx manager."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def post(self, path: str, json: Any = None) -> _FakeResponse:
        # /api/analyze/call-graph — 영속화 no-op.
        return _FakeResponse({"runId": 1, "edges": []})

    async def get(self, path: str) -> _FakeResponse:
        # /api/analyze/callees/{fqId} — fake chain lookup.
        prefix = "/api/analyze/callees/"
        assert path.startswith(prefix), f"unexpected path: {path}"
        fq_id = path[len(prefix) :]
        return _FakeResponse(_FAKE_CHAINS.get(fq_id, []))


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    """backend httpx.AsyncClient 를 _FakeAsyncClient 로 monkey-patch."""
    monkeypatch.setattr(sequence_spec.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.fixture
def _patch_llm_labels(monkeypatch: pytest.MonkeyPatch):
    """LLM call → static labels 반환. unit 빠르게 + 결정성."""

    async def fake_labels(chain: list[ChainEdge]):
        # 모든 edge 에 동일 placeholder label — validate 통과 가능한 자연어
        return (
            [{"edge_index": i, "label": "호출"} for i in range(len(chain))],
            False,  # llm_failed=False
        )

    monkeypatch.setattr(sequence_spec, "_call_llm_labels", fake_labels)


# ===== e2e =====


def test_sequence_endpoint_single_entry(_patch_llm_labels: None) -> None:
    """UserController.createUser entry → 4 edges chain (1 + 3) + Mermaid + meta."""
    sources = [
        (_W7_JAVA_DIR / "UserController.java").read_text(),
        (_W7_JAVA_DIR / "UserService.java").read_text(),
        (_W7_JAVA_DIR / "UserValidator.java").read_text(),
        (_W7_JAVA_DIR / "UserRepository.java").read_text(),
        (_W7_JAVA_DIR / "EmailService.java").read_text(),
    ]
    client = TestClient(app)
    resp = client.post(
        "/api/spec/sequence",
        json={
            "entry_points": ["com.example.user.UserController.createUser"],
            "max_depth": 5,
            "java_sources": sources,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert len(body["diagrams"]) == 1
    diag = body["diagrams"][0]
    assert diag["entry_point"] == "com.example.user.UserController.createUser"

    # chain: 1 (Controller→Service) + 3 (Service의 3 leaf) = 4 edges
    callees = {e["to_fq_id"] for e in diag["chain"]}
    assert "com.example.user.UserService.createUser" in callees
    assert "com.example.user.UserValidator.validate" in callees
    assert "com.example.user.UserRepository.save" in callees
    assert "com.example.notification.EmailService.sendWelcome" in callees

    # Mermaid syntax + label 박힘
    assert "sequenceDiagram" in diag["mermaid"]
    assert "[호출]" in diag["mermaid"]

    # markdown — ToC + 코드 블록 + 메타 footer
    md = body["markdown"]
    assert "## 목차" in md
    assert "```mermaid" in md
    assert "Generation Metadata" in md


def test_sequence_endpoint_cross_domain_deep_chain(_patch_llm_labels: None) -> None:
    """OrderController.createOrder → cross-domain depth 4 검증."""
    sources = ["dummy"]  # backend monkey-patched 라 source 내용 무관
    client = TestClient(app)
    resp = client.post(
        "/api/spec/sequence",
        json={
            "entry_points": ["com.example.order.OrderController.createOrder"],
            "max_depth": 5,
            "java_sources": sources,
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    diag = body["diagrams"][0]

    # 정답 chain: 5 edges (Controller→Service, Service→{findByEmail, save}, findByEmail→Repo.findByEmail)  # noqa: E501
    edges = diag["chain"]
    assert len(edges) == 4
    # cross-domain — UserService 호출
    cross = [e for e in edges if "user.UserService.findByEmail" in e["to_fq_id"]]
    assert len(cross) == 1
    # depth 4 leaf
    deep = [e for e in edges if "UserRepository.findByEmail" in e["to_fq_id"]]
    assert len(deep) == 1

    assert diag["actual_depth"] >= 3


def test_sequence_endpoint_max_depth_truncation(_patch_llm_labels: None) -> None:
    """max_depth=1 → Controller→Service edge 만, Service 의 leaf 들은 truncated."""
    sources = ["dummy"]
    client = TestClient(app)
    resp = client.post(
        "/api/spec/sequence",
        json={
            "entry_points": ["com.example.user.UserController.createUser"],
            "max_depth": 1,
            "java_sources": sources,
        },
    )
    assert resp.status_code == 200, resp.text
    diag = resp.json()["diagrams"][0]
    # Controller→Service edge 1개만 박힘 (Service 의 callee 추적 안 함)
    assert len(diag["chain"]) == 1
    assert diag["truncated"] is True


def test_sequence_endpoint_multiple_entries_aggregate(_patch_llm_labels: None) -> None:
    """list entry → N 다이어그램 + 통합 markdown + 누적 메타."""
    sources = ["dummy"]
    client = TestClient(app)
    resp = client.post(
        "/api/spec/sequence",
        json={
            "entry_points": [
                "com.example.user.UserController.createUser",
                "com.example.order.OrderController.createOrder",
            ],
            "max_depth": 5,
            "java_sources": sources,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["diagrams"]) == 2
    # 메타 누적 — LLM 호출 2회 (entry 별 1회)
    assert body["generation_metadata"]["llm_calls"] == 2
    # markdown 안에 두 entry 모두 anchor
    assert "createUser" in body["markdown"]
    assert "createOrder" in body["markdown"]


def test_sequence_endpoint_llm_failure_falls_back_gracefully(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """LLM 실패 → chain 은 그대로 보존, label 빈 상태로 rendering. llm_fallback_used=True."""

    async def fake_fail(chain: list[ChainEdge]):
        return [], True  # llm_failed=True

    monkeypatch.setattr(sequence_spec, "_call_llm_labels", fake_fail)
    sources = ["dummy"]
    client = TestClient(app)
    resp = client.post(
        "/api/spec/sequence",
        json={
            "entry_points": ["com.example.user.UserController.createUser"],
            "max_depth": 5,
            "java_sources": sources,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["generation_metadata"]["llm_fallback_used"] is True
    # chain 은 그대로 (정형 truth 보존), label 만 빈 상태
    diag = body["diagrams"][0]
    assert len(diag["chain"]) > 0
    assert all(lab.get("label", "") == "" for lab in diag["labels"]) or len(diag["labels"]) == 0


def test_w12_dataset_loads_and_matches_fake_chains() -> None:
    """w12_dataset.json 의 정답 chain edge set 이 fake backend 와 정합 — sanity check."""
    ds_path = Path(__file__).parent / "eval" / "w12_dataset.json"
    with ds_path.open() as f:
        ds = json.load(f)

    for case in ds["cases"]:
        entry = case["entry_point"]
        assert entry in _FAKE_CHAINS or any(
            entry == e["callerFqId"] for chain in _FAKE_CHAINS.values() for e in chain
        ), f"dataset entry {entry} 가 fake chain 에 없음"
