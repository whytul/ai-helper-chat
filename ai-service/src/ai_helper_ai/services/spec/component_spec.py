"""W13 컴포넌트 설계서 service (docs/eval/W13_component_design.md).

flow:
1. backend `/api/analyze/call-graph` 호출 (W4 부채 #13 closed 의존, sources: List<String>)
   — multi-file resolve 결과 (runId, edges) 응답.
2. ai-service 측 정규식 파싱으로 각 source 의 (fq_id, class_name, annotations,
   is_interface) 추출 — backend 호출 N+1 회피.
3. domain (package prefix 휴리스틱) + layer (annotation + suffix fallback) 추출.
4. components aggregation — fq_id → (domain, layer) → Component.classes 묶음.
5. dependency edges aggregation — call_edges → DependencyEdge (self-edge 제외,
   unresolved 무시, cross_domain flag 자동).
6. LLM component description 한꺼번에 1회 호출 — D64 화이트리스트 (description only,
   max 50자 명사구). dependency description 은 Phase 2 부채 (환각 영역).
7. validate_llm_output — 길이/명사구 가드, fallback rate 측정.
8. Mermaid `graph LR` + subgraph(domain) 렌더, 점선 cross-domain edge.
9. 통합 markdown — mermaid + 매트릭스 + 상세 + cross-domain 표 + 메타 footer.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.component import (
    Component,
    DependencyEdge,
    GenerationMetadata,
    Layer,
    SpecComponentRequest,
    SpecComponentResponse,
)

logger = logging.getLogger(__name__)

_DESC_MAX_LEN = 50
_DESCRIPTION_FALLBACK_TRIGGER = 0.2  # W11/W12 trigger 패턴 일관

# ===== 정규식 — source 파싱 (backend N+1 회피) =====

# 정형 Spring annotation. lookbehind 없이 word boundary 로 단순.
_ANNOTATION_RE = re.compile(
    r"^\s*@(RestController|Controller|Service|Repository|Mapper|Entity)\b",
    re.MULTILINE,
)
_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
# public top-level class/interface/enum/record. inner type 은 1차 미커버 (Phase 2).
_TOP_LEVEL_TYPE_RE = re.compile(
    r"^\s*public\s+(?:abstract\s+|final\s+)?(class|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)

# 동사 종결 차단 (description 명사구 강제). "처리한다", "박힌다" 등.
_VERB_SUFFIX_RE = re.compile(r"(다|이다|함|는)\s*$")


# ===== Source 파싱 =====


def _extract_class_info(source: str) -> tuple[str | None, str | None, set[str], bool]:
    """source → (fq_id, class_name, annotations, is_interface).

    public top-level type 1개 가정 (W4 source set 패턴 일관 — 단일 .java per file).
    inner type 은 1차 미커버, Phase 2 부채.
    """
    pkg_m = _PACKAGE_RE.search(source)
    pkg = pkg_m.group(1) if pkg_m else ""

    type_m = _TOP_LEVEL_TYPE_RE.search(source)
    if not type_m:
        return None, None, set(), False
    kind = type_m.group(1)
    cls_name = type_m.group(2)
    is_interface = kind == "interface"

    annotations = {m.group(1) for m in _ANNOTATION_RE.finditer(source)}

    fq_id = f"{pkg}.{cls_name}" if pkg else cls_name
    return fq_id, cls_name, annotations, is_interface


def _extract_domain(fq_id: str) -> str:
    """com.example.{domain}.* → {domain}. 1차 hardcoded prefix.

    Phase 2 부채: 운영 시 다양한 package prefix (TLD 자동 추출 등).
    """
    parts = fq_id.split(".")
    if len(parts) >= 4 and parts[0] == "com" and parts[1] == "example":
        return parts[2]
    if len(parts) >= 2:
        return parts[1]
    return "unknown"


def _resolve_layer(class_name: str | None, annotations: set[str], is_interface: bool) -> Layer:
    """annotation 우선, 없으면 클래스명 suffix. interface + suffix 없음 → Repository."""
    if "RestController" in annotations or "Controller" in annotations:
        return "Controller"
    if "Service" in annotations:
        return "Service"
    if "Repository" in annotations or "Mapper" in annotations:
        return "Repository"
    if "Entity" in annotations:
        return "Entity"

    if class_name:
        if class_name.endswith("Controller"):
            return "Controller"
        if class_name.endswith("Service") or class_name.endswith("ServiceImpl"):
            return "Service"
        if (
            class_name.endswith("Repository")
            or class_name.endswith("Mapper")
            or class_name.endswith("Dao")
        ):
            return "Repository"

    # interface + 위 suffix 없음 → Spring Data 관용 Repository
    if is_interface and class_name and not class_name.endswith("Dto"):
        return "Repository"
    return "Other"


def _component_id(domain: str, layer: str) -> str:
    """{Domain.capitalize()}.{layer}. e.g., "User.Controller"."""
    return f"{domain[:1].upper()}{domain[1:]}.{layer}"


def _fq_to_type(fq_id: str) -> str:
    """method fqId → type fqId. 마지막 segment 제거.

    `pkg.Type.method` → `pkg.Type`. nested type (`pkg.Outer.Inner.m`) → `pkg.Outer.Inner`.
    """
    return fq_id.rsplit(".", 1)[0] if "." in fq_id else fq_id


# ===== Backend =====


async def _analyze_call_graph(sources: list[str]) -> tuple[int | None, list[dict[str, Any]]]:
    """backend `/api/analyze/call-graph` 호출 → (runId, edges).

    multi-file resolve 활용 (W4 부채 #13 closed). edges 는 즉시 응답 — `/callees`
    traversal 불필요 (전체 edge 그래프 한꺼번에).
    """
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s * 3,  # 큰 source set 분석 여유
    ) as client:
        resp = await client.post("/api/analyze/call-graph", json={"sources": sources})
        resp.raise_for_status()
        data = resp.json()
    return data.get("runId"), data.get("edges", [])


# ===== Aggregation =====


def _aggregate_components(
    class_to_info: dict[str, tuple[str, Layer, str]],
) -> list[Component]:
    """fq_id → (domain, layer, simple_name) 매핑 → Component list."""
    by_id: dict[str, Component] = {}
    for fq_id, (domain, layer, _) in class_to_info.items():
        comp_id = _component_id(domain, layer)
        if comp_id not in by_id:
            by_id[comp_id] = Component(
                id=comp_id, domain=domain, layer=layer, classes=[], description=""
            )
        by_id[comp_id].classes.append(fq_id)
    # sorted for deterministic order (domain → layer)
    return sorted(by_id.values(), key=lambda c: (c.domain, c.layer))


def _aggregate_dependencies(
    edges: list[dict[str, Any]],
    class_to_info: dict[str, tuple[str, Layer, str]],
) -> tuple[list[DependencyEdge], int]:
    """call_edges → DependencyEdge list. self-edge 제외, unresolved 무시, source 셋
    밖 (JDK 등) 무시. cross_domain flag 자동.

    Returns: (edges, unresolved_skipped_count).
    """
    unresolved = 0
    seen: dict[tuple[str, str], int] = {}

    for raw in edges:
        if not raw.get("resolved", False):
            unresolved += 1
            continue
        caller_type = _fq_to_type(raw.get("callerFqId", ""))
        callee_type = _fq_to_type(raw.get("calleeFqId", ""))
        if caller_type not in class_to_info or callee_type not in class_to_info:
            continue  # source set 밖 (JDK 등) — 무시
        from_domain, from_layer, _ = class_to_info[caller_type]
        to_domain, to_layer, _ = class_to_info[callee_type]
        from_id = _component_id(from_domain, from_layer)
        to_id = _component_id(to_domain, to_layer)
        if from_id == to_id:
            continue  # self-edge (같은 컴포넌트 내부 호출) 무시
        key = (from_id, to_id)
        seen[key] = seen.get(key, 0) + 1

    result = [
        DependencyEdge(
            from_component=k[0],
            to_component=k[1],
            cross_domain=k[0].split(".", 1)[0] != k[1].split(".", 1)[0],
            edge_count=v,
        )
        for k, v in seen.items()
    ]
    # deterministic order
    result.sort(key=lambda d: (d.from_component, d.to_component))
    return result, unresolved


# ===== LLM description =====


def _build_description_prompt(components: list[Component]) -> str:
    comp_lines = [
        f"  - {c.id} (domain={c.domain}, layer={c.layer}, "
        f"classes={', '.join(_short_name(cls) for cls in c.classes)})"
        for c in components
    ]
    return (
        "다음 시스템 컴포넌트들에 대해 짧은 description 을 응답하세요.\n"
        f"- 최대 {_DESC_MAX_LEN}자, 명사구 (예: '사용자 REST API 진입점', '주문 비즈니스 로직')\n"
        "- 코드에 없는 비즈니스 컨텍스트 추측 X — 클래스명/layer 에서 자연스러운 의미만\n"
        "- 동사 종결 X (~한다, ~이다 등)\n\n"
        "응답은 반드시 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "descriptions": [\n'
        '    {"component_id": "User.Controller", "description": "..."},\n'
        "    ...\n"
        "  ]\n"
        "}\n\n"
        f"Components ({len(components)}):\n" + "\n".join(comp_lines)
    )


async def _call_llm_descriptions(
    components: list[Component],
) -> tuple[list[dict[str, Any]], bool]:
    """components → LLM 한 호출 → descriptions raw list.

    Returns: (descriptions, llm_failed). 실패 시 ([], True) — chain 보존, description
    빈 상태로 render.
    """
    if not components:
        return [], False

    prompt = _build_description_prompt(components)
    try:
        client = get_client()
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": "당신은 JSON 형식만 응답하는 어시스턴트입니다."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            timeout=settings.llm_timeout_s,
            max_tokens=1000,  # W17 D99
        )
    except Exception as e:
        logger.warning("component_spec: LLM call failed: %s", e)
        return [], True

    content = resp.choices[0].message.content or ""
    m = re.search(r"\{.*\}", content, re.DOTALL)
    if not m:
        logger.warning("component_spec: LLM response missing JSON block")
        return [], True
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        logger.warning("component_spec: LLM JSON parse failed: %s", e)
        return [], True

    raw = parsed.get("descriptions", [])
    if not isinstance(raw, list):
        return [], True
    return raw, False


def _validate_descriptions(
    components: list[Component], raw: list[dict[str, Any]]
) -> tuple[dict[str, str], int]:
    """raw descriptions → {comp_id: desc} map + fallback_count.

    D64 화이트리스트: max_length 50 + 명사구 (동사 종결 차단). component_id 가 chain
    밖이면 fallback. fallback 시 description 빈 상태로 chain 보존.
    """
    valid_ids = {c.id for c in components}
    result: dict[str, str] = {}
    fallback = 0

    for item in raw:
        cid = str(item.get("component_id", "") or "")
        desc = str(item.get("description", "") or "").strip()

        if cid not in valid_ids:
            fallback += 1
            continue
        if not desc:
            fallback += 1
            continue
        if len(desc) > _DESC_MAX_LEN:
            fallback += 1
            continue
        if _VERB_SUFFIX_RE.search(desc):
            fallback += 1
            continue

        result[cid] = desc[:_DESC_MAX_LEN]

    return result, fallback


# ===== Mermaid render =====


def _safe_mermaid_id(comp_id: str) -> str:
    """User.Controller → User_Controller (Mermaid 노드 id 안전선 — `.` 부적합)."""
    return comp_id.replace(".", "_")


def _render_mermaid(components: list[Component], dependencies: list[DependencyEdge]) -> str:
    """graph LR + domain subgraph + 점선 cross-domain edge.

    component 가 없거나 dependency 없어도 fallback (빈 graph 라도 syntax 유효).
    """
    if not components:
        return "graph LR\n    %% (no components)\n"

    by_domain: dict[str, list[Component]] = {}
    for c in components:
        by_domain.setdefault(c.domain, []).append(c)

    lines = ["graph LR"]
    for domain in sorted(by_domain.keys()):
        comps = sorted(by_domain[domain], key=lambda x: x.layer)
        domain_safe = _safe_mermaid_id(domain)
        lines.append(f"    subgraph {domain_safe}[{domain[:1].upper()}{domain[1:]} domain]")
        for c in comps:
            safe_id = _safe_mermaid_id(c.id)
            lines.append(f"        {safe_id}[{c.id}]")
        lines.append("    end")

    if dependencies:
        lines.append("")
        for dep in dependencies:
            arrow = "-.->|cross|" if dep.cross_domain else "-->"
            lines.append(
                f"    {_safe_mermaid_id(dep.from_component)} {arrow} "
                f"{_safe_mermaid_id(dep.to_component)}"
            )

    return "\n".join(lines)


# ===== Markdown =====


def _short_name(fq_id: str) -> str:
    """fq_id 의 마지막 segment (display)."""
    return fq_id.rsplit(".", 1)[-1] if "." in fq_id else fq_id


_ALL_LAYERS: tuple[Layer, ...] = ("Controller", "Service", "Repository", "Entity", "Other")


def _compose_markdown(
    components: list[Component],
    dependencies: list[DependencyEdge],
    mermaid: str,
    meta: GenerationMetadata,
) -> str:
    lines = ["# 컴포넌트 설계서", "", "## 시스템 컴포넌트 다이어그램", ""]
    lines.append("```mermaid")
    lines.append(mermaid)
    lines.append("```")
    lines.append("")

    # 매트릭스
    domains = sorted({c.domain for c in components})
    matrix_idx: dict[str, dict[Layer, list[Component]]] = {}
    for c in components:
        matrix_idx.setdefault(c.domain, {}).setdefault(c.layer, []).append(c)

    lines.append("## 컴포넌트 매트릭스")
    lines.append("")
    lines.append("| domain | " + " | ".join(_ALL_LAYERS) + " |")
    lines.append("|---|" + "---|" * len(_ALL_LAYERS))
    for d in domains:
        row = [d]
        for layer in _ALL_LAYERS:
            comps_at = matrix_idx.get(d, {}).get(layer, [])
            if comps_at:
                # 같은 cell 의 클래스들 short name join
                names: list[str] = []
                for c in comps_at:
                    names.extend(_short_name(cls) for cls in c.classes)
                row.append(", ".join(names))
            else:
                row.append("∅")
        lines.append("| **" + d + "** | " + " | ".join(row[1:]) + " |")
    lines.append("")

    # 상세
    lines.append("## 컴포넌트 상세")
    lines.append("")
    for c in components:
        lines.append(f"### {c.id}")
        lines.append("")
        lines.append(f"- domain: {c.domain}")
        lines.append(f"- layer: {c.layer}")
        lines.append(f"- classes: {', '.join(c.classes)}")
        if c.description:
            lines.append(f"- description: {c.description}")
        lines.append("")

    # cross-domain
    cross = [d for d in dependencies if d.cross_domain]
    if cross:
        lines.append("## Cross-domain dependencies")
        lines.append("")
        lines.append("| from | to | edges |")
        lines.append("|---|---|---|")
        for d in cross:
            lines.append(f"| {d.from_component} | {d.to_component} | {d.edge_count} |")
        lines.append("")

    # 메타 footer
    lines.append("---")
    lines.append("")
    lines.append("**Generation Metadata**")
    lines.append("")
    lines.append(f"- Components: {meta.components_found}")
    lines.append(
        f"- Dependencies: {meta.dependency_edges_found} (cross-domain: {meta.cross_domain_edges})"
    )
    lines.append(
        f"- Description fallback: {meta.description_fallback_count}/"
        f"{meta.description_total_count} "
        f"({meta.description_fallback_rate * 100:.1f}%)"
    )
    lines.append(f"- Backend calls: {meta.backend_calls}")
    lines.append(f"- Unresolved edges skipped: {meta.unresolved_edges_skipped}")
    if meta.llm_fallback_used:
        lines.append("- ⚠️ LLM fallback used (some descriptions missing)")

    return "\n".join(lines)


# ===== Entry =====


async def generate_component_design(req: SpecComponentRequest) -> SpecComponentResponse:
    """W13 entry — multi-file 분석 + domain×layer aggregation + LLM description + Mermaid.

    Raises:
        ValueError: backend 호출 실패 (5xx, timeout, parse) — router 가 400 매핑.
    """
    # 1. backend call-graph 분석.
    try:
        _run_id, edges = await _analyze_call_graph(req.java_sources)
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        raise ValueError(f"backend call-graph failed: {e}") from e

    meta = GenerationMetadata(backend_calls=1)

    # 2. source 파싱 — class_to_info 매핑.
    class_to_info: dict[str, tuple[str, Layer, str]] = {}
    for source in req.java_sources:
        fq_id, cls_name, annotations, is_interface = _extract_class_info(source)
        if fq_id is None or cls_name is None:
            continue
        domain = _extract_domain(fq_id)
        layer = _resolve_layer(cls_name, annotations, is_interface)
        class_to_info[fq_id] = (domain, layer, cls_name)

    # 3. components aggregation.
    components = _aggregate_components(class_to_info)
    meta.components_found = len(components)

    # 4. dependency edges aggregation.
    deps, unresolved = _aggregate_dependencies(edges, class_to_info)
    meta.dependency_edges_found = len(deps)
    meta.cross_domain_edges = sum(1 for d in deps if d.cross_domain)
    meta.unresolved_edges_skipped = unresolved

    # 5. LLM description (한꺼번에 1회).
    if components:
        raw_descs, llm_failed = await _call_llm_descriptions(components)
        meta.llm_calls = 1
        if llm_failed:
            meta.llm_fallback_used = True
        validated, fallback = _validate_descriptions(components, raw_descs)
        meta.description_total_count = len(raw_descs)
        meta.description_fallback_count = fallback
        if meta.description_total_count > 0:
            meta.description_fallback_rate = fallback / meta.description_total_count

        for c in components:
            if c.id in validated:
                c.description = validated[c.id]

    # D64 trigger — description fallback rate ≥ 20% 시 num_ctx hotfix 권고.
    if meta.description_fallback_rate >= _DESCRIPTION_FALLBACK_TRIGGER:
        logger.warning(
            "component_spec: description fallback %d/%d (≥%.0f%%) — D59 trigger 패턴 일관: "
            "num_ctx hotfix 권장 (Modelfile gemma4-e4b-16k)",
            meta.description_fallback_count,
            meta.description_total_count,
            _DESCRIPTION_FALLBACK_TRIGGER * 100,
        )

    # 6. Mermaid + Markdown.
    mermaid = _render_mermaid(components, deps)
    markdown = _compose_markdown(components, deps, mermaid, meta)

    return SpecComponentResponse(
        components=components,
        dependencies=deps,
        mermaid=mermaid,
        markdown=markdown,
        generation_metadata=meta,
    )
