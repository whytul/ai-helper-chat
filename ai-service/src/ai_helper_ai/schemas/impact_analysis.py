"""W15 변경 영향 분석 schema (docs/eval/W15_impact_analysis_design.md).

D76 정형 + Agentic 하이브리드:
- 정형 truth (W4 callers + W5 annotation) → AffectedCaller (depth/edge_count)
- LLM (환각 통제) → ImpactRiskAssessment (risk_level enum + rationale)
- 휴리스틱 (W11 D45 패턴 재사용) → confidence

D77 (a) 리포트만 — 자동 patch 미커버 (D75 c 자율 리팩토링과 본질 같음, Phase 2 부채).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RiskLevel = Literal["high", "medium", "low"]
DiscoveredVia = Literal["w4_callers", "search_code"]


class ImpactRiskAssessment(BaseModel):
    """LLM 위험도 평가 + 휴리스틱 confidence (W11 D45 패턴).

    risk_level / rationale 는 LLM 출력 (validate_llm_output 통과 후 박힘).
    confidence 는 별 path — calibration 분석용 메타, accuracy 영향 X.
    """

    risk_level: RiskLevel
    rationale: str = Field(default="", max_length=80)
    confidence: float = Field(ge=0.0, le=1.0)


class AffectedCaller(BaseModel):
    """변경 영향 받는 caller — W4 callers BFS 또는 search_code 발견."""

    caller_fq_id: str
    caller_short: str  # display name (last segment of type)
    depth: int = Field(ge=0)  # BFS depth from target (0=search_code 발견, 1=직접 caller)
    edge_count: int = Field(ge=0)  # 호출 횟수 (정형 truth)
    discovered_via: DiscoveredVia
    impact: ImpactRiskAssessment


class ImpactAnalysisRequest(BaseModel):
    """W15 입력 — target method fqId + 분석 컨텍스트.

    max_depth = caller BFS 깊이 한도 (W12 max_depth 와 같은 패턴).
    """

    target_method_fq_id: str
    java_sources: list[str] = Field(min_length=1)
    max_depth: int = Field(default=3, ge=1, le=10)


class GenerationMetadata(BaseModel):
    llm_calls: int = 0
    backend_calls: int = 0
    search_calls: int = 0
    callers_found_w4: int = 0
    callers_found_search: int = 0
    risk_fallback_count: int = 0
    risk_total_count: int = 0
    risk_fallback_rate: float = 0.0
    llm_fallback_used: bool = False


class ImpactAnalysisResponse(BaseModel):
    target_method_fq_id: str
    affected_callers: list[AffectedCaller]
    markdown: str
    generation_metadata: GenerationMetadata
