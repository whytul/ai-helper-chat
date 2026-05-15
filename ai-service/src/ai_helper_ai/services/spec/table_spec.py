"""W10 테이블 정의서 — W9 service chaining + column description LLM 보강 + Markdown.

flow (docs/eval/W10_table_spec_design.md):
1. W9 의 `_call_backend_entities` + `_dedup_bidirectional` 재사용 — EntitySpec list.
2. table 별 LLM 호출 1회 — table_description + 모든 column_descriptions.
3. validate (column name 매칭, 길이 가드) → 모순 시 fallback.
4. EntitySpec → TableSpec 변환 (정형 그대로 + description 채움).
5. Markdown 합성 (ToC + 테이블 별 column 표 + relationships 요약).
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.erd import EntitySpec, FieldSpec
from ai_helper_ai.schemas.table import (
    GenerationMetadata,
    LLMTableEnhancement,
    SpecTableRequest,
    SpecTableResponse,
    TableSpec,
)

# 모듈 속성 접근으로 사용 — `erd_spec._call_backend_entities` patch 가 자동 반영되게.
# (import alias 로 받으면 patch 시 두 모듈 다 patch 해야 함 — 회피.)
from ai_helper_ai.services.spec import erd_spec

logger = logging.getLogger(__name__)

_MAX_COLUMN_DESC_LEN = 50
_MAX_TABLE_DESC_LEN = 80


# ===== LLM 보강 =====


def _build_llm_prompt(entity: EntitySpec) -> str:
    cols_block = "\n".join(
        f"  - {c.columnName} ({c.type}"
        f"{f', length={c.length}' if c.length else ''}"
        f"{', PK' if c.primaryKey else ''})"
        for c in entity.columns
    )
    short_name = entity.typeFqn.rsplit(".", 1)[-1]
    return (
        f"DB 테이블 `{entity.tableName}` (JPA Entity `{short_name}`) 컬럼 정보:\n"
        f"{cols_block}\n\n"
        "다음 항목을 한국어 명사구로 보강:\n"
        f"1. table_description: 테이블 한 줄 요약 (최대 {_MAX_TABLE_DESC_LEN}자, "
        "명사구 — 예: '사용자 계정 정보').\n"
        f"2. column_descriptions[columnName]: 각 컬럼 의미 한 줄 (최대 {_MAX_COLUMN_DESC_LEN}자, "
        "명사구 — 예: '로그인 이메일', '주문 총액').\n\n"
        "응답은 반드시 JSON 형식 (다른 텍스트 X):\n"
        "{\n"
        '  "table_description": "...",\n'
        '  "column_descriptions": {"<columnName>": "..."}\n'
        "}\n\n"
        "주의: 코드/스키마에 없는 정보(use case·비즈니스 룰·인덱스 의도) 추측 X. 동사 X, 명사구만."
    )


def _validate_llm_output(
    output: LLMTableEnhancement, entity: EntitySpec
) -> tuple[bool, str | None]:
    """LLM 출력 → column name 매칭 + 길이 가드."""
    if len(output.table_description) > _MAX_TABLE_DESC_LEN:
        return False, "description_too_long"
    valid_columns = {c.columnName for c in entity.columns}
    for col, desc in output.column_descriptions.items():
        if col not in valid_columns:
            return False, f"unknown column: {col}"
        if len(desc) > _MAX_COLUMN_DESC_LEN:
            return False, "description_too_long"
    return True, None


async def _enhance_table(entity: EntitySpec) -> tuple[TableSpec, str | None]:
    """LLM 보강 — fallback 시 description 빈 문자열로 정형만 반환."""
    client = get_client()
    prompt = _build_llm_prompt(entity)

    try:
        completion = await asyncio.wait_for(
            client.chat.completions.create(
                model=settings.llm_model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
                max_tokens=500,  # W17 D99
            ),
            timeout=settings.llm_timeout_s,
        )
    except TimeoutError:
        return _to_table_spec(entity, ""), "timeout"
    except Exception as e:
        logger.exception("table_spec: LLM error for %s", entity.tableName)
        return _to_table_spec(entity, ""), f"llm_error: {type(e).__name__}"

    content = completion.choices[0].message.content or "{}"
    try:
        parsed = LLMTableEnhancement.model_validate(json.loads(content))
    except (json.JSONDecodeError, ValueError) as e:
        logger.warning("table_spec: JSON parse fail for %s: %s", entity.tableName, e)
        return _to_table_spec(entity, ""), "json_parse_error"

    ok, reason = _validate_llm_output(parsed, entity)
    if not ok:
        logger.warning("table_spec: LLM output invalid for %s — %s", entity.tableName, reason)
        return _to_table_spec(entity, ""), reason or "inconsistent_with_struct"

    # 보강 적용 — columns 의 description 만 채움.
    enhanced_columns = [
        c.model_copy(update={"description": parsed.column_descriptions.get(c.columnName, "")})
        for c in entity.columns
    ]
    return (
        _to_table_spec(entity, parsed.table_description, columns=enhanced_columns),
        None,
    )


def _to_table_spec(
    entity: EntitySpec,
    description: str,
    columns: list[FieldSpec] | None = None,
) -> TableSpec:
    """EntitySpec → TableSpec 변환. relationships 는 W9 결과 그대로 인용."""
    return TableSpec(
        typeFqn=entity.typeFqn,
        tableName=entity.tableName,
        description=description,
        columns=columns if columns is not None else entity.columns,
        relationships=entity.relationships,
    )


# ===== Markdown 합성 =====


_ANCHOR_PATTERN = re.compile(r"[^\w\s-]")


def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = _ANCHOR_PATTERN.sub("", s)
    s = re.sub(r"\s+", "-", s)
    return s


def _column_type_display(c: FieldSpec) -> str:
    if c.length is not None:
        return f"{c.type}({c.length})"
    return c.type


def _column_constraints(c: FieldSpec) -> str:
    parts: list[str] = []
    if c.primaryKey:
        parts.append("PK")
    if c.generated:
        parts.append("auto")
    if c.nullable is False:
        parts.append("NOT NULL")
    return ", ".join(parts) if parts else "-"


def _render_markdown(tables: list[TableSpec]) -> str:
    lines: list[str] = ["# Table Definitions", ""]

    # ToC
    lines.append("## Table of Contents")
    lines.append("")
    for t in tables:
        lines.append(f"- [{t.tableName}](#{_slugify(t.tableName)})")
    lines.append("")

    # 테이블별 섹션
    for t in tables:
        lines.append(f"## {t.tableName}")
        lines.append("")
        if t.description:
            lines.append(f"*{t.description}*")
            lines.append("")
        lines.append(f"**Entity FQN**: `{t.typeFqn}`")
        lines.append("")

        # Columns 표
        if t.columns:
            lines.append("| Column | Field | Type | Constraint | Description |")
            lines.append("|---|---|---|---|---|")
            for c in t.columns:
                desc = c.description if c.description else "-"
                lines.append(
                    f"| `{c.columnName}` | `{c.fieldName}` | `{_column_type_display(c)}` "
                    f"| {_column_constraints(c)} | {desc} |"
                )
            lines.append("")

        # Relationships (W9 인용)
        if t.relationships:
            lines.append("**Relationships** (from W9 ERD):")
            lines.append("")
            for rel in t.relationships:
                tgt_anchor = _slugify(rel.target_entity.lower() + "s")  # tableName 추정
                self_mark = " (self-reference)" if rel.is_self_reference else ""
                desc = f": {rel.description}" if rel.description else ""
                lines.append(
                    f"- → [{rel.target_entity}](#{tgt_anchor}) "
                    f"({rel.relationship_type.value}, {rel.cardinality}){self_mark}{desc}"
                )
            lines.append("")

    return "\n".join(lines)


# ===== Entry =====


async def generate_table_spec(req: SpecTableRequest) -> SpecTableResponse:
    """W10 entry — W9 chaining + LLM 보강 + Markdown 합성."""
    # 1) W9 service chaining — backend 호출 + bidirectional dedup.
    all_entities: list[EntitySpec] = []
    for src in req.java_sources:
        try:
            entities = await erd_spec._call_backend_entities(src)
        except httpx.HTTPError as e:
            raise ValueError(f"backend call failed: {e}") from e
        all_entities.extend(entities)
    deduped = erd_spec._dedup_bidirectional(all_entities)

    # 2) table 별 LLM 보강 — 동시 호출.
    tasks = [_enhance_table(e) for e in deduped]
    results = await asyncio.gather(*tasks)
    tables: list[TableSpec] = []
    fallback_map: dict[str, str] = {}
    for table, reason in results:
        tables.append(table)
        if reason is not None:
            fallback_map[table.tableName] = reason

    # 3) Markdown 합성.
    markdown = _render_markdown(tables)

    # 4) 메타.
    metadata = GenerationMetadata(
        backend_calls=len(req.java_sources),
        llm_calls=len(deduped),
        llm_fallback_used=bool(fallback_map),
        per_table_fallback=fallback_map,
    )
    if fallback_map:
        logger.info(
            "table_spec: completed with fallbacks — %d/%d tables",
            len(fallback_map),
            len(deduped),
        )

    return SpecTableResponse(markdown=markdown, tables=tables, generation_metadata=metadata)
