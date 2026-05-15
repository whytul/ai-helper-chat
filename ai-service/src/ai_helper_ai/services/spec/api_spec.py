"""W8 API 명세서 생성 — backend 정형 추출 + LLM 보강 + Markdown 합성.

flow (docs/eval/W8_api_spec_design.md):
1. java_sources 각각 → backend `/api/analyze/controllers` 호출 → ControllerSpec list.
2. controller 별 LLM 호출 1회 — description + param_purpose 만 (스코프 제한 D25).
3. validate_llm_output — httpMethod/path/params 모순 시 정형 truth, LLM 보강 통째 무시.
4. Markdown 합성 — anchor 목차 + per-controller 섹션.
5. GenerationMetadata 채워서 응답.

W5 정신 일관: 정형이 absolute truth, LLM 은 보강만.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.spec import (
    ControllerSpec,
    GenerationMetadata,
    LLMEnhancementOutput,
    SpecApiRequest,
    SpecApiResponse,
    parse_backend_controllers,
)

logger = logging.getLogger(__name__)

# LLM 보강 timeout — controller 별. 30s 면 운영 합리선(LLM 다운 시 차단).


# ===== Backend 호출 =====


async def _call_backend_controllers(source: str) -> list[ControllerSpec]:
    """backend `/api/analyze/controllers` 호출. 응답 형식 drift 시 ValueError raise."""
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s,
    ) as client:
        resp = await client.post("/api/analyze/controllers", json={"source": source})
        resp.raise_for_status()
        raw = resp.json()
    return parse_backend_controllers(raw)


# ===== LLM 보강 =====


def _build_llm_prompt(controller: ControllerSpec) -> str:
    """LLM 에 던질 prompt — 스코프 제한 명시 + JSON 형식 강제."""
    endpoint_lines = [
        f"- fqId: {e.fqId}\n  httpMethod: {e.httpMethod}\n  path: {e.path}\n"
        f"  parameters: {[p.name for p in e.parameters]}\n"
        f"  responseType: {e.responseType}"
        for e in controller.endpoints
    ]
    endpoints_block = "\n".join(endpoint_lines)
    return (
        f"다음은 Spring REST Controller `{controller.typeFqn}` 의 endpoint 정형 정보입니다.\n\n"
        f"{endpoints_block}\n\n"
        "각 endpoint 에 대해 다음 두 항목만 한국어로 보강해주세요:\n"
        "1. endpoint_descriptions[fqId]: 이 endpoint 가 무엇을 하는지 한 줄 요약 "
        "(메서드명·path 에서 추론 가능한 범위).\n"
        "2. endpoint_param_purposes[fqId][param_name]: 각 parameter 의 용도 한 줄.\n\n"
        "응답은 반드시 다음 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "endpoint_descriptions": {"<fqId>": "..."},\n'
        '  "endpoint_param_purposes": {"<fqId>": {"<param>": "..."}}\n'
        "}\n\n"
        "주의: 코드에 명시되지 않은 정보(use case, 응답 예시, 에러 케이스, 비즈니스 컨텍스트)는 "
        "추측하지 마세요."
    )


def _validate_llm_output(
    output: LLMEnhancementOutput, controller: ControllerSpec
) -> tuple[bool, str | None]:
    """LLM 출력이 정형과 모순 없는지 — D25 fallback rule.

    검사:
    - endpoint_descriptions / endpoint_param_purposes 의 fqId 가 controller 의 endpoints 에 존재
    - param_purposes 의 param_name 이 endpoint.parameters 에 존재

    위반 시 (False, reason). LLM 이 정형 값(httpMethod/path/params) 자체를 다른 값으로 만들 일은
    이 schema 상 발생 안 함(보강 필드만 받으므로). fqId·param 매칭만 체크.
    """
    endpoints_by_fqid = {e.fqId: e for e in controller.endpoints}
    for fqid in output.endpoint_descriptions:
        if fqid not in endpoints_by_fqid:
            return False, f"unknown fqId in descriptions: {fqid}"
    for fqid, purposes in output.endpoint_param_purposes.items():
        if fqid not in endpoints_by_fqid:
            return False, f"unknown fqId in param_purposes: {fqid}"
        valid_params = {p.name for p in endpoints_by_fqid[fqid].parameters}
        for param_name in purposes:
            if param_name not in valid_params:
                return False, f"unknown param {param_name!r} for {fqid}"
    return True, None


async def _enhance_controller(
    controller: ControllerSpec,
) -> tuple[ControllerSpec, str | None]:
    """LLM 보강 — timeout / parse fail / 모순 시 fallback 으로 정형만 반환.

    Returns:
        (enhanced_controller, fallback_reason). fallback_reason None = 성공.
    """
    client = get_client()
    prompt = _build_llm_prompt(controller)

    try:
        completion = await asyncio.wait_for(
            client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,  # 산출물이라 결정적.
                response_format={"type": "json_object"},
                max_tokens=300,  # W17 D99
            ),
            timeout=settings.llm_timeout_s,
        )
    except TimeoutError:
        logger.warning("api_spec: LLM timeout for %s", controller.typeFqn)
        return controller, "timeout"
    except Exception as e:
        logger.exception("api_spec: LLM error for %s", controller.typeFqn)
        return controller, f"llm_error: {type(e).__name__}"

    content = completion.choices[0].message.content or "{}"
    try:
        parsed = LLMEnhancementOutput.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("api_spec: JSON parse fail for %s: %s", controller.typeFqn, e)
        return controller, "json_parse_error"

    ok, reason = _validate_llm_output(parsed, controller)
    if not ok:
        logger.warning("api_spec: LLM output inconsistent for %s — %s", controller.typeFqn, reason)
        return controller, "inconsistent_with_struct"

    # 보강 적용 — 정형 필드는 건드리지 않고 description/param_purposes 만 채움.
    enhanced_endpoints = [
        e.model_copy(
            update={
                "description": parsed.endpoint_descriptions.get(e.fqId, ""),
                "param_purposes": parsed.endpoint_param_purposes.get(e.fqId, {}),
            }
        )
        for e in controller.endpoints
    ]
    return controller.model_copy(update={"endpoints": enhanced_endpoints}), None


# ===== Markdown 합성 =====


# GitHub markdown 자동 anchor 규약 — 헤더 텍스트 → 소문자 + 공백 hyphen + 특수문자 제거.
_ANCHOR_PATTERN = re.compile(r"[^\w\s-]")


def _slugify(text: str) -> str:
    """GitHub markdown anchor 규약 단순 구현. 목차 link 와 헤더 매칭."""
    s = text.lower().strip()
    s = _ANCHOR_PATTERN.sub("", s)
    s = re.sub(r"\s+", "-", s)
    return s


def _render_markdown(controllers: list[ControllerSpec]) -> str:
    """anchor 목차 + per-controller 섹션 Markdown."""
    lines: list[str] = ["# API Specification", ""]

    # 목차
    lines.append("## Table of Contents")
    lines.append("")
    for c in controllers:
        class_name = c.typeFqn.rsplit(".", 1)[-1]
        lines.append(f"- [{class_name}](#{_slugify(class_name)})")
        for e in c.endpoints:
            header = f"{e.httpMethod} {e.path} — {e.fqId.rsplit('.', 1)[-1]}"
            lines.append(f"  - [{header}](#{_slugify(header)})")
    lines.append("")

    # per-controller 섹션
    for c in controllers:
        class_name = c.typeFqn.rsplit(".", 1)[-1]
        lines.append(f"## {class_name}")
        lines.append("")
        lines.append(f"*FQN: `{c.typeFqn}`*")
        lines.append("")
        for e in c.endpoints:
            ep_header = f"{e.httpMethod} {e.path} — {e.fqId.rsplit('.', 1)[-1]}"
            lines.append(f"### {ep_header}")
            lines.append("")
            if e.description:
                lines.append(e.description)
                lines.append("")

            # Parameters table
            if e.parameters:
                lines.append("**Parameters**:")
                lines.append("")
                lines.append("| Name | Type | In | Required | Purpose |")
                lines.append("|---|---|---|---|---|")
                for p in e.parameters:
                    purpose = e.param_purposes.get(p.name, "")
                    req = "✓" if p.required else ""
                    lines.append(f"| `{p.name}` | `{p.type}` | {p.in_} | {req} | {purpose} |")
                lines.append("")

            if e.requestBody:
                req = "required" if e.requestBody.required else "optional"
                lines.append(f"**Request body**: `{e.requestBody.type}` ({req})")
                lines.append("")

            if e.responseType:
                lines.append(f"**Response**: `{e.responseType}`")
                lines.append("")

            if e.consumes:
                lines.append(f"**Consumes**: {', '.join(f'`{c}`' for c in e.consumes)}")
            if e.produces:
                lines.append(f"**Produces**: {', '.join(f'`{c}`' for c in e.produces)}")
            if e.consumes or e.produces:
                lines.append("")

    return "\n".join(lines)


# ===== Entry =====


async def generate_api_spec(req: SpecApiRequest) -> SpecApiResponse:
    """W8 entry — backend 정형 추출 → LLM 보강 → Markdown 합성."""
    # 1) backend 호출 (각 java_source 별 1회). 부분 실패는 즉시 ValueError → 400.
    all_controllers: list[ControllerSpec] = []
    for src in req.java_sources:
        try:
            controllers = await _call_backend_controllers(src)
        except httpx.HTTPError as e:
            raise ValueError(f"backend call failed: {e}") from e
        all_controllers.extend(controllers)

    # 2) controller 별 LLM 보강 — 동시 호출 (controller 간 독립).
    enhancement_tasks = [_enhance_controller(c) for c in all_controllers]
    results = await asyncio.gather(*enhancement_tasks)

    enhanced: list[ControllerSpec] = []
    fallback_map: dict[str, str] = {}
    for controller, reason in results:
        enhanced.append(controller)
        if reason is not None:
            fallback_map[controller.typeFqn] = reason

    # 3) Markdown 합성.
    markdown = _render_markdown(enhanced)

    # 4) 메타.
    metadata = GenerationMetadata(
        backend_calls=len(req.java_sources),
        llm_calls=len(all_controllers),
        llm_fallback_used=bool(fallback_map),
        per_controller_fallback=fallback_map,
    )
    if fallback_map:
        logger.info(
            "api_spec: completed with fallbacks — %d/%d controllers",
            len(fallback_map),
            len(all_controllers),
        )

    return SpecApiResponse(
        markdown=markdown,
        controllers=enhanced,
        generation_metadata=metadata,
    )
