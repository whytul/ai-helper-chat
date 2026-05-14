"""W11 CRUD 매트릭스 스키마.

설계 (docs/eval/W11_crud_matrix_design.md, memory D43~D50):
- entity × CRUD 매트릭스 (D45). cell 에 ControllerMethodRef list + confidence(휴리스틱).
- confidence 는 평가 metric(accuracy) 영향 X — calibration·디버깅용. binary 매핑이 accuracy.
- 응답 필드 모두 항상 존재.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class CrudOperation(StrEnum):
    create = "create"
    read = "read"
    update = "update"
    delete = "delete"


# ===== Request =====


class SpecCrudMatrixRequest(BaseModel):
    """w7+w9 corpus 조합 입력. 단일 java_sources list — controller/entity 구분은 agent 가 처리."""

    java_sources: list[str] = Field(min_length=1)
    # 평가용 — entity 명시. None 이면 agent 가 자동 발견(entity .java 에서 추출).
    entities: list[str] | None = None


# ===== Cell / Matrix =====


class ControllerMethodRef(BaseModel):
    """매트릭스 cell 안의 매핑 — controller 의 한 method 가 한 entity 의 한 CRUD 처리."""

    controller_class: str  # "UserController"
    method_name: str  # "createUser"
    http_method: str  # "POST"
    path: str  # "/users"
    # 휴리스틱 계산 결과 (LLM self-rate X). 0~1. accuracy 계산엔 영향 X.
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class CrudMatrixCell(BaseModel):
    operation: CrudOperation
    controller_methods: list[ControllerMethodRef] = Field(default_factory=list)


# ===== Generation Metadata (W7/W8 일관 + W11 특유) =====


class GenerationMetadata(BaseModel):
    """W7/W8 stopped_reason 패턴 + W11 agent 측정."""

    agent_calls: int = 0  # entity 별 1회 가정
    avg_iterations: float = 0.0  # agent loop 평균
    stopped_reason_dist: dict[str, int] = Field(default_factory=dict)
    # token_budget 비율 ≥ 20% 시 num_ctx hotfix trigger (D48).


# ===== Response =====


class SpecCrudMatrixResponse(BaseModel):
    """matrix: entity → operation(str) → cell. dict[str, dict[str, CrudMatrixCell]] 단순화."""

    markdown: str
    # entity name → {"create": Cell, "read": Cell, "update": Cell, "delete": Cell}
    matrix: dict[str, dict[str, CrudMatrixCell]] = Field(default_factory=dict)
    generation_metadata: GenerationMetadata = Field(default_factory=GenerationMetadata)
