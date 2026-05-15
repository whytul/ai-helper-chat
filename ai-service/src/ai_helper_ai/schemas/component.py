"""W13 컴포넌트 설계서 schema (docs/eval/W13_component_design.md).

D60 (d) 하이브리드 — `{domain}.{layer}` 매트릭스. domain = package prefix 휴리스틱,
layer = annotation + 클래스명 suffix. D61 — call_edges aggregation (method-level →
component-level, self-edge 제외, unresolved 무시, cross_domain flag 자동).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Layer = Literal["Controller", "Service", "Repository", "Entity", "Other"]


class Component(BaseModel):
    """매트릭스의 한 cell — domain × layer 의 컴포넌트.

    id 는 `{domain}.{layer}` (예: "User.Controller"). classes 는 이 컴포넌트에 속한
    fqId list — 여러 클래스가 같은 (domain, layer) 일 수 있음 (예: User.Service 에
    UserService + UserAuthService).
    """

    id: str
    domain: str
    layer: Layer
    classes: list[str]  # fqId list
    description: str = Field(default="", max_length=50)  # LLM 보강 (D64 화이트리스트, 명사구)


class DependencyEdge(BaseModel):
    """컴포넌트 간 의존성 — call_edges aggregation 결과.

    cross_domain 은 from/to 의 domain 다를 때 True (Mermaid 점선 처리).
    edge_count 는 method-level edge 합산 — 디버깅·우선순위 메타.
    """

    from_component: str
    to_component: str
    cross_domain: bool
    edge_count: int = Field(ge=1)


class SpecComponentRequest(BaseModel):
    java_sources: list[str] = Field(min_length=1)


class GenerationMetadata(BaseModel):
    llm_calls: int = 0
    backend_calls: int = 0
    components_found: int = 0
    dependency_edges_found: int = 0
    cross_domain_edges: int = 0
    unresolved_edges_skipped: int = 0
    description_total_count: int = 0
    description_fallback_count: int = 0
    description_fallback_rate: float = 0.0
    llm_fallback_used: bool = False


class SpecComponentResponse(BaseModel):
    components: list[Component]
    dependencies: list[DependencyEdge]
    mermaid: str
    markdown: str
    generation_metadata: GenerationMetadata
