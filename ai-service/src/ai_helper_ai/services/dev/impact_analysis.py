"""W15 변경 영향 분석 service (docs/eval/W15_impact_analysis_design.md).

flow:
1. backend `/api/analyze/call-graph` 호출 (W4 multi-file resolve, W12/W14 패턴).
2. backend `/api/analyze/callers/{fqId}` BFS — W12 callees 반대 방향 (visited+max_depth).
3. (옵션) search_code 직접 호출 — W4 정형 truth 밖 caller 발견 (D80, agent loop 우회).
4. caller annotation 추출 (정규식 — W13 패턴 재사용) → confidence 휴리스틱 input.
5. LLM call — caller list 한꺼번에 1회, risk_level 평가 + rationale.
6. validate_llm_output — enum/rationale max_length/new caller 차단.
7. confidence 휴리스틱 (W11 D45 패턴 재사용 — depth/edge_count/discovered/annotation).
8. Markdown 합성 — 요약 + 표 + Mermaid graph.

D75 (b) 변경 영향 분석만. D77 (a) 리포트만 (자동 patch X). D78 enum + rationale + confidence.
"""

from __future__ import annotations

import json
import logging
import re
from collections import deque
from typing import Any

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.impact_analysis import (
    AffectedCaller,
    GenerationMetadata,
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
    ImpactRiskAssessment,
    RiskLevel,
)
from ai_helper_ai.schemas.search import SearchRequest
from ai_helper_ai.services import search_service
from ai_helper_ai.services.agent.tools import chunk_id_to_function_id

logger = logging.getLogger(__name__)

_LLM_TIMEOUT_S = 30.0
_RATIONALE_MAX_LEN = 80
_RISK_FALLBACK_TRIGGER = 0.2
_VALID_RISK_LEVELS = {"high", "medium", "low"}

# 정규식 — caller annotation 추출 (W13 패턴 재사용).
_ANNOTATION_RE = re.compile(
    r"^\s*@(RestController|Controller|Service|Repository|Mapper|Entity)\b",
    re.MULTILINE,
)
_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_TOP_LEVEL_TYPE_RE = re.compile(
    r"^\s*public\s+(?:abstract\s+|final\s+)?(class|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)


# ===== Backend =====


async def _analyze_call_graph(sources: list[str]) -> None:
    """backend `/api/analyze/call-graph` 호출 → 영속화. callers endpoint 가 fqId 검색이라
    runId 미사용. W12 패턴 일관."""
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s * 3,
    ) as client:
        resp = await client.post("/api/analyze/call-graph", json={"sources": sources})
        resp.raise_for_status()


async def _bfs_callers(
    target_fq_id: str, max_depth: int
) -> tuple[list[AffectedCaller], int]:
    """backend `/api/analyze/callers/{fqId}` BFS. W12 BFS 반대 방향 — callees → callers.

    한 번 traverse — visited cycle 차단 + 첫 발견 depth 기억 + edge_count 누적.

    Returns: (callers, backend_call_count).
    """
    # caller_fq → (first_seen_depth, edge_count)
    callers_meta: dict[str, tuple[int, int]] = {}
    visited: set[str] = set()
    backend_call_count = 0

    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s,
    ) as client:
        # BFS: (callee_fq_id, depth_from_target)
        queue: deque[tuple[str, int]] = deque([(target_fq_id, 0)])
        while queue:
            fq_id, depth = queue.popleft()
            if fq_id in visited:
                continue
            visited.add(fq_id)
            if depth >= max_depth:
                continue

            resp = await client.get(f"/api/analyze/callers/{fq_id}")
            resp.raise_for_status()
            backend_call_count += 1

            for raw in resp.json():
                if not raw.get("resolved", False):
                    continue
                caller_fq = raw.get("callerFqId", "")
                if not caller_fq:
                    continue
                if caller_fq in callers_meta:
                    # 같은 caller 의 추가 edge — count 누적, depth 는 처음 본 값 유지
                    d, c = callers_meta[caller_fq]
                    callers_meta[caller_fq] = (d, c + 1)
                else:
                    callers_meta[caller_fq] = (depth + 1, 1)
                    queue.append((caller_fq, depth + 1))

    callers = [
        AffectedCaller(
            caller_fq_id=fq,
            caller_short=_caller_short(fq),
            depth=meta[0],
            edge_count=meta[1],
            discovered_via="w4_callers",
            impact=ImpactRiskAssessment(
                risk_level="medium", rationale="", confidence=0.0
            ),
        )
        for fq, meta in sorted(callers_meta.items())
    ]
    return callers, backend_call_count


def _caller_short(fq_id: str) -> str:
    """method fqId → display short. com.example.user.UserController.createUser → UserController."""
    parts = fq_id.rsplit(".", 1)
    if len(parts) != 2:
        return fq_id
    type_fq = parts[0]
    return type_fq.rsplit(".", 1)[-1]


def _fq_to_type(fq_id: str) -> str:
    return fq_id.rsplit(".", 1)[0] if "." in fq_id else fq_id


# ===== Annotation 추출 (W13 패턴) =====


def _extract_class_annotations(sources: list[str], type_fq_id: str) -> str | None:
    """type fq_id 의 source 에서 class annotation 추출. 없으면 클래스명 suffix 휴리스틱.

    Returns: "Controller" / "Service" / "Repository" / "Entity" / None.
    """
    target_pkg, target_cls = type_fq_id.rsplit(".", 1)
    for src in sources:
        pkg_m = _PACKAGE_RE.search(src)
        type_m = _TOP_LEVEL_TYPE_RE.search(src)
        if not pkg_m or not type_m:
            continue
        if pkg_m.group(1) == target_pkg and type_m.group(2) == target_cls:
            anns = {m.group(1) for m in _ANNOTATION_RE.finditer(src)}
            if "RestController" in anns or "Controller" in anns:
                return "Controller"
            if "Service" in anns:
                return "Service"
            if "Repository" in anns or "Mapper" in anns:
                return "Repository"
            if "Entity" in anns:
                return "Entity"
            # suffix fallback
            if target_cls.endswith("Controller"):
                return "Controller"
            if target_cls.endswith("Service"):
                return "Service"
            if target_cls.endswith("Repository") or target_cls.endswith("Mapper"):
                return "Repository"
            return None
    return None


# ===== search_code 보강 (D80, agent loop 우회) =====


async def _augment_with_search(
    target_fq_id: str,
    w4_caller_types: set[str],
    collection: str = "code_chunks",
) -> tuple[list[AffectedCaller], int]:
    """search_code 1회 호출 — W4 정형 truth 밖 caller 발견.

    Returns: (additional_callers, search_call_count).
    """
    method_short = target_fq_id.rsplit(".", 1)[-1] if "." in target_fq_id else target_fq_id
    query = f"{method_short} usage"
    try:
        res = await search_service.search(
            SearchRequest(
                collection=collection,
                query=query,
                top_k=5,
                rerank=True,
            )
        )
    except Exception as e:
        logger.warning("impact_analysis: search_code failed: %s", e)
        return [], 0

    additional: list[AffectedCaller] = []
    seen: set[str] = set()
    for hit in res.hits:
        function_id = chunk_id_to_function_id(hit.id)
        if function_id == target_fq_id:
            continue  # target 자체 제외
        caller_type = _fq_to_type(function_id)
        if caller_type in w4_caller_types or function_id in seen:
            continue
        seen.add(function_id)
        additional.append(
            AffectedCaller(
                caller_fq_id=function_id,
                caller_short=_caller_short(function_id),
                depth=0,  # search_code 발견 = depth 추적 불가
                edge_count=0,
                discovered_via="search_code",
                impact=ImpactRiskAssessment(
                    risk_level="medium", rationale="", confidence=0.0
                ),
            )
        )
    return additional, 1


# ===== Confidence 휴리스틱 (W11 D45 패턴) =====


def compute_impact_confidence(
    depth: int,
    edge_count: int,
    discovered_via: str,
    caller_annotation: str | None,
) -> float:
    """4 신호 가중합. risk_level (LLM) 와 분리 — calibration 분석용 메타.

    가중치 시작값 — 운영 측정 후 조정. accuracy 영향 X.
    """
    # depth: 1→1.0, 2→0.8, 3→0.6, ...
    depth_signal = max(0.0, 1.0 - (max(depth, 1) - 1) * 0.2)
    # edge_count: 0→0.0, 5+→1.0
    edge_signal = min(1.0, edge_count / 5.0)
    via_signal = 1.0 if discovered_via == "w4_callers" else 0.5
    annotation_signal = (
        1.0 if caller_annotation == "Controller"
        else 0.7 if caller_annotation == "Service"
        else 0.4
    )
    confidence = (
        depth_signal * 0.4
        + edge_signal * 0.2
        + via_signal * 0.2
        + annotation_signal * 0.2
    )
    return max(0.0, min(1.0, confidence))


# ===== LLM risk 평가 =====


def _build_risk_prompt(target_fq_id: str, callers: list[AffectedCaller]) -> str:
    caller_lines = [
        f"  - {c.caller_fq_id} (depth={c.depth}, edge_count={c.edge_count}, via={c.discovered_via})"
        for c in callers
    ]
    return (
        f"다음 method 변경 시 영향 받는 caller 들의 위험도를 평가하세요.\n\n"
        f"Target method: {target_fq_id}\n\n"
        f"영향 받는 caller list ({len(callers)}):\n" + "\n".join(caller_lines) + "\n\n"
        "각 caller 별로:\n"
        "- risk_level: 'high' / 'medium' / 'low' 중 하나 (다른 값 X)\n"
        "  - high: production critical path, fallback 없음\n"
        "  - medium: 영향 있음, fallback 가능\n"
        "  - low: 간접 영향, 격리됨\n"
        f"- rationale: 한 줄 자연어 설명 (최대 {_RATIONALE_MAX_LEN}자, 명사구)\n"
        "- 코드에 없는 비즈니스 컨텍스트 추측 X — depth/annotation/edge_count 에서 자연스러운 평가만\n\n"  # noqa: E501
        "응답은 반드시 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "assessments": [\n'
        '    {"caller_fq_id": "...", "risk_level": "high|medium|low", "rationale": "..."},\n'
        "    ...\n"
        "  ]\n"
        "}\n"
    )


async def _call_llm_risk_assessment(
    target_fq_id: str, callers: list[AffectedCaller]
) -> tuple[list[dict[str, Any]], bool]:
    """LLM 한 호출 → 모든 caller 의 risk assessment.

    Returns: (raw assessments, llm_failed).
    """
    if not callers:
        return [], False

    prompt = _build_risk_prompt(target_fq_id, callers)
    try:
        client = get_client()
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": "당신은 JSON 형식만 응답하는 어시스턴트입니다."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            timeout=_LLM_TIMEOUT_S,
        )
    except Exception as e:
        logger.warning("impact_analysis: LLM call failed: %s", e)
        return [], True

    content = resp.choices[0].message.content or ""
    m = re.search(r"\{.*\}", content, re.DOTALL)
    if not m:
        return [], True
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError:
        return [], True
    raw = parsed.get("assessments", [])
    if not isinstance(raw, list):
        return [], True
    return raw, False


def _validate_risk_assessments(
    callers: list[AffectedCaller], raw: list[dict[str, Any]]
) -> tuple[dict[str, tuple[RiskLevel, str]], int]:
    """validate — enum 강제, max_length, new caller 차단. fallback_count 측정.

    Returns: ({caller_fq_id: (risk_level, rationale)}, fallback_count).
    """
    valid_callers = {c.caller_fq_id for c in callers}
    result: dict[str, tuple[RiskLevel, str]] = {}
    fallback = 0

    for item in raw:
        cid = str(item.get("caller_fq_id", "") or "")
        level_raw = str(item.get("risk_level", "") or "").strip().lower()
        rationale = str(item.get("rationale", "") or "").strip()

        if cid not in valid_callers:
            fallback += 1
            continue
        if level_raw not in _VALID_RISK_LEVELS:
            fallback += 1
            continue
        if len(rationale) > _RATIONALE_MAX_LEN:
            rationale = rationale[:_RATIONALE_MAX_LEN]

        # type ignore — Literal 검증은 위에서 함
        result[cid] = (level_raw, rationale)  # type: ignore[assignment]

    return result, fallback


# ===== Markdown =====


def _safe_mermaid_id(fq_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", fq_id)


def _render_markdown(
    target_fq_id: str,
    callers: list[AffectedCaller],
    meta: GenerationMetadata,
) -> str:
    """요약 + 표 + Mermaid graph + 메타."""
    lines = [f"# 변경 영향 분석: {target_fq_id}", ""]

    # 요약
    risk_counts = {"high": 0, "medium": 0, "low": 0}
    for c in callers:
        risk_counts[c.impact.risk_level] += 1
    lines.append("## 영향 요약")
    lines.append("")
    lines.append(f"- 영향 받은 caller 수: {len(callers)}")
    lines.append(
        f"- 위험도 분포: high {risk_counts['high']} / "
        f"medium {risk_counts['medium']} / low {risk_counts['low']}"
    )
    lines.append(f"- W4 callers: {meta.callers_found_w4}")
    lines.append(f"- search_code 보강: {meta.callers_found_search}")
    lines.append("")

    # 표
    if callers:
        lines.append("## 영향 받은 caller list")
        lines.append("")
        lines.append("| Caller | Depth | Discovered | 위험도 | Confidence | Rationale |")
        lines.append("|---|---|---|---|---|---|")
        for c in callers:
            lines.append(
                f"| `{c.caller_fq_id}` | {c.depth} | {c.discovered_via} | "
                f"{c.impact.risk_level} | {c.impact.confidence:.2f} | "
                f"{c.impact.rationale or '-'} |"
            )
        lines.append("")

    # Mermaid graph
    if callers:
        lines.append("## 호출 chain")
        lines.append("")
        lines.append("```mermaid")
        lines.append("graph LR")
        target_safe = _safe_mermaid_id(target_fq_id)
        target_short = _caller_short(target_fq_id)
        lines.append(f"    {target_safe}[{target_short} (target)]")
        for c in callers:
            caller_safe = _safe_mermaid_id(c.caller_fq_id)
            lines.append(f"    {caller_safe}[{c.caller_short}]")
            arrow = "-->" if c.discovered_via == "w4_callers" else "-.->"
            lines.append(f"    {target_safe} {arrow} {caller_safe}")
        lines.append("```")
        lines.append("")

    # 메타
    lines.append("---")
    lines.append("")
    lines.append("**Generation Metadata**")
    lines.append("")
    lines.append(f"- LLM calls: {meta.llm_calls}")
    lines.append(f"- Backend calls: {meta.backend_calls}")
    lines.append(f"- Search calls: {meta.search_calls}")
    lines.append(
        f"- Risk fallback: {meta.risk_fallback_count}/{meta.risk_total_count} "
        f"({meta.risk_fallback_rate * 100:.1f}%)"
    )
    if meta.llm_fallback_used:
        lines.append("- ⚠️ LLM fallback used")

    return "\n".join(lines)


# ===== Entry =====


async def analyze_impact(req: ImpactAnalysisRequest) -> ImpactAnalysisResponse:
    """W15 entry — target method 변경 영향 분석.

    Raises:
        ValueError: backend 호출 실패 — router 가 400 매핑.
    """
    meta = GenerationMetadata()

    # 1. backend call-graph 분석 + 영속화.
    try:
        await _analyze_call_graph(req.java_sources)
        meta.backend_calls += 1
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        raise ValueError(f"backend call-graph failed: {e}") from e

    # 2. backend callers BFS.
    try:
        callers, bfs_calls = await _bfs_callers(req.target_method_fq_id, req.max_depth)
        meta.backend_calls += bfs_calls
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        raise ValueError(f"backend callers BFS failed: {e}") from e
    meta.callers_found_w4 = len(callers)

    # 3. search_code 보강 (D80 — agent loop 우회).
    w4_caller_types = {_fq_to_type(c.caller_fq_id) for c in callers}
    additional, search_calls = await _augment_with_search(
        req.target_method_fq_id, w4_caller_types
    )
    meta.search_calls = search_calls
    meta.callers_found_search = len(additional)
    callers.extend(additional)

    # 4. LLM risk assessment (한꺼번에 1회).
    if callers:
        raw_assessments, llm_failed = await _call_llm_risk_assessment(
            req.target_method_fq_id, callers
        )
        meta.llm_calls += 1
        if llm_failed:
            meta.llm_fallback_used = True
        validated, fallback = _validate_risk_assessments(callers, raw_assessments)
        meta.risk_total_count = len(raw_assessments)
        meta.risk_fallback_count = fallback
        if meta.risk_total_count > 0:
            meta.risk_fallback_rate = fallback / meta.risk_total_count

        # 5. 각 caller 의 risk + confidence 박기.
        for c in callers:
            assessment = validated.get(c.caller_fq_id)
            if assessment:
                level, rationale = assessment
            else:
                level, rationale = "medium", ""  # LLM fallback 시 default

            caller_type = _fq_to_type(c.caller_fq_id)
            annotation = _extract_class_annotations(req.java_sources, caller_type)
            confidence = compute_impact_confidence(
                depth=c.depth,
                edge_count=c.edge_count,
                discovered_via=c.discovered_via,
                caller_annotation=annotation,
            )
            c.impact = ImpactRiskAssessment(
                risk_level=level,  # type: ignore[arg-type]
                rationale=rationale,
                confidence=confidence,
            )

    # D59/D74 패턴 — risk fallback rate ≥ 20% trigger
    if meta.risk_fallback_rate >= _RISK_FALLBACK_TRIGGER:
        logger.warning(
            "impact_analysis: risk fallback %d/%d (≥%.0f%%) — num_ctx hotfix 권고 "
            "(W11/W12/W14 trigger 패턴 일관)",
            meta.risk_fallback_count,
            meta.risk_total_count,
            _RISK_FALLBACK_TRIGGER * 100,
        )

    # 6. Markdown.
    markdown = _render_markdown(req.target_method_fq_id, callers, meta)

    return ImpactAnalysisResponse(
        target_method_fq_id=req.target_method_fq_id,
        affected_callers=callers,
        markdown=markdown,
        generation_metadata=meta,
    )
