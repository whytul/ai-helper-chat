"""W8 /api/spec/api e2e — W7 corpus 의 UserController/OrderController 입력.

backend 미가용 환경 가정 — `_call_backend_controllers` monkey-patch (W7 b2 패턴 재사용).
실 backend 가용 시 contract test 가 응답 형식 검증 — 여기는 wiring 만 확인.

embedding/Qdrant 마커 X (W8 은 인덱싱 안 함), Ollama 만 필요(LLM 보강).
LLM 미가용 시 timeout fallback 메타에 노출되지만 응답 자체는 200.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.spec import ControllerSpec, EndpointParameter, EndpointSpec
from ai_helper_ai.services.spec import api_spec

_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"


def _crud_endpoints(domain: str, dto: str) -> list[EndpointSpec]:
    """W11 corpus 보강 (D50) — 한 domain 의 CRUD 5 endpoint(POST/GET×2/PUT/DELETE).

    W7 corpus 의 UserController/OrderController 확장과 정합. W8 fake_backend 가 corpus 와
    drift 하지 않게 옵션 b (반영) 채택.
    """
    fq = f"com.example.{domain}.{domain.capitalize()}Controller"
    entity = domain.capitalize()
    plural = f"{domain}s"
    return [
        EndpointSpec(
            fqId=f"{fq}.create{entity}({dto})",
            httpMethod="POST",
            path=f"/{plural}",
            parameters=[EndpointParameter(name="dto", type=dto, in_="body", required=True)],
            responseType=entity,
        ),
        EndpointSpec(
            fqId=f"{fq}.get{entity}(Long)",
            httpMethod="GET",
            path=f"/{plural}/{{id}}",
            parameters=[EndpointParameter(name="id", type="Long", in_="path", required=True)],
            responseType=entity,
        ),
        EndpointSpec(
            fqId=f"{fq}.list{entity}s()",
            httpMethod="GET",
            path=f"/{plural}",
            parameters=[],
            responseType=f"List<{entity}>",
        ),
        EndpointSpec(
            fqId=f"{fq}.update{entity}(Long,{dto})",
            httpMethod="PUT",
            path=f"/{plural}/{{id}}",
            parameters=[
                EndpointParameter(name="id", type="Long", in_="path", required=True),
                EndpointParameter(name="dto", type=dto, in_="body", required=True),
            ],
            responseType=entity,
        ),
        EndpointSpec(
            fqId=f"{fq}.delete{entity}(Long)",
            httpMethod="DELETE",
            path=f"/{plural}/{{id}}",
            parameters=[EndpointParameter(name="id", type="Long", in_="path", required=True)],
            responseType="void",
        ),
    ]


def _fake_backend_for_user_controller(source: str) -> list[ControllerSpec]:
    """UserController.java/OrderController.java 입력 시 정형 응답 흉내. 5 endpoint CRUD."""
    if "UserController" in source:
        return [
            ControllerSpec(
                typeFqn="com.example.user.UserController",
                endpoints=_crud_endpoints("user", "UserDto"),
            )
        ]
    if "OrderController" in source:
        return [
            ControllerSpec(
                typeFqn="com.example.order.OrderController",
                endpoints=_crud_endpoints("order", "OrderDto"),
            )
        ]
    return []


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch):
    async def fake(source: str) -> list[ControllerSpec]:
        return _fake_backend_for_user_controller(source)

    monkeypatch.setattr(api_spec, "_call_backend_controllers", fake)
    yield


def test_api_spec_generates_markdown_and_metadata() -> None:
    """W7 corpus UserController + OrderController → 명세서 생성.

    LLM 실 호출 — 가용 시 description 채움, 미가용/실패 시 fallback 메타 노출.
    응답 형식·markdown 헤더·controllers 정형 sanity 만 검증.
    """
    user_src = (_W7_JAVA_DIR / "UserController.java").read_text()
    order_src = (_W7_JAVA_DIR / "OrderController.java").read_text()

    client = TestClient(app)
    res = client.post("/api/spec/api", json={"java_sources": [user_src, order_src]})

    assert res.status_code == 200, res.text
    body: dict[str, Any] = res.json()

    # 응답 6개 키 모두 존재.
    assert "markdown" in body
    assert "controllers" in body
    assert "generation_metadata" in body
    md = body["markdown"]
    meta = body["generation_metadata"]

    # markdown sanity
    assert "# API Specification" in md
    assert "## Table of Contents" in md
    assert "UserController" in md
    assert "OrderController" in md
    # W11 (D50) corpus 보강 — CRUD 5 endpoint 가 모두 markdown 에.
    for httpm_path in (
        "POST /users",
        "GET /users",
        "PUT /users",
        "DELETE /users",
        "POST /orders",
        "GET /orders",
        "PUT /orders",
        "DELETE /orders",
    ):
        assert httpm_path in md, f"missing endpoint: {httpm_path}"

    # 정형 sanity — 두 controller, 각 5 endpoint (CRUD: POST/GET×2/PUT/DELETE).
    assert len(body["controllers"]) == 2
    fqns = {c["typeFqn"] for c in body["controllers"]}
    assert "com.example.user.UserController" in fqns
    assert "com.example.order.OrderController" in fqns
    for c in body["controllers"]:
        assert len(c["endpoints"]) == 5, f"{c['typeFqn']}: expected 5 endpoints"

    # metadata — backend_calls=2 (java_sources 2), llm_calls=2 (controller 2).
    assert meta["backend_calls"] == 2
    assert meta["llm_calls"] == 2
    # llm_fallback_used 는 LLM 가용성에 따라 True/False — 둘 다 OK.
    assert isinstance(meta["llm_fallback_used"], bool)
    assert isinstance(meta["per_controller_fallback"], dict)


def test_api_spec_validates_request_body() -> None:
    """schema sanity — java_sources 빈 list 는 422."""
    client = TestClient(app)
    res = client.post("/api/spec/api", json={"java_sources": []})
    assert res.status_code == 422
