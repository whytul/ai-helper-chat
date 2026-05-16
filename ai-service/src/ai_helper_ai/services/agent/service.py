"""W7 Agent — entrypoint. AgentRequest → tools 구성 + loop 실행 → AgentResponse 변환.

설계 (docs/eval/W7_agent_design.md):
- search_code + get_call_chain 두 tool 구성. collection/filter 는 search_code 에 주입.
- loop 결과의 traces 와 search_code 결과로부터 citations 재구성 (D9 패턴).
- 환각 검증 — 답변의 [N] 인용이 chunks_in_context 범위 안인지 (D9 일관).
- system 프롬프트: tool 사용 지시 + footnote 인용 + "근거 없으면 모른다".
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections.abc import AsyncIterator

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.agent import (
    AgentRequest,
    AgentResponse,
    AgentStoppedReason,
    ToolCallTrace,
)
from ai_helper_ai.schemas.ask import Citation
from ai_helper_ai.services.agent.loop import (
    AGENT_CONTEXT_TOKEN_BUDGET,
    _messages_token_count,
    run_agent_loop,
)
from ai_helper_ai.services.agent.tools import (
    GetCallChainTool,
    SearchCodeTool,
    Tool,
    ToolResult,
    to_openai_spec,
)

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


# ===== D11 2차 SSE streaming variant (D110~D113) =====

_INVALID_TOOL_RETRY = 1  # loop.py 와 일관
_REASONING_SUMMARY_CHARS = 200


def _now_ms() -> int:
    return int(time.perf_counter() * 1000)


def _event(name: str, data: dict) -> dict:
    """sse-starlette 의 dict 형식."""
    return {"event": name, "data": json.dumps(data, ensure_ascii=False)}


async def stream_agent(req: AgentRequest) -> AsyncIterator[dict]:
    """D11 2차 SSE generator — agent loop 의 각 iteration/tool event yield.

    D110 (B) — loop.py 변경 X. 직접 loop 구현 + event yield (non-stream LLM).
    D112 1차 — 모든 LLM call non-stream. 마지막 iteration 의 자연어 답변을 1 token event
    로 한꺼번에 yield. token streaming 정밀화는 Phase 2 부채 (tool_calls partial 누적
    처리 복잡).

    Event 흐름 (D111):
      metadata → (iteration_change → tool_call → tool_result)×N → citations → token → done
      실패 시 error event + 부분 traces 동반.
    """
    yield _event(
        "metadata",
        {
            "endpoint": "agent",
            "model": settings.llm_model,
            "max_iterations": req.max_iterations,
            "collection": req.collection,
        },
    )

    search_tool = SearchCodeTool(collection=req.collection, filter=req.filter)
    chain_tool = GetCallChainTool()
    tools: list[Tool] = [search_tool, chain_tool]
    tools_spec = [to_openai_spec(t) for t in tools]
    tools_by_name = {t.name: t for t in tools}

    client = get_client()
    model_id = settings.llm_model
    messages: list[dict] = [
        {"role": "system", "content": get_system_prompt()},
        {"role": "user", "content": req.query},
    ]
    traces: list[ToolCallTrace] = []
    invalid_call_attempts = 0
    stopped_reason: AgentStoppedReason | None = None
    final_answer = ""

    for iteration in range(1, req.max_iterations + 1):
        yield _event("iteration_change", {"iteration": iteration})

        token_count = _messages_token_count(messages)
        if token_count > AGENT_CONTEXT_TOKEN_BUDGET:
            stopped_reason = AgentStoppedReason.token_budget
            final_answer = "(컨텍스트 한계 도달 — 부분 결과로 답변 불가)"
            break

        try:
            completion = await client.chat.completions.create(
                model=model_id,
                messages=messages,
                tools=tools_spec,
                tool_choice="auto",
                temperature=0.2,
                timeout=settings.llm_timeout_s,
            )
        except Exception as exc:
            yield _event(
                "error",
                {
                    "code": type(exc).__name__,
                    "message": str(exc)[:200],
                    "partial_traces": len(traces),
                },
            )
            return

        choice = completion.choices[0]
        msg = choice.message
        reasoning_full = getattr(msg, "reasoning", None) or ""
        tool_calls = msg.tool_calls or []

        # 자연어 답변 (tool_calls 없음) — completed
        if not tool_calls:
            final_answer = msg.content or ""
            stopped_reason = AgentStoppedReason.completed
            break

        # assistant 의 tool_calls 메시지 박음
        messages.append(
            {
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in tool_calls
                ],
            }
        )

        # 각 tool_call 처리 + event yield
        for tc in tool_calls:
            tool_name = tc.function.name
            raw_args = tc.function.arguments or "{}"
            t0 = _now_ms()
            reasoning_summary = (
                reasoning_full[:_REASONING_SUMMARY_CHARS] if req.include_reasoning else None
            )

            # argument JSON parse
            try:
                arguments = json.loads(raw_args)
            except json.JSONDecodeError as exc:
                err = f"arguments JSON parse failed: {exc}"
                trace = ToolCallTrace(
                    iteration=iteration,
                    tool_name=tool_name,
                    arguments={"__raw": raw_args},
                    result_summary=f"ERROR: {err}",
                    result_size=0,
                    duration_ms=_now_ms() - t0,
                    error=err,
                    reasoning_summary=reasoning_summary,
                )
                traces.append(trace)
                yield _event(
                    "tool_result",
                    {
                        "iteration": iteration,
                        "tool": tool_name,
                        "error": err,
                        "duration_ms": trace.duration_ms,
                    },
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": f"ERROR: {err}. Please retry with valid JSON.",
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    stopped_reason = AgentStoppedReason.invalid_tool_call
                    final_answer = "(LLM 이 tool argument JSON 을 반복 깨짐)"
                    break
                continue

            # tool_call event yield (arguments resolved)
            yield _event(
                "tool_call",
                {
                    "iteration": iteration,
                    "tool": tool_name,
                    "arguments": arguments,
                    "reasoning_summary": reasoning_summary,
                },
            )

            tool = tools_by_name.get(tool_name)
            if tool is None:
                err = f"tool {tool_name!r} does not exist"
                trace = ToolCallTrace(
                    iteration=iteration,
                    tool_name=tool_name,
                    arguments=arguments,
                    result_summary=f"ERROR: {err}",
                    result_size=0,
                    duration_ms=_now_ms() - t0,
                    error=err,
                    reasoning_summary=reasoning_summary,
                )
                traces.append(trace)
                yield _event(
                    "tool_result",
                    {
                        "iteration": iteration,
                        "tool": tool_name,
                        "error": err,
                        "duration_ms": trace.duration_ms,
                    },
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": (
                            f"ERROR: {err}. Available tools: {', '.join(tools_by_name.keys())}."
                        ),
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    stopped_reason = AgentStoppedReason.invalid_tool_call
                    final_answer = "(LLM 이 존재하지 않는 tool 을 반복 호출)"
                    break
                continue

            # tool execute
            try:
                result: ToolResult = await tool.execute(arguments)
            except ValueError as ve:
                err = f"invalid arguments: {ve}"
                trace = ToolCallTrace(
                    iteration=iteration,
                    tool_name=tool_name,
                    arguments=arguments,
                    result_summary=f"ERROR: {err}",
                    result_size=0,
                    duration_ms=_now_ms() - t0,
                    error=err,
                    reasoning_summary=reasoning_summary,
                )
                traces.append(trace)
                yield _event(
                    "tool_result",
                    {
                        "iteration": iteration,
                        "tool": tool_name,
                        "error": err,
                        "duration_ms": trace.duration_ms,
                    },
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": f"ERROR: {err}. Please retry with correct arguments.",
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    stopped_reason = AgentStoppedReason.invalid_tool_call
                    final_answer = "(LLM tool argument 정정 실패)"
                    break
                continue
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
                trace = ToolCallTrace(
                    iteration=iteration,
                    tool_name=tool_name,
                    arguments=arguments,
                    result_summary=f"ERROR: {err}",
                    result_size=0,
                    duration_ms=_now_ms() - t0,
                    error=err,
                    reasoning_summary=reasoning_summary,
                )
                traces.append(trace)
                yield _event(
                    "tool_result",
                    {
                        "iteration": iteration,
                        "tool": tool_name,
                        "error": err,
                        "duration_ms": trace.duration_ms,
                    },
                )
                stopped_reason = AgentStoppedReason.tool_error
                final_answer = f"(도구 호출 실패: {tool_name} — {err})"
                break

            # 성공
            trace = ToolCallTrace(
                iteration=iteration,
                tool_name=tool_name,
                arguments=arguments,
                result_summary=result.summary,
                result_size=result.size,
                duration_ms=_now_ms() - t0,
                error=None,
                reasoning_summary=reasoning_summary,
            )
            traces.append(trace)
            yield _event(
                "tool_result",
                {
                    "iteration": iteration,
                    "tool": tool_name,
                    "result_size": result.size,
                    "result_summary": result.summary,
                    "duration_ms": trace.duration_ms,
                },
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result.summary,
                }
            )

        # tool 처리 중 break (invalid/tool_error) — 외부 for 도 break
        if stopped_reason is not None:
            break
    else:
        # for 정상 종료 (max_iterations 도달, break 없이)
        stopped_reason = AgentStoppedReason.max_iterations
        final_answer = "(최대 iteration 도달 — 최종 답변 없음)"

    # citations (W7 service.py 와 일관 — 빈 list, D113)
    citations = _extract_citations_from_traces(traces)
    chunks_in_context = [c.id for c in citations]
    hallucinated = _validate_citations(final_answer, len(chunks_in_context))

    yield _event(
        "citations",
        {
            "citations": [c.model_dump() for c in citations],
            "chunks_in_context": chunks_in_context,
        },
    )

    # final answer — 1 token event (D112 1차, Phase 2: token streaming 정밀화)
    if final_answer:
        yield _event("token", {"text": final_answer})

    yield _event(
        "done",
        {
            "generation_metadata": {
                "iterations": (
                    traces[-1].iteration
                    if traces
                    else (
                        req.max_iterations
                        if stopped_reason == AgentStoppedReason.max_iterations
                        else 1
                    )
                ),
                "stopped_reason": stopped_reason.value if stopped_reason else "unknown",
                "tool_call_count": len(traces),
                "hallucinated_citations": hallucinated,
            }
        },
    )
