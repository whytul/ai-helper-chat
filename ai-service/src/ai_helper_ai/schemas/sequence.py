"""W12 시퀀스 다이어그램 schema (docs/eval/W12_sequence_design.md).

D51 (c) 하이브리드 정신 — chain (정형 truth) vs label (LLM 보강) 분리. ChainEdge 는 W4
call_edges 에서 직접 추출하므로 envelope 의미 (참여자/메서드/resolved). MessageLabel 은
edge_index 만으로 chain 참조 — new participant 도입 자체 차단 (validate_llm_output).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChainEdge(BaseModel):
    """정형 truth — W4 call_edges 응답에서 직접 추출. LLM 손 안 댐."""

    from_fq_id: str  # 예: "com.example.user.UserController.createUser"
    to_fq_id: str
    from_participant: str  # display name, last segment of type fqId — "UserController"
    to_participant: str
    method_name: str  # callee 의 method name — Mermaid arrow label 의 base
    kind: Literal["method", "constructor"]
    resolved: bool  # false 면 외부 dependency unresolved (W4 hint), Mermaid 점선 처리


class MessageLabel(BaseModel):
    """LLM 보강 — D55 message label only. validate_llm_output 통과 후 박힘.

    edge_index 만으로 chain 참조 — new participant/method 도입 자체 차단 (D57).
    label 은 max 30자 명사구 (W8 description 화이트리스트 정신 일관).
    """

    edge_index: int = Field(ge=0)
    label: str = Field(default="", max_length=30)


class SingleDiagram(BaseModel):
    """Entry 1개 = 다이어그램 1개 (D54). markdown 은 _compose_markdown 이 N개 합성."""

    entry_point: str
    chain: list[ChainEdge]
    labels: list[MessageLabel]
    mermaid: str  # ```mermaid sequenceDiagram ... ``` 안의 본문 (코드 펜스 제외)
    actual_depth: int = Field(ge=0)
    truncated: bool


class GenerationMetadata(BaseModel):
    """W11 GenerationMetadata 패턴 + W12 고유 메타 (label_fallback_rate D59 trigger)."""

    llm_calls: int = 0
    backend_calls: int = 0
    label_total_count: int = 0
    label_fallback_count: int = 0
    label_fallback_rate: float = 0.0
    actual_max_depth: int = 0
    truncated_count: int = 0  # entry 중 max_depth 도달로 잘린 수
    llm_fallback_used: bool = False  # LLM 호출 자체 실패 (timeout/parse) 가 있었는지


class SpecSequenceRequest(BaseModel):
    """W12 1차 입력 — entry_points list (N=1 가능). java_sources 는 w7+w9 합쳐 넘기는 책임."""

    entry_points: list[str] = Field(min_length=1, max_length=20)
    max_depth: int = Field(default=5, ge=1, le=10)
    java_sources: list[str] = Field(min_length=1)


class SpecSequenceResponse(BaseModel):
    diagrams: list[SingleDiagram]
    markdown: str
    generation_metadata: GenerationMetadata
