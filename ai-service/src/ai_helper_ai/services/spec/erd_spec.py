"""W9 ERD 생성 — backend 정형 + bidirectional dedup + LLM 보강 + Mermaid + Markdown.

flow (docs/eval/W9_erd_design.md):
1. java_sources 각각 → backend `/api/analyze/entities` → EntitySpec list.
2. bidirectional dedup — mappedBy 있는 inverse side 제거 (owning side 만 살아남음).
3. entity 별 LLM 보강 1회 — entity description + relationship descriptions (max 30 chars).
4. validate_llm_output — 길이/모순 차단, fallback rule.
5. Mermaid erDiagram 합성 (Crow's foot + label).
6. Markdown 합성 (Mermaid + ToC + entity 별 표 + relationship anchor).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.erd import (
    MERMAID_SYMBOL_BY_TYPE,
    EntitySpec,
    GenerationMetadata,
    LLMErdEnhancement,
    SpecErdRequest,
    SpecErdResponse,
    parse_backend_entities,
)

logger = logging.getLogger(__name__)

_MAX_DESCRIPTION_LEN = 30  # relationship description (Mermaid label 안전선)
_MAX_ENTITY_DESC_LEN = 80


# ===== Backend =====


async def _call_backend_entities(source: str) -> list[EntitySpec]:
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s,
    ) as client:
        resp = await client.post("/api/analyze/entities", json={"source": source})
        resp.raise_for_status()
        raw = resp.json()
    return parse_backend_entities(raw)


# ===== Bidirectional dedup =====


def _dedup_bidirectional(entities: list[EntitySpec]) -> list[EntitySpec]:
    """mappedBy 있는 inverse side 의 relationship 제거. owning side 만 ERD 에 살아남음.

    JPA 표준: bidirectional 관계는 한 쪽이 owning(@JoinColumn / FK 보유), 다른 쪽이 inverse
    (mappedBy 지정). inverse 쪽 표시하면 ERD 가 중복으로 그려짐.
    """
    deduped: list[EntitySpec] = []
    for e in entities:
        kept = [r for r in e.relationships if r.mapped_by is None]
        if len(kept) != len(e.relationships):
            logger.debug(
                "erd: dedup %d inverse relationships for %s",
                len(e.relationships) - len(kept),
                e.typeFqn,
            )
        deduped.append(e.model_copy(update={"relationships": kept}))
    return deduped


# ===== LLM 보강 =====


def _build_llm_prompt(entity: EntitySpec) -> str:
    rel_lines = [
        f"  - source_field={r.source_field}, target={r.target_entity}, "
        f"type={r.relationship_type.value}"
        for r in entity.relationships
    ]
    rels_block = "\n".join(rel_lines) if rel_lines else "  (관계 없음)"
    cols_block = ", ".join(c.fieldName for c in entity.columns)
    short_name = entity.typeFqn.rsplit(".", 1)[-1]
    return (
        f"JPA Entity `{short_name}` (table={entity.tableName}) 정형 정보:\n"
        f"- columns: {cols_block}\n"
        f"- relationships:\n{rels_block}\n\n"
        "다음 두 항목만 한국어 명사구로 보강:\n"
        f"1. entity_description: 이 entity 의 도메인 역할 한 줄 (최대 {_MAX_ENTITY_DESC_LEN}자, "
        "명사구 — 예: '사용자 계정 정보').\n"
        f"2. relationship_descriptions[source_field]: 관계 한 줄 (최대 {_MAX_DESCRIPTION_LEN}자, "
        "명사구 — 예: '주문 소유', '결제 정보 참조').\n\n"
        "응답은 반드시 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "entity_description": "...",\n'
        '  "relationship_descriptions": {"<source_field>": "..."}\n'
        "}\n\n"
        "주의: 코드에 없는 정보(비즈니스 컨텍스트·사용 사례) 추측 X. 동사 X, 명사구만."
    )


def _validate_llm_output(output: LLMErdEnhancement, entity: EntitySpec) -> tuple[bool, str | None]:
    """LLM 출력 → 정형 일치 + 길이 가드."""
    if len(output.entity_description) > _MAX_ENTITY_DESC_LEN:
        return False, "description_too_long"
    valid_fields = {r.source_field for r in entity.relationships}
    for fld, desc in output.relationship_descriptions.items():
        if fld not in valid_fields:
            return False, f"unknown source_field: {fld}"
        if len(desc) > _MAX_DESCRIPTION_LEN:
            return False, "description_too_long"
    return True, None


async def _enhance_entity(entity: EntitySpec) -> tuple[EntitySpec, str | None]:
    client = get_client()
    prompt = _build_llm_prompt(entity)

    try:
        completion = await asyncio.wait_for(
            client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
                max_tokens=300,  # W17 D99
            ),
            timeout=settings.llm_timeout_s,
        )
    except TimeoutError:
        return entity, "timeout"
    except Exception as e:
        logger.exception("erd: LLM error for %s", entity.typeFqn)
        return entity, f"llm_error: {type(e).__name__}"

    content = completion.choices[0].message.content or "{}"
    try:
        parsed = LLMErdEnhancement.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("erd: JSON parse fail for %s: %s", entity.typeFqn, e)
        return entity, "json_parse_error"

    ok, reason = _validate_llm_output(parsed, entity)
    if not ok:
        logger.warning("erd: LLM output invalid for %s — %s", entity.typeFqn, reason)
        return entity, reason or "inconsistent_with_struct"

    enhanced_rels = [
        r.model_copy(
            update={"description": parsed.relationship_descriptions.get(r.source_field, "")}
        )
        for r in entity.relationships
    ]
    return (
        entity.model_copy(
            update={
                "description": parsed.entity_description,
                "relationships": enhanced_rels,
            }
        ),
        None,
    )


# ===== Mermaid 합성 =====


def _mermaid_entity_name(type_fqn: str) -> str:
    """Mermaid erDiagram 의 entity 이름 — 대문자 simple name (Mermaid 관행)."""
    return type_fqn.rsplit(".", 1)[-1].upper()


def _render_mermaid(entities: list[EntitySpec]) -> str:
    """erDiagram 본문 — Crow's foot + label.

    자기참조 self-loop 도 동일 syntax 로 처리됨.
    """
    lines = ["erDiagram"]
    for e in entities:
        src = _mermaid_entity_name(e.typeFqn)
        for rel in e.relationships:
            tgt_short = rel.target_entity.upper()
            symbol = MERMAID_SYMBOL_BY_TYPE[rel.relationship_type]
            # Mermaid label — quote 안 escape 어려운 한국어 그대로 OK.
            label_parts = [rel.relationship_type.value]
            if rel.description:
                label_parts.append(rel.description)
            label = ": ".join(label_parts)
            lines.append(f'    {src} {symbol} {tgt_short} : "{label}"')
    # 관계 없으면 erDiagram 만 있는 빈 다이어그램이라도 Mermaid 가 받아들임 — entity 만 표시.
    if len(lines) == 1:
        for e in entities:
            lines.append(f"    {_mermaid_entity_name(e.typeFqn)}")
    return "\n".join(lines)


# ===== Markdown 합성 =====


_ANCHOR_PATTERN = re.compile(r"[^\w\s-]")


def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = _ANCHOR_PATTERN.sub("", s)
    s = re.sub(r"\s+", "-", s)
    return s


def _render_markdown(entities: list[EntitySpec], mermaid: str) -> str:
    lines: list[str] = ["# ERD", ""]
    lines.append("## 전체 다이어그램")
    lines.append("")
    lines.append("```mermaid")
    lines.append(mermaid)
    lines.append("```")
    lines.append("")

    # ToC
    lines.append("## Table of Contents")
    lines.append("")
    for e in entities:
        name = e.typeFqn.rsplit(".", 1)[-1]
        lines.append(f"- [{name}](#{_slugify(name)})")
    lines.append("")

    # Entity 별 섹션
    for e in entities:
        name = e.typeFqn.rsplit(".", 1)[-1]
        lines.append(f"## {name}")
        lines.append("")
        if e.description:
            lines.append(f"*{e.description}*")
            lines.append("")
        lines.append(f"**Table**: `{e.tableName}`  |  **FQN**: `{e.typeFqn}`")
        lines.append("")

        # Fields 표
        if e.columns:
            lines.append("| Field | Column | Type | Constraint |")
            lines.append("|---|---|---|---|")
            for c in e.columns:
                constraints: list[str] = []
                if c.primaryKey:
                    constraints.append("PK")
                if c.generated:
                    constraints.append("auto")
                if c.nullable is False:
                    constraints.append("NOT NULL")
                if c.length is not None:
                    constraints.append(f"len {c.length}")
                cons = ", ".join(constraints) if constraints else "-"
                lines.append(f"| `{c.fieldName}` | `{c.columnName}` | `{c.type}` | {cons} |")
            lines.append("")

        # Relationships
        if e.relationships:
            lines.append("**Relationships:**")
            lines.append("")
            for rel in e.relationships:
                tgt_anchor = _slugify(rel.target_entity)
                self_mark = " (self-reference)" if rel.is_self_reference else ""
                desc = f": {rel.description}" if rel.description else ""
                lines.append(
                    f"- [{rel.target_entity}](#{tgt_anchor}) "
                    f"({rel.relationship_type.value}, {rel.cardinality}){self_mark}{desc}"
                )
            lines.append("")

    return "\n".join(lines)


# ===== Entry =====


async def generate_erd(req: SpecErdRequest) -> SpecErdResponse:
    """W9 entry — backend 정형 추출 + dedup + LLM 보강 + Mermaid + Markdown 합성."""
    # 1) backend 호출 — java_source 별 1회.
    all_entities: list[EntitySpec] = []
    for src in req.java_sources:
        try:
            entities = await _call_backend_entities(src)
        except httpx.HTTPError as e:
            raise ValueError(f"backend call failed: {e}") from e
        all_entities.extend(entities)

    # 2) bidirectional dedup — owning side 만 살아남음.
    deduped = _dedup_bidirectional(all_entities)

    # 3) entity 별 LLM 보강 — 동시 호출.
    enhancement_tasks = [_enhance_entity(e) for e in deduped]
    results = await asyncio.gather(*enhancement_tasks)
    enhanced: list[EntitySpec] = []
    fallback_map: dict[str, str] = {}
    for entity, reason in results:
        enhanced.append(entity)
        if reason is not None:
            fallback_map[entity.typeFqn] = reason

    # 4) Mermaid + Markdown 합성.
    mermaid = _render_mermaid(enhanced)
    markdown = _render_markdown(enhanced, mermaid)

    # 5) 메타.
    metadata = GenerationMetadata(
        backend_calls=len(req.java_sources),
        llm_calls=len(deduped),
        llm_fallback_used=bool(fallback_map),
        per_entity_fallback=fallback_map,
    )
    if fallback_map:
        logger.info(
            "erd: completed with fallbacks — %d/%d entities",
            len(fallback_map),
            len(deduped),
        )

    return SpecErdResponse(
        markdown=markdown,
        mermaid=mermaid,
        entities=enhanced,
        generation_metadata=metadata,
    )
