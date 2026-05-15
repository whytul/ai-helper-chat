"""W8 API 명세서 산출물 스키마.

설계 (docs/eval/W8_api_spec_design.md, memory D22~D28):
- 정형 + Markdown 양쪽 노출 — 사람용 (markdown) + 미래 OpenAPI 변환용 (controllers 정형).
- `GenerationMetadata` 로 추적성 (W7 stopped_reason 패턴 일관).
- LLM 보강 스코프 제한 — description / param_purpose 만
  (use_case/response_example 등은 환각 위험으로 제외).
- 모든 응답 필드 항상 존재 (Optional 회피).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ===== Request =====


class SpecApiRequest(BaseModel):
    # 1차 가치 검증 — raw source 콘텐츠 list (D26). 운영 source 저장소(backend 가 .java 보관)는 W17.
    java_sources: list[str] = Field(min_length=1)


# ===== Backend 응답 1:1 매핑 (정형 truth) =====


class EndpointParameter(BaseModel):
    """backend EndpointParameter — name/type/in/required. 정형 절대 truth."""

    name: str
    type: str
    in_: str = Field(alias="in")  # "in" 은 python 예약어 — alias.
    required: bool

    model_config = {"populate_by_name": True}


class EndpointBody(BaseModel):
    """backend EndpointBody — type/required."""

    type: str
    required: bool


class EndpointSpec(BaseModel):
    """backend EndpointAnalysis + LLM 보강 필드.

    정형 필드(httpMethod/path/parameters/responseType 등)는 backend 응답 그대로 — LLM 이
    이걸 모순되게 만들면 fallback (validate_llm_output 으로 차단).
    LLM 보강 필드는 description / param_purposes 만 — 환각 위험 낮은 영역.
    """

    # 정형 (backend 응답 1:1)
    fqId: str  # noqa: N815 — backend 필드명 유지.
    httpMethod: str  # noqa: N815
    path: str
    parameters: list[EndpointParameter] = Field(default_factory=list)
    requestBody: EndpointBody | None = None  # noqa: N815
    responseType: str = ""  # noqa: N815
    consumes: list[str] = Field(default_factory=list)
    produces: list[str] = Field(default_factory=list)
    # LLM 보강 (스코프 제한 — D25)
    description: str = ""  # 한 줄 요약 (LLM 보강). fallback 시 빈 문자열.
    param_purposes: dict[str, str] = Field(default_factory=dict)  # param name → 용도 설명.


class ControllerSpec(BaseModel):
    """backend ControllerApiAnalysis + endpoints (EndpointSpec)."""

    typeFqn: str  # noqa: N815 — backend 필드명. e.g. "com.example.user.UserController"
    endpoints: list[EndpointSpec] = Field(default_factory=list)


# ===== Generation Metadata =====


class GenerationMetadata(BaseModel):
    """W7 stopped_reason 패턴 일관 — 추적성·운영 모니터링.

    backend_calls: java_sources 개수만큼 호출 (각 .java 별 1회).
    llm_calls: controller 개수만큼 (controller 별 1회 — D24).
    llm_fallback_used: 한 번이라도 fallback 됐나.
    per_controller_fallback: {controller_fqn: reason} — 어느 controller 가 왜 fallback.
        reason 표준 값: "timeout" / "json_parse_error" / "inconsistent_with_struct" / "llm_error".
    """

    backend_calls: int = 0
    llm_calls: int = 0
    llm_fallback_used: bool = False
    per_controller_fallback: dict[str, str] = Field(default_factory=dict)


class SpecApiResponse(BaseModel):
    """모두 항상 존재 (Optional 회피) — W7/D9 응답 일관 원칙."""

    markdown: str
    controllers: list[ControllerSpec] = Field(default_factory=list)
    generation_metadata: GenerationMetadata = Field(default_factory=GenerationMetadata)


# ===== LLM 보강 입출력 (내부) =====


class LLMEnhancementOutput(BaseModel):
    """LLM 이 controller 별로 만들 출력 schema — JSON 강제. 스코프 제한.

    LLM 이 이 형식 깨면 (JSON parse fail) fallback (D25).
    """

    # 각 endpoint fqId → description.
    endpoint_descriptions: dict[str, str] = Field(default_factory=dict)
    # 각 endpoint fqId → {param_name: purpose}.
    endpoint_param_purposes: dict[str, dict[str, str]] = Field(default_factory=dict)


# ===== Helper — backend 응답 parse 시 사용 =====


def parse_backend_controllers(
    raw: list[dict[str, Any]],
) -> list[ControllerSpec]:
    """backend `/api/analyze/controllers` 응답 → ControllerSpec list.

    contract test 가 이 함수 사용 — 응답 형식 drift 즉시 감지.
    """
    result: list[ControllerSpec] = []
    for c in raw:
        endpoints = [
            EndpointSpec(
                fqId=e["fqId"],
                httpMethod=e["httpMethod"],
                path=e["path"],
                parameters=[EndpointParameter.model_validate(p) for p in e.get("parameters", [])],
                requestBody=(
                    EndpointBody.model_validate(e["requestBody"])
                    if e.get("requestBody") is not None
                    else None
                ),
                responseType=e.get("responseType", ""),
                consumes=list(e.get("consumes", [])),
                produces=list(e.get("produces", [])),
            )
            for e in c.get("endpoints", [])
        ]
        result.append(ControllerSpec(typeFqn=c["typeFqn"], endpoints=endpoints))
    return result
