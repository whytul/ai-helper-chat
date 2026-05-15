"""W10 테이블 정의서 스키마.

설계 (docs/eval/W10_table_spec_design.md):
- W9 EntitySpec 의 view 확장 성격 — column 단위 description LLM 보강 + Markdown 표 only.
- 입력은 W10 내부에서 W9 service chaining (D36 c) — backend 호출 한 번(`/api/analyze/entities`).
- 응답 필드 모두 항상 존재 (W7/W8/W9 일관 — Optional 회피).
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from ai_helper_ai.schemas.erd import FieldSpec, RelationshipSpec

# ===== Request =====


class SpecTableRequest(BaseModel):
    java_sources: list[str] = Field(min_length=1)


# ===== TableSpec — W9 EntitySpec view + table_description =====


class TableSpec(BaseModel):
    """W9 EntitySpec 의 view 확장. tableName 중심, column 의 description 채움.

    relationships 는 W9 결과 그대로 — 인용용(Markdown 의 관계 요약).
    """

    typeFqn: str  # noqa: N815 — backend 일관
    tableName: str  # noqa: N815
    description: str = Field(default="", max_length=80)  # 테이블 한 줄 요약 (LLM 보강)
    columns: list[FieldSpec] = Field(default_factory=list)
    relationships: list[RelationshipSpec] = Field(default_factory=list)


# ===== Generation Metadata (W8/W9 일관) =====


class GenerationMetadata(BaseModel):
    backend_calls: int = 0
    llm_calls: int = 0
    llm_fallback_used: bool = False
    per_table_fallback: dict[str, str] = Field(default_factory=dict)
    # reason: "timeout" / "json_parse_error" / "inconsistent_with_struct" /
    #         "description_too_long" / "llm_error".


class SpecTableResponse(BaseModel):
    markdown: str
    tables: list[TableSpec] = Field(default_factory=list)
    generation_metadata: GenerationMetadata = Field(default_factory=GenerationMetadata)


# ===== LLM 보강 입출력 =====


class LLMTableEnhancement(BaseModel):
    """LLM 이 table 별로 만들 출력 — 한 번 호출에 table_description + 모든 column_descriptions."""

    table_description: str = Field(default="", max_length=80)
    # columnName → description (max 50 chars, 명사구).
    column_descriptions: dict[str, str] = Field(default_factory=dict)
