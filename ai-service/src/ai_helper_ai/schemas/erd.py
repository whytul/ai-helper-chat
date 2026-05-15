"""W9 ERD 산출물 스키마.

설계 (docs/eval/W9_erd_design.md, memory D29~D35):
- 정형 + Markdown + Mermaid 셋 다 노출 — 사람용(markdown/mermaid) + 미래 자동 변환(entities 정형).
- relationship_type enum (has_many/belongs_to/has_one/shares)
  + 플래그(is_self_reference/is_embedded).
- description max_length=30 (Mermaid label 안전선 + 명사구 가드).
- GenerationMetadata W8 동일 구조.
- 응답 필드 모두 항상 존재 (Optional 회피).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

# ===== Request =====


class SpecErdRequest(BaseModel):
    # W8 D26 일관 — raw source. 운영 source 저장소는 W17.
    java_sources: list[str] = Field(min_length=1)


# ===== 정형 (backend 응답 + 우리 보강) =====


class FieldSpec(BaseModel):
    """backend EntityColumn 1:1 (정형 절대 truth) + W10 LLM 보강 description."""

    fieldName: str  # noqa: N815 — backend 필드명 유지
    columnName: str  # noqa: N815
    type: str
    primaryKey: bool  # noqa: N815
    generated: bool
    nullable: bool | None = None
    length: int | None = None
    # W10 신규 — 옵션 3 (FieldSpec 직접 확장). W9 가 채우지 않고 W10 만 채움.
    description: str = Field(default="", max_length=50)


class RelationshipType(StrEnum):
    """JPA 어노테이션 → 고정 verb. backend kind 값과 매핑."""

    has_many = "has_many"  # OneToMany
    belongs_to = "belongs_to"  # ManyToOne
    has_one = "has_one"  # OneToOne (owning)
    shares = "shares"  # ManyToMany


# backend EntityRelation.kind 값 → RelationshipType 매핑.
JPA_KIND_TO_TYPE = {
    "OneToMany": RelationshipType.has_many,
    "ManyToOne": RelationshipType.belongs_to,
    "OneToOne": RelationshipType.has_one,
    "ManyToMany": RelationshipType.shares,
}

# Cardinality 매핑 — Markdown 표용 자연어.
CARDINALITY_BY_TYPE = {
    RelationshipType.has_many: "1..*",
    RelationshipType.belongs_to: "*..1",
    RelationshipType.has_one: "1..1",
    RelationshipType.shares: "*..*",
}

# Mermaid Crow's foot 기호.
MERMAID_SYMBOL_BY_TYPE = {
    RelationshipType.has_many: "||--o{",
    RelationshipType.belongs_to: "}o--||",
    RelationshipType.has_one: "||--||",
    RelationshipType.shares: "}o--o{",
}


class RelationshipSpec(BaseModel):
    """JPA 관계 + LLM 보강. bidirectional dedup 후의 *owning side* 만 살아남음."""

    # 정형 (backend EntityRelation + RelationshipType 매핑)
    source_entity: str  # e.g. "User"
    target_entity: str  # e.g. "Order"
    relationship_type: RelationshipType
    source_field: str  # e.g. "orders"
    mapped_by: str | None = None  # bidirectional dedup 키 (inverse side 표식)
    join_column: str | None = None
    cardinality: str  # "1..*" 등
    is_self_reference: bool = False
    is_embedded: bool = False
    # LLM 보강 (스코프 제한 D34)
    description: str = Field(default="", max_length=30)


class EntitySpec(BaseModel):
    """backend EntityAnalysis + LLM 보강."""

    typeFqn: str  # noqa: N815 — backend 필드명 유지
    tableName: str  # noqa: N815
    columns: list[FieldSpec] = Field(default_factory=list)
    relationships: list[RelationshipSpec] = Field(default_factory=list)
    description: str = Field(default="", max_length=80)  # entity 한 줄 요약 (LLM 보강)


# ===== Generation Metadata (W8 일관) =====


class GenerationMetadata(BaseModel):
    """W7/W8 stopped_reason 패턴 일관."""

    backend_calls: int = 0
    llm_calls: int = 0
    llm_fallback_used: bool = False
    per_entity_fallback: dict[str, str] = Field(default_factory=dict)
    # reason: "timeout" / "json_parse_error" / "inconsistent_with_struct" /
    #         "description_too_long" / "llm_error".


class SpecErdResponse(BaseModel):
    markdown: str  # Mermaid + ToC + entity 표
    mermaid: str  # erDiagram 본문만 (재사용 가능)
    entities: list[EntitySpec] = Field(default_factory=list)
    generation_metadata: GenerationMetadata = Field(default_factory=GenerationMetadata)


# ===== LLM 보강 입출력 =====


class LLMErdEnhancement(BaseModel):
    """LLM 이 entity 별로 만들 출력. JSON 강제."""

    entity_description: str = Field(default="", max_length=80)
    # relationship source_field → description (max 30 chars, 명사구).
    relationship_descriptions: dict[str, str] = Field(default_factory=dict)


# ===== Helper — backend 응답 parse =====


def parse_backend_entities(
    raw: list[dict[str, Any]],
) -> list[EntitySpec]:
    """backend `/api/analyze/entities` 응답 → EntitySpec list.

    relationships 는 bidirectional dedup 적용 *전*. dedup 은 erd_spec service 가 처리
    (typeFqn 매칭 필요해서 한 controller 안에서 처리 안 됨).
    """
    entities: list[EntitySpec] = []
    for e in raw:
        columns = [FieldSpec.model_validate(c) for c in e.get("columns", [])]
        relations_raw = e.get("relations", [])
        relationships: list[RelationshipSpec] = []
        for r in relations_raw:
            kind = r.get("kind", "")
            rel_type = JPA_KIND_TO_TYPE.get(kind)
            if rel_type is None:
                # Embedded / 알 수 없는 kind — Embedded 만 별도 처리(현 1차는 skip).
                continue
            source_entity = e["typeFqn"].rsplit(".", 1)[-1]
            target_entity = r["targetType"].rsplit(".", 1)[-1]
            relationships.append(
                RelationshipSpec(
                    source_entity=source_entity,
                    target_entity=target_entity,
                    relationship_type=rel_type,
                    source_field=r["fieldName"],
                    mapped_by=r.get("mappedBy") or None,
                    join_column=r.get("joinColumn") or None,
                    cardinality=CARDINALITY_BY_TYPE[rel_type],
                    is_self_reference=(source_entity == target_entity),
                )
            )
        entities.append(
            EntitySpec(
                typeFqn=e["typeFqn"],
                tableName=e.get("tableName", ""),
                columns=columns,
                relationships=relationships,
            )
        )
    return entities
