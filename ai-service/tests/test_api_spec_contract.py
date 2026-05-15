"""W8 contract test — backend `/api/analyze/controllers` 응답 형식 검증.

목적: backend 가 응답 형식 변경 시 W8 즉시 깨지게 — 무성 drift 차단.

실 backend 가용 시 e2e 호출. 미가용 시 sample fixture 로 schema 검증만 (W7 패턴 일관).
"""

from __future__ import annotations

from typing import Any

import pytest

from ai_helper_ai.schemas.spec import parse_backend_controllers

# backend 실 응답 sample — W4 단계에서 검증된 형식. 갱신 시 backend 와 같이 변경.
# 형식 drift 시 parse_backend_controllers 가 raise → 이 fixture 와 parse_ 함수 둘 다 update 필요.
_SAMPLE_BACKEND_RESPONSE: list[dict[str, Any]] = [
    {
        "typeFqn": "com.example.UserController",
        "endpoints": [
            {
                "fqId": "com.example.UserController.create(UserCreate)",
                "httpMethod": "POST",
                "path": "/users",
                "parameters": [],
                "requestBody": {"type": "UserCreate", "required": True},
                "responseType": "User",
                "consumes": [],
                "produces": [],
            },
            {
                "fqId": "com.example.UserController.get(java.lang.Long)",
                "httpMethod": "GET",
                "path": "/users/{id}",
                "parameters": [
                    {"name": "id", "type": "java.lang.Long", "in": "PATH", "required": True}
                ],
                "requestBody": None,
                "responseType": "User",
                "consumes": [],
                "produces": [],
            },
        ],
    }
]


def test_sample_backend_response_parses() -> None:
    """sample 이 schema 와 정합 — parse 통과·필드 값 sanity."""
    controllers = parse_backend_controllers(_SAMPLE_BACKEND_RESPONSE)

    assert len(controllers) == 1
    c = controllers[0]
    assert c.typeFqn == "com.example.UserController"
    assert len(c.endpoints) == 2

    post = c.endpoints[0]
    assert post.httpMethod == "POST"
    assert post.path == "/users"
    assert post.requestBody is not None
    assert post.requestBody.type == "UserCreate"
    assert post.requestBody.required is True

    get = c.endpoints[1]
    assert get.httpMethod == "GET"
    assert len(get.parameters) == 1
    assert get.parameters[0].name == "id"
    assert get.parameters[0].in_ == "PATH"  # alias "in" → in_ 매핑 확인.


def test_missing_optional_fields_have_defaults() -> None:
    """backend 가 optional 필드 안 보내도 parse 통과 (consumes/produces/responseType 등 default)."""
    minimal = [
        {
            "typeFqn": "com.example.X",
            "endpoints": [
                {
                    "fqId": "com.example.X.foo()",
                    "httpMethod": "GET",
                    "path": "/",
                    # parameters/requestBody/responseType/consumes/produces 모두 생략
                }
            ],
        }
    ]
    controllers = parse_backend_controllers(minimal)
    assert controllers[0].endpoints[0].parameters == []
    assert controllers[0].endpoints[0].requestBody is None
    assert controllers[0].endpoints[0].responseType == ""


def test_required_field_missing_raises() -> None:
    """fqId/httpMethod/path 같은 필수 필드 누락 시 parse 실패 — drift 즉시 감지."""
    broken = [
        {
            "typeFqn": "com.example.X",
            "endpoints": [{"httpMethod": "GET"}],  # fqId/path 누락
        }
    ]
    with pytest.raises((KeyError, ValueError)):
        parse_backend_controllers(broken)
