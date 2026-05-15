"""W7 agent loop 단위 — LLM client + tool 모킹. 6개 stopped_reason 분기 검증.

모델·Qdrant·backend 미사용 빠른 경로.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.agent import AgentStoppedReason
from ai_helper_ai.services.agent import loop as loop_module
from ai_helper_ai.services.agent.loop import run_agent_loop
from ai_helper_ai.services.agent.tools import Tool, ToolResult


@dataclass
class FakeFunc:
    name: str
    arguments: str


@dataclass
class FakeToolCall:
    id: str
    function: FakeFunc
    type: str = "function"


@dataclass
class FakeMessage:
    content: str = ""
    tool_calls: list[FakeToolCall] = field(default_factory=list)
    reasoning: str | None = None


@dataclass
class FakeChoice:
    message: FakeMessage
    finish_reason: str = "tool_calls"


@dataclass
class FakeCompletion:
    choices: list[FakeChoice]


def _completion(
    *,
    content: str = "",
    tool_calls: list[tuple[str, str, dict]] | None = None,
    finish_reason: str = "tool_calls",
    reasoning: str | None = None,
) -> FakeCompletion:
    """tool_calls=[(id, name, args_dict), ...] / 빈 list 면 LLM 이 답변."""
    tcs = [
        FakeToolCall(id=tid, function=FakeFunc(name=name, arguments=json.dumps(args)))
        for tid, name, args in (tool_calls or [])
    ]
    msg = FakeMessage(content=content, tool_calls=tcs, reasoning=reasoning)
    fr = "stop" if not tcs else finish_reason
    return FakeCompletion(choices=[FakeChoice(message=msg, finish_reason=fr)])


@dataclass
class FakeTool:
    """ToolResult 또는 Exception 시퀀스 반환."""

    name: str
    description: str = "fake tool"
    parameters_schema: dict[str, Any] = field(default_factory=lambda: {"type": "object"})
    responses: list[Any] = field(default_factory=list)
    call_log: list[dict[str, Any]] = field(default_factory=list)

    async def execute(self, arguments: dict[str, Any]) -> ToolResult:
        self.call_log.append(arguments)
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def patched_client(monkeypatch):
    """LLM client.chat.completions.create 모킹 + tokenizer 단순화."""
    create_mock = AsyncMock()

    class _Wrap:
        class chat:  # noqa: N801 — openai SDK style.
            class completions:  # noqa: N801
                create = create_mock

    monkeypatch.setattr(loop_module, "get_client", lambda: _Wrap())
    # tokenizer 는 sync — 글자 수로 deterministic (token budget 테스트 정확도).
    monkeypatch.setattr(loop_module, "count_tokens_batch", lambda texts: [len(t) for t in texts])
    return create_mock


async def test_completed_without_tool_call(patched_client) -> None:
    """LLM 이 첫 turn 부터 답변 — completed."""
    patched_client.return_value = _completion(content="바로 답변", tool_calls=[])

    res = await run_agent_loop(
        system_prompt="sys",
        user_query="q",
        tools=[FakeTool(name="t")],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.completed
    assert res.final_answer == "바로 답변"
    assert res.iterations == 1
    assert res.traces == []


async def test_happy_path_tool_then_answer(patched_client) -> None:
    """tool 호출 → 결과 → LLM 답변."""
    tool = FakeTool(name="search_code", responses=[ToolResult(summary="hit list", size=3)])
    patched_client.side_effect = [
        _completion(tool_calls=[("call1", "search_code", {"query": "x"})]),
        _completion(content="search [1] 결과 분석", tool_calls=[]),
    ]

    res = await run_agent_loop(
        system_prompt="sys",
        user_query="q",
        tools=[tool],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.completed
    assert res.final_answer == "search [1] 결과 분석"
    assert res.iterations == 2
    assert len(res.traces) == 1
    assert res.traces[0].tool_name == "search_code"
    assert res.traces[0].result_size == 3
    assert tool.call_log == [{"query": "x"}]


async def test_max_iterations_reached(patched_client) -> None:
    """tool 계속 호출 → max_iterations 도달."""
    tool = FakeTool(name="t", responses=[ToolResult(summary="r", size=1)] * 20)
    patched_client.return_value = _completion(tool_calls=[("c", "t", {"a": 1})])

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[tool],
        max_iterations=3,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.max_iterations
    assert res.iterations == 3
    assert len(res.traces) == 3


async def test_invalid_tool_name_retries_then_stops(patched_client) -> None:
    """LLM 이 존재하지 않는 tool 반복 호출 → retry 1회 후 invalid_tool_call."""
    patched_client.return_value = _completion(tool_calls=[("c", "ghost_tool", {})])

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[FakeTool(name="real")],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.invalid_tool_call
    assert len(res.traces) == 2  # initial + 1 retry, 둘 다 error trace.
    assert all(t.error and "does not exist" in t.error for t in res.traces)


async def test_invalid_json_arguments_retries_then_stops(patched_client) -> None:
    """LLM 이 깨진 JSON arguments → retry 1회 후 invalid_tool_call."""
    broken = FakeFunc(name="t", arguments="{not json}")
    msg = FakeMessage(tool_calls=[FakeToolCall(id="c", function=broken)])
    patched_client.return_value = FakeCompletion(choices=[FakeChoice(message=msg)])

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[FakeTool(name="t")],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.invalid_tool_call


async def test_tool_internal_error_no_retry_immediate_stop(patched_client) -> None:
    """tool 내부 raise (Qdrant/backend 5xx 등) → no retry, 즉시 tool_error."""
    tool = FakeTool(name="t", responses=[RuntimeError("backend 503")])
    patched_client.return_value = _completion(tool_calls=[("c", "t", {})])

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[tool],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.tool_error
    assert res.iterations == 1
    assert len(res.traces) == 1
    assert "RuntimeError" in (res.traces[0].error or "")
    assert "backend 503" in (res.traces[0].error or "")


async def test_value_error_from_tool_treated_as_invalid_argument(patched_client) -> None:
    """tool execute 의 ValueError → LLM 의 invalid argument 로 분류 (D20 a). retry 후 종료."""
    tool = FakeTool(
        name="t",
        responses=[ValueError("query required"), ValueError("query required")],
    )
    patched_client.return_value = _completion(tool_calls=[("c", "t", {})])

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[tool],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.invalid_tool_call


async def test_llm_error_propagates_to_stopped(patched_client) -> None:
    """LLM 호출 자체 fail → llm_error."""
    patched_client.side_effect = RuntimeError("ollama down")

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[FakeTool(name="t")],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.llm_error
    assert "ollama down" in res.final_answer


async def test_token_budget_exceeded_stops(patched_client, monkeypatch) -> None:
    """누적 context 가 AGENT_CONTEXT_TOKEN_BUDGET 초과 → token_budget."""
    monkeypatch.setattr(loop_module, "AGENT_CONTEXT_TOKEN_BUDGET", 5)
    # system + user 합 글자 수만으로도 5 초과.
    patched_client.return_value = _completion(content="x", tool_calls=[])

    res = await run_agent_loop(
        system_prompt="abcdef",
        user_query="ghij",  # 6+4=10 > 5
        tools=[FakeTool(name="t")],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.stopped_reason == AgentStoppedReason.token_budget


async def test_include_reasoning_attaches_summary(patched_client) -> None:
    """include_reasoning=True 시 ToolCallTrace.reasoning_summary 채워짐 (첫 200자)."""
    long_reasoning = "추론과정 " * 100  # 200자 훨씬 넘음.
    tool = FakeTool(name="t", responses=[ToolResult(summary="r", size=1)])
    patched_client.side_effect = [
        _completion(tool_calls=[("c", "t", {})], reasoning=long_reasoning),
        _completion(content="답변", tool_calls=[]),
    ]

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[tool],
        max_iterations=5,
        include_reasoning=True,
    )
    assert res.traces[0].reasoning_summary is not None
    assert len(res.traces[0].reasoning_summary) == 200


async def test_include_reasoning_false_omits_summary(patched_client) -> None:
    tool = FakeTool(name="t", responses=[ToolResult(summary="r", size=1)])
    patched_client.side_effect = [
        _completion(tool_calls=[("c", "t", {})], reasoning="something"),
        _completion(content="답변", tool_calls=[]),
    ]

    res = await run_agent_loop(
        system_prompt="s",
        user_query="q",
        tools=[tool],
        max_iterations=5,
        include_reasoning=False,
    )
    assert res.traces[0].reasoning_summary is None


def test_tool_protocol_runtime_check() -> None:
    """FakeTool 이 Tool Protocol 을 만족하는지 — agent loop 가 Tool 로 받음."""
    t = FakeTool(name="x")
    assert isinstance(t, Tool)
