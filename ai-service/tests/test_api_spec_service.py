"""W8 api_spec 단위 — backend HTTP / chat 모킹, fallback rule 검증.

LLM 보강 스코프 제한 / fallback 5종(timeout / json / inconsistent / llm_error / happy) 모두 검증.
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.spec import (
    ControllerSpec,
    EndpointParameter,
    EndpointSpec,
    SpecApiRequest,
)
from ai_helper_ai.services.spec import api_spec
from ai_helper_ai.services.spec.api_spec import (
    _render_markdown,
    _slugify,
    _validate_llm_output,
)


def _controller(typeFqn: str = "com.example.UserController") -> ControllerSpec:  # noqa: N803
    return ControllerSpec(
        typeFqn=typeFqn,
        endpoints=[
            EndpointSpec(
                fqId=f"{typeFqn}.createUser(UserDto)",
                httpMethod="POST",
                path="/users",
                parameters=[
                    EndpointParameter(name="dto", type="UserDto", in_="body", required=True)
                ],
                responseType="User",
            ),
            EndpointSpec(
                fqId=f"{typeFqn}.getUser(Long)",
                httpMethod="GET",
                path="/users/{id}",
                parameters=[
                    EndpointParameter(name="id", type="Long", in_="path", required=True)
                ],
                responseType="User",
            ),
        ],
    )


def _backend_raw(typeFqn: str = "com.example.UserController") -> list[dict[str, Any]]:  # noqa: N803
    """_controller 와 같은 데이터를 backend 응답 JSON 형식으로."""
    return [
        {
            "typeFqn": typeFqn,
            "endpoints": [
                {
                    "fqId": f"{typeFqn}.createUser(UserDto)",
                    "httpMethod": "POST",
                    "path": "/users",
                    "parameters": [
                        {"name": "dto", "type": "UserDto", "in": "body", "required": True}
                    ],
                    "requestBody": None,
                    "responseType": "User",
                    "consumes": [],
                    "produces": [],
                },
                {
                    "fqId": f"{typeFqn}.getUser(Long)",
                    "httpMethod": "GET",
                    "path": "/users/{id}",
                    "parameters": [
                        {"name": "id", "type": "Long", "in": "path", "required": True}
                    ],
                    "requestBody": None,
                    "responseType": "User",
                    "consumes": [],
                    "produces": [],
                },
            ],
        }
    ]


@pytest.fixture
def patched(monkeypatch):
    """backend HTTP + LLM client 모킹 헬퍼."""
    backend_mock = AsyncMock()
    chat_mock = AsyncMock()

    async def fake_backend(source: str):
        return [ControllerSpec.model_validate(c) for c in _backend_raw()]

    # _call_backend_controllers 통째 patch (i' 패턴) — httpx 까지 가짜 응답 만들기 부담.
    monkeypatch.setattr(api_spec, "_call_backend_controllers", fake_backend)
    backend_mock.side_effect = fake_backend

    class _Wrap:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                create = chat_mock

    monkeypatch.setattr(api_spec, "get_client", lambda: _Wrap())

    class _P:
        backend = backend_mock
        chat = chat_mock

    return _P()


def _completion(content: str):
    """Fake LLM completion — content string."""
    from dataclasses import dataclass

    @dataclass
    class _Msg:
        content: str

    @dataclass
    class _Choice:
        message: _Msg

    @dataclass
    class _Comp:
        choices: list

    return _Comp(choices=[_Choice(message=_Msg(content=content))])


# ===== Fallback rule 5종 =====


async def test_happy_path_llm_enhancement_applied(patched) -> None:
    """정상 — LLM 응답이 정형과 일치, description/param_purposes 채워짐."""
    fqid_create = "com.example.UserController.createUser(UserDto)"
    fqid_get = "com.example.UserController.getUser(Long)"
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "endpoint_descriptions": {
                    fqid_create: "신규 사용자 생성",
                    fqid_get: "사용자 단건 조회",
                },
                "endpoint_param_purposes": {
                    fqid_create: {"dto": "신규 사용자 정보"},
                    fqid_get: {"id": "조회할 사용자 식별자"},
                },
            }
        )
    )

    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    assert res.generation_metadata.llm_fallback_used is False
    assert res.generation_metadata.per_controller_fallback == {}
    assert res.controllers[0].endpoints[0].description == "신규 사용자 생성"
    assert res.controllers[0].endpoints[0].param_purposes == {"dto": "신규 사용자 정보"}


async def test_llm_timeout_fallback(patched) -> None:
    """LLM timeout → fallback, 정형 데이터만 + description 빈 문자열."""
    patched.chat.side_effect = TimeoutError("simulated")
    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_controller_fallback
    assert fb == {"com.example.UserController": "timeout"}
    assert res.generation_metadata.llm_fallback_used is True
    # 정형은 그대로.
    assert res.controllers[0].endpoints[0].httpMethod == "POST"
    assert res.controllers[0].endpoints[0].description == ""


async def test_llm_json_parse_fallback(patched) -> None:
    """LLM 이 JSON 깨진 응답 → json_parse_error."""
    patched.chat.return_value = _completion("not json {")
    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    assert res.generation_metadata.per_controller_fallback == {
        "com.example.UserController": "json_parse_error"
    }


async def test_llm_inconsistent_fqid_fallback(patched) -> None:
    """LLM 이 존재하지 않는 fqId 사용 → inconsistent_with_struct."""
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "endpoint_descriptions": {"com.example.UserController.ghost(int)": "유령"},
                "endpoint_param_purposes": {},
            }
        )
    )
    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    assert res.generation_metadata.per_controller_fallback == {
        "com.example.UserController": "inconsistent_with_struct"
    }
    # 정형 그대로.
    assert res.controllers[0].endpoints[0].description == ""


async def test_llm_unknown_param_fallback(patched) -> None:
    """LLM 이 존재하지 않는 param 사용 → inconsistent_with_struct."""
    fqid = "com.example.UserController.createUser(UserDto)"
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "endpoint_descriptions": {},
                "endpoint_param_purposes": {fqid: {"ghost_param": "유령"}},
            }
        )
    )
    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    assert (
        res.generation_metadata.per_controller_fallback["com.example.UserController"]
        == "inconsistent_with_struct"
    )


async def test_llm_generic_error_fallback(patched) -> None:
    """LLM 호출 자체 raise → llm_error 분류."""
    patched.chat.side_effect = RuntimeError("upstream 503")
    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))

    reason = res.generation_metadata.per_controller_fallback["com.example.UserController"]
    assert reason.startswith("llm_error:")


# ===== validate_llm_output 단위 =====


def test_validate_accepts_partial_coverage() -> None:
    """모든 endpoint 가 description 들어가지 않아도 OK — 일부 비어 있어도 정형은 살아있음."""
    from ai_helper_ai.schemas.spec import LLMEnhancementOutput

    ctrl = _controller()
    output = LLMEnhancementOutput(endpoint_descriptions={ctrl.endpoints[0].fqId: "x"})
    ok, reason = _validate_llm_output(output, ctrl)
    assert ok is True
    assert reason is None


def test_validate_rejects_unknown_fqid() -> None:
    from ai_helper_ai.schemas.spec import LLMEnhancementOutput

    ctrl = _controller()
    output = LLMEnhancementOutput(endpoint_descriptions={"ghost": "x"})
    ok, reason = _validate_llm_output(output, ctrl)
    assert ok is False
    assert "ghost" in reason


# ===== Markdown anchor sanity =====


def test_markdown_has_toc_and_anchors() -> None:
    """목차의 anchor link 가 헤더 slugify 결과와 일치 — GitHub markdown 호환."""
    ctrl = _controller()
    md = _render_markdown([ctrl])

    assert "## Table of Contents" in md
    assert "## UserController" in md  # GitHub auto-anchor → #usercontroller
    assert "[UserController](#usercontroller)" in md
    # endpoint header — "POST /users — createUser(UserDto)". method name+paramTypes 포함이
    # 정확(overload 구별). anchor 는 _slugify(헤더 텍스트) 와 일치해야 GitHub markdown 링크 동작.
    header_text = "POST /users — createUser(UserDto)"
    expected_slug = _slugify(header_text)
    assert f"### {header_text}" in md
    assert f"[{header_text}](#{expected_slug})" in md


def test_markdown_renders_parameters_table_and_response() -> None:
    ctrl = _controller()
    # 보강 적용 시뮬레이션 — model_copy.
    enhanced = ctrl.model_copy(
        update={
            "endpoints": [
                ctrl.endpoints[0].model_copy(
                    update={"description": "신규 사용자 생성", "param_purposes": {"dto": "정보"}}
                ),
                ctrl.endpoints[1],
            ]
        }
    )
    md = _render_markdown([enhanced])

    assert "신규 사용자 생성" in md
    assert "| `dto` | `UserDto` | body | ✓ | 정보 |" in md
    assert "**Response**: `User`" in md


# ===== Backend 호출 실패 → 400 =====


async def test_backend_http_failure_raises_value_error(monkeypatch) -> None:
    """backend 호출 실패 시 ValueError → router 가 400 매핑."""
    import httpx

    async def fake_backend(source: str):
        raise httpx.ConnectError("backend down")

    monkeypatch.setattr(api_spec, "_call_backend_controllers", fake_backend)

    with pytest.raises(ValueError, match="backend call failed"):
        await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// src"]))


# ===== Multiple controllers 동시 LLM 호출 =====


async def test_multiple_controllers_each_get_llm_call(patched) -> None:
    """controller 별 LLM 1회 — backend_calls=입력 수, llm_calls=controller 수."""

    async def fake_backend_two(source: str):
        # 한 source 에 2 controller 가 있는 가상 케이스.
        return [
            ControllerSpec.model_validate(c)
            for c in _backend_raw("com.example.UserController")
            + _backend_raw("com.example.OrderController")
        ]

    patched.backend.side_effect = fake_backend_two
    # api_spec module 변수도 패치 (monkeypatch 가 부분 patch 라 직접 갱신).
    import ai_helper_ai.services.spec.api_spec as mod

    mod._call_backend_controllers = fake_backend_two

    # 모든 controller 가 happy path (LLM 응답).
    patched.chat.return_value = _completion(
        json.dumps({"endpoint_descriptions": {}, "endpoint_param_purposes": {}})
    )

    res = await api_spec.generate_api_spec(SpecApiRequest(java_sources=["// s1"]))
    assert res.generation_metadata.backend_calls == 1
    assert res.generation_metadata.llm_calls == 2  # 2 controllers
