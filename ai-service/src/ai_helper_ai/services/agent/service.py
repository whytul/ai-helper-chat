"""W7 Agent — entrypoint. AgentRequest → tools 구성 + loop 실행 → AgentResponse 변환.

설계 (docs/eval/W7_agent_design.md):
- search_code + get_call_chain 두 tool 구성. collection/filter 는 search_code 에 주입.
- loop 결과의 traces 와 search_code 결과로부터 citations 재구성 (D9 패턴).
- 환각 검증 — 답변의 [N] 인용이 chunks_in_context 범위 안인지 (D9 일관).
- system 프롬프트: tool 사용 지시 + footnote 인용 + "근거 없으면 모른다".
"""

from __future__ import annotations

import logging
import os
import re

from ai_helper_ai.schemas.agent import AgentRequest, AgentResponse, ToolCallTrace
from ai_helper_ai.schemas.ask import Citation
from ai_helper_ai.services.agent.loop import run_agent_loop
from ai_helper_ai.services.agent.tools import GetCallChainTool, SearchCodeTool

logger = logging.getLogger(__name__)

# system 프롬프트 — tool 사용 + footnote 인용 + 근거 없으면 모른다.
# 운영 튜닝 위해 env override (D9 ASK_SYSTEM_PROMPT 패턴 일관).
_DEFAULT_SYSTEM_PROMPT = (
    "당신은 SI 코드베이스 분석 에이전트입니다. "
    "주어진 도구(search_code, get_call_chain)를 사용해 사용자 질문에 답하세요.\n\n"
    "지시사항:\n"
    "1. 코드를 찾을 때는 search_code 를 먼저 호출하세요. "
    "결과의 function_id 는 get_call_chain 의 입력으로 사용합니다.\n"
    "2. 함수의 호출 관계(누가 호출하나, 무엇을 호출하나)를 분석할 때는 "
    "search_code 결과의 function_id 를 get_call_chain 에 전달하세요.\n"
    "3. 답변은 한국어로 하세요. "
    "도구 결과의 청크를 인용할 때는 [1], [2] 형식으로 표기하세요 "
    "(각 search_code 결과의 [N] 인덱스).\n"
    "4. 도구 결과에 없는 정보는 추측하지 말고 "
    "'주어진 자료에서 확인할 수 없습니다' 라고 답하세요.\n"
)


def get_system_prompt() -> str:
    return os.getenv("AGENT_SYSTEM_PROMPT", _DEFAULT_SYSTEM_PROMPT)


# 답변의 [N] 인용 추출 — D9 ask_service 와 동일 패턴.
_CITATION_RE = re.compile(r"\[(\d+)\]")


def _validate_citations(answer: str, n_chunks: int) -> list[int]:
    indices = [int(m.group(1)) for m in _CITATION_RE.finditer(answer)]
    hallucinated = {i for i in indices if i < 1 or i > n_chunks}
    return sorted(hallucinated)


def _extract_citations_from_traces(traces: list[ToolCallTrace]) -> list[Citation]:
    """search_code trace 의 result_summary 만으론 Citation 풀세트 복원 불가.

    W7 prototype 에선 *search_code 호출 시점의 hit list* 를 별도로 보관해야 정확. 단순화 위해
    응답에선 빈 citations 로 두고, tool_calls.result_summary 에 hit 내용 그대로 박혀 있어
    클라가 거기서 직접 파싱 가능. 정밀화는 후속 (search_code tool 에 hits 캐싱).
    """
    # TODO(W7 v2): SearchCodeTool 이 마지막 SearchResult 를 보관 → 여기서 Citation 복원.
    return []


async def run(req: AgentRequest) -> AgentResponse:
    """AgentRequest → loop → AgentResponse."""
    # tools 구성 — collection/filter 는 search_code 에 주입.
    search_tool = SearchCodeTool(collection=req.collection, filter=req.filter)
    chain_tool = GetCallChainTool()
    tools = [search_tool, chain_tool]

    result = await run_agent_loop(
        system_prompt=get_system_prompt(),
        user_query=req.query,
        tools=tools,
        max_iterations=req.max_iterations,
        include_reasoning=req.include_reasoning,
    )

    citations = _extract_citations_from_traces(result.traces)
    # chunks_in_context — 현재는 비어 있음 (citations 복원 TODO 와 같이). D9 형식 일관성만 유지.
    chunks_in_context = [c.id for c in citations]
    hallucinated = _validate_citations(result.final_answer, len(chunks_in_context))

    if hallucinated:
        logger.warning(
            "agent: hallucinated citation indices %s (chunks_in_context=%d)",
            hallucinated,
            len(chunks_in_context),
        )

    # 운영 모니터링용 structured log — stopped_reason 분포·iterations·tool 호출 패턴 측정.
    # 운영 진입 시 OpenTelemetry 메트릭으로 전환(W17). 현재는 logger 키만 표준화 — 로그 수집기
    # (Grafana Loki/Elastic 등)에서 키 기반 집계 가능.
    tool_call_count = len(result.traces)
    tool_names = sorted({tc.tool_name for tc in result.traces})
    logger.info(
        "agent.completed",
        extra={
            "agent_stopped_reason": result.stopped_reason.value,
            "agent_iterations": result.iterations,
            "agent_tool_call_count": tool_call_count,
            "agent_tools_used": ",".join(tool_names),
            "agent_collection": req.collection,
            "agent_hallucinated_count": len(hallucinated),
        },
    )

    return AgentResponse(
        answer=result.final_answer,
        citations=citations,
        chunks_in_context=chunks_in_context,
        context_token_count=0,  # loop 가 자체 측정 — 응답엔 노출 안 함 (v2).
        truncated=False,  # token_budget stopped 면 stopped_reason 으로 노출.
        hallucinated_citations=hallucinated,
        tool_calls=result.traces,
        iterations=result.iterations,
        stopped_reason=result.stopped_reason,
    )
