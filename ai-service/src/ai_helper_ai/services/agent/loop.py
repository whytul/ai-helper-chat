"""W7 Agent — OpenAI-compatible tool calling protocol 을 직접 구현하는 loop.

openai 라이브러리 + Ollama gemma4:e4b 조합으로 작동하며, 같은 protocol 지원하는 다른
backend (OpenAI API, vLLM 등) 로도 그대로 동작.

설계 (docs/eval/W7_agent_design.md, memory D13~D21):
- LangGraph/Framework 미도입 — 단순 while loop. 로직 코드에 다 보임, 디버깅 친화.
- max_iterations 가드 (D18), token budget 가드 (D19 b), retry 정책 (D20).
- 6개 stopped_reason 분기 (D16).
- gemma4 reasoning 필드는 include_reasoning 옵션 시 ToolCallTrace 에 요약 박음 (D21).
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass

from ai_helper_ai.config import settings
from ai_helper_ai.embedding.bge_m3 import count_tokens_batch
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.agent import AgentStoppedReason, ToolCallTrace
from ai_helper_ai.services.agent.tools import Tool, ToolResult, to_openai_spec

logger = logging.getLogger(__name__)

# 누적 컨텍스트 한도 (D19 b). 모델 카드 컨텍스트(128K) 와 정합 ✅. 운영 Ollama num_ctx 가
# 더 작을 경우 W17 시점에 Modelfile/env 로 띄울 것 — 캐리오버 부채.
AGENT_CONTEXT_TOKEN_BUDGET = int(os.getenv("AGENT_CONTEXT_TOKEN_BUDGET", "16000"))

# Reasoning 요약 길이 (D21). 첫 N자만 응답 ToolCallTrace 에 박음.
_REASONING_SUMMARY_CHARS = 200

# Invalid tool call retry 1회 (D20 a). 그래도 실패면 invalid_tool_call stopped.
_INVALID_TOOL_RETRY = 1


@dataclass
class AgentLoopResult:
    """loop 종료 시점의 raw 상태 — agent_service 가 AgentResponse 로 변환."""

    final_answer: str
    iterations: int
    stopped_reason: AgentStoppedReason
    traces: list[ToolCallTrace]


def _now_ms() -> int:
    return int(time.perf_counter() * 1000)


def _estimate_tokens(text: str) -> int:
    """단일 텍스트 토큰 수 — bge-m3 tokenizer (LLM tokenizer 와 다르지만 근사선)."""
    if not text:
        return 0
    return count_tokens_batch([text])[0]


def _messages_token_count(messages: list[dict]) -> int:
    """전체 메시지 누적 토큰 — content 합산. tool_calls 의 arguments 도 포함."""
    total = 0
    for m in messages:
        content = m.get("content") or ""
        total += _estimate_tokens(content)
        # tool_calls 의 arguments 도 LLM 컨텍스트에 들어감.
        for tc in m.get("tool_calls", []) or []:
            args = tc.get("function", {}).get("arguments", "")
            total += _estimate_tokens(args)
    return total


async def run_agent_loop(
    *,
    system_prompt: str,
    user_query: str,
    tools: list[Tool],
    max_iterations: int,
    include_reasoning: bool,
    model: str | None = None,
) -> AgentLoopResult:
    """Multi-turn tool loop. 6개 stopped_reason 중 하나로 종료.

    Args:
        system_prompt: tool 사용 지시 + "근거 없으면 모른다" 등.
        user_query: 사용자 질의.
        tools: 사용 가능 도구 list (search_code, get_call_chain 등).
        max_iterations: D18.
        include_reasoning: D21 — True 시 reasoning 요약 ToolCallTrace 박음.
        model: LLM model id. None 이면 settings.llm_model.
    """
    client = get_client()
    model_id = model or settings.llm_model
    tools_spec = [to_openai_spec(t) for t in tools]
    tools_by_name = {t.name: t for t in tools}

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_query},
    ]
    traces: list[ToolCallTrace] = []
    invalid_call_attempts = 0  # D20 (a) — retry 1회 카운터.

    for iteration in range(1, max_iterations + 1):
        # 누적 컨텍스트 가드 (D19 b) — LLM 호출 *전*에 측정.
        token_count = _messages_token_count(messages)
        if token_count > AGENT_CONTEXT_TOKEN_BUDGET:
            logger.warning(
                "agent: context budget exceeded — %d > %d, iteration=%d",
                token_count,
                AGENT_CONTEXT_TOKEN_BUDGET,
                iteration,
            )
            return AgentLoopResult(
                final_answer="(컨텍스트 한계 도달 — 부분 결과로 답변 불가)",
                iterations=iteration - 1,
                stopped_reason=AgentStoppedReason.token_budget,
                traces=traces,
            )

        # LLM 호출 (D20 — llm_error 분기).
        try:
            completion = await client.chat.completions.create(
                model=model_id,
                messages=messages,
                tools=tools_spec,
                tool_choice="auto",
                temperature=0.2,  # 결정적 출력 선호 — D9 ask 와 일관.
            )
        except Exception as exc:
            logger.exception("agent: LLM call failed at iteration %d", iteration)
            return AgentLoopResult(
                final_answer=f"(LLM 호출 실패: {exc})",
                iterations=iteration - 1,
                stopped_reason=AgentStoppedReason.llm_error,
                traces=traces,
            )

        choice = completion.choices[0]
        msg = choice.message
        finish_reason = choice.finish_reason
        # gemma4 의 native reasoning 필드 — OpenAI client 가 dump_model 로 노출.
        reasoning_full = getattr(msg, "reasoning", None) or ""
        tool_calls = msg.tool_calls or []

        # 정상 종료 — LLM 이 tool 호출 안 하고 답변 (D16 completed).
        if not tool_calls:
            return AgentLoopResult(
                final_answer=msg.content or "",
                iterations=iteration,
                stopped_reason=AgentStoppedReason.completed,
                traces=traces,
            )

        # tool 호출 처리 — gemma4 는 보통 1개씩 호출하지만 OpenAI 스펙은 multi-tool_call 허용.
        # 메시지에 assistant 의 tool_calls 박음 (다음 turn 의 tool result 와 페어).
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

        for tc in tool_calls:
            tool_name = tc.function.name
            raw_args = tc.function.arguments or "{}"
            t0 = _now_ms()
            reasoning_summary = (
                reasoning_full[:_REASONING_SUMMARY_CHARS] if include_reasoning else None
            )

            # arguments JSON parse — 깨졌으면 LLM 잘못 (D20 a invalid).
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
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": f"ERROR: {err}. Please retry with valid JSON.",
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    return AgentLoopResult(
                        final_answer="(LLM 이 tool argument JSON 을 반복 깨짐)",
                        iterations=iteration,
                        stopped_reason=AgentStoppedReason.invalid_tool_call,
                        traces=traces,
                    )
                continue

            tool = tools_by_name.get(tool_name)
            if tool is None:
                # 존재하지 않는 tool — D20 (a) invalid retry.
                err = f"tool {tool_name!r} does not exist"
                available = ", ".join(tools_by_name.keys())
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
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": f"ERROR: {err}. Available tools: {available}.",
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    return AgentLoopResult(
                        final_answer="(LLM 이 존재하지 않는 tool 을 반복 호출)",
                        iterations=iteration,
                        stopped_reason=AgentStoppedReason.invalid_tool_call,
                        traces=traces,
                    )
                continue

            # tool execute — ValueError 는 LLM 의 invalid argument (D20 a),
            # 그 외 Exception 은 tool 내부/network fail (D20 b → tool_error).
            try:
                result: ToolResult = await tool.execute(arguments)
            except ValueError as ve:
                err = f"invalid arguments: {ve}"
                logger.warning("agent: tool %s invalid args: %s", tool_name, ve)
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
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": f"ERROR: {err}. Please retry with correct arguments.",
                    }
                )
                invalid_call_attempts += 1
                if invalid_call_attempts > _INVALID_TOOL_RETRY:
                    return AgentLoopResult(
                        final_answer="(LLM tool argument 정정 실패)",
                        iterations=iteration,
                        stopped_reason=AgentStoppedReason.invalid_tool_call,
                        traces=traces,
                    )
                continue
            except Exception as exc:
                # D20 (b) — tool 내부 fail, no retry.
                logger.exception("agent: tool %s internal error", tool_name)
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
                return AgentLoopResult(
                    final_answer=f"(도구 호출 실패: {tool_name} — {err})",
                    iterations=iteration,
                    stopped_reason=AgentStoppedReason.tool_error,
                    traces=traces,
                )

            # 성공.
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
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result.summary,
                }
            )

        # finish_reason 확인 — tool_calls 면 다음 iteration. stop/length 면 비정상이지만
        # 위 tool_calls 분기에서 처리됨. 안전선.
        if finish_reason not in {"tool_calls", "stop"}:
            logger.warning(
                "agent: unexpected finish_reason %s at iteration %d",
                finish_reason,
                iteration,
            )

    # max_iterations 도달 (D16/D18).
    logger.warning(
        "agent: max_iterations %d reached without final answer", max_iterations
    )
    return AgentLoopResult(
        final_answer="(최대 iteration 도달 — 최종 답변 없음)",
        iterations=max_iterations,
        stopped_reason=AgentStoppedReason.max_iterations,
        traces=traces,
    )
