"""W7 Agent endpoint 스키마.

설계 (docs/eval/W7_agent_design.md §3, memory D15/D16/D18/D21):
- AgentResponse 는 AskResponse(D9) 의 6개 메타 + 3개 신규(tool_calls / iterations /
  stopped_reason). 모두 항상 존재(Optional 회피).
- AgentStoppedReason enum 6개 (D16) — 운영 디버깅·평가 분포 측정.
- ToolCallTrace 의 result_summary 만 응답에 박음 (result_full 은 별도 로그) — 응답 size 폭발 방지.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from ai_helper_ai.schemas.ask import Citation
from ai_helper_ai.schemas.search import FilterCondition


class AgentStoppedReason(StrEnum):
    """Agent loop 종료 이유 (D16) — 운영 평가의 분포 측정 키."""

    completed = "completed"  # 정상 — LLM 이 tool 호출 없이 최종 답변
    max_iterations = "max_iterations"  # D18 가드 발동 — description 부족 또는 default 작음 신호
    tool_error = "tool_error"  # tool 내부 실패 (Qdrant/backend) — D20 (b), no retry
    token_budget = "token_budget"  # 누적 컨텍스트 한계 — D19 (b)
    invalid_tool_call = "invalid_tool_call"  # LLM 잘못된 tool/arg — D20 (a), retry 1회 후 실패
    llm_error = "llm_error"  # LLM 호출 자체 실패 (upstream)


class AgentRequest(BaseModel):
    collection: str = Field(min_length=1)
    query: str = Field(min_length=1)
    max_iterations: int = Field(
        default=5,
        ge=1,
        le=15,
        description=(
            "Agent loop 최대 iteration 수 (D18). default 5 — 'createUser 영향 분석' 시나리오 "
            "(search 1~2 + call_chain 2~3 + 답변 1) 커버. 상한 15 는 운영 비용 폭발 가드 "
            "(W6-2 MAX_RERANK_CANDIDATES 패턴 일관)."
        ),
    )
    include_reasoning: bool = Field(
        default=False,
        description=(
            "True 시 ToolCallTrace 에 gemma4 reasoning 첫 200자 박음 (D21). "
            "default OFF — 운영 응답 size 보호. 풀 reasoning 은 별도 로그(debug)."
        ),
    )
    filter: list[FilterCondition] = Field(default_factory=list)


class ToolCallTrace(BaseModel):
    """tool 호출 1회의 추적 정보 — 응답에 박는 요약 버전 (D16).

    result_full / reasoning_full 은 별도 로그 (logger.debug). 응답 size 폭발 방지.
    """

    iteration: int  # 몇 번째 iteration 에서 호출 (1-based)
    tool_name: str
    arguments: dict[str, Any]  # LLM 이 만든 입력 — 디버깅
    result_summary: str  # tool 결과 본문 (이미 1500 토큰 안)
    result_size: int  # hit 수 / edge 수
    duration_ms: int  # tool 호출 소요 시간
    error: str | None = None  # 실패 시 메시지 (None = 성공)
    reasoning_summary: str | None = None  # D21 옵션 시 첫 200자


class AgentResponse(BaseModel):
    """D9 AskResponse 의 6개 메타 + 3개 신규 (D16). 모두 항상 존재 (Optional 회피)."""

    # D9 일관 ↓
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    chunks_in_context: list[str] = Field(default_factory=list)
    context_token_count: int = 0
    truncated: bool = False
    hallucinated_citations: list[int] = Field(default_factory=list)
    # W7 신규 ↓
    tool_calls: list[ToolCallTrace] = Field(default_factory=list)
    iterations: int = 0
    stopped_reason: AgentStoppedReason = AgentStoppedReason.completed
