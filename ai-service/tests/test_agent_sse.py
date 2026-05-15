"""D11 2차 — agent SSE streaming. LLM + tool execute 모두 monkey-patch.

검증 영역:
- agent loop 의 iteration_change/tool_call/tool_result event 흐름
- final answer 의 token event + done event
- tool execute 성공/실패 분기
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.agent import AgentRequest
from ai_helper_ai.services.agent import service as agent_service
from ai_helper_ai.services.agent.tools import ToolResult

# ===== fake OpenAI completion structures =====


class _FakeFunction:
    def __init__(self, name: str, arguments: str) -> None:
        self.name = name
        self.arguments = arguments


class _FakeToolCall:
    def __init__(self, tc_id: str, name: str, arguments: dict) -> None:
        self.id = tc_id
        self.type = "function"
        self.function = _FakeFunction(name, json.dumps(arguments))


class _FakeMessage:
    def __init__(
        self,
        content: str | None = None,
        tool_calls: list[_FakeToolCall] | None = None,
        reasoning: str | None = None,
    ) -> None:
        self.content = content
        self.tool_calls = tool_calls
        self.reasoning = reasoning


class _FakeChoice:
    def __init__(self, message: _FakeMessage, finish_reason: str = "stop") -> None:
        self.message = message
        self.finish_reason = finish_reason


class _FakeCompletion:
    def __init__(self, choices: list[_FakeChoice]) -> None:
        self.choices = choices


class _FakeCompletions:
    """Sequential completion mock — index 마다 다른 응답."""

    def __init__(self, completions: list[_FakeCompletion]) -> None:
        self._completions = completions
        self._idx = 0

    async def create(self, **kwargs: Any) -> _FakeCompletion:
        if self._idx >= len(self._completions):
            raise RuntimeError("FakeCompletions exhausted")
        c = self._completions[self._idx]
        self._idx += 1
        return c


class _FakeChat:
    def __init__(self, completions: list[_FakeCompletion]) -> None:
        self.completions = _FakeCompletions(completions)


class _FakeClient:
    def __init__(self, completions: list[_FakeCompletion]) -> None:
        self.chat = _FakeChat(completions)


# ===== fixture =====


@pytest.fixture
def patch_agent(monkeypatch: pytest.MonkeyPatch):
    """LLM client + tool execute monkey-patch.

    completions: 순차 응답 list. tool_results: tool 이름별 또는 단일.
    """

    def _apply(
        *,
        completions: list[_FakeCompletion],
        tool_result: ToolResult | Exception | None = None,
    ):
        if tool_result is None:
            tool_result = ToolResult(summary="fake hits", size=2)
        # 두 module 모두 monkey-patch — service.py 는 stream_agent 용,
        # loop.py 는 run() 의 run_agent_loop 용 (각 module 이 namespace 에 import 된
        # get_client 를 참조하므로 module 별로 patch 해야 함).
        from ai_helper_ai.services.agent import loop as loop_module

        fake_client_factory = lambda: _FakeClient(completions)  # noqa: E731
        monkeypatch.setattr(agent_service, "get_client", fake_client_factory)
        monkeypatch.setattr(loop_module, "get_client", fake_client_factory)

        async def fake_execute(self, arguments: dict):
            if isinstance(tool_result, Exception):
                raise tool_result
            return tool_result

        # SearchCodeTool / GetCallChainTool 둘 다 monkey-patch
        from ai_helper_ai.services.agent.tools import GetCallChainTool, SearchCodeTool

        monkeypatch.setattr(SearchCodeTool, "execute", fake_execute)
        monkeypatch.setattr(GetCallChainTool, "execute", fake_execute)

    return _apply


def _parse_sse_events(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    cur_event: str | None = None
    for line in raw.splitlines():
        if line.startswith("event:"):
            cur_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data = line.split(":", 1)[1].strip()
            try:
                events.append((cur_event or "", json.loads(data)))
            except json.JSONDecodeError:
                events.append((cur_event or "", {"_raw": data}))
            cur_event = None
    return events


# ===== stream_agent generator =====


@pytest.mark.asyncio
async def test_stream_agent_immediate_final_answer(patch_agent) -> None:
    """첫 iteration 에 LLM 이 tool 호출 없이 자연어 답변 → completed."""
    patch_agent(
        completions=[
            _FakeCompletion([_FakeChoice(_FakeMessage(content="답변입니다"))]),
        ]
    )
    events: list[tuple[str, dict]] = []
    async for ev in agent_service.stream_agent(
        AgentRequest(query="x", collection="c", max_iterations=3)
    ):
        events.append((ev["event"], json.loads(ev["data"])))

    types = [e[0] for e in events]
    assert types[0] == "metadata"
    assert "iteration_change" in types
    # tool_call event 없음 (LLM 이 tool 호출 안 함)
    assert "tool_call" not in types
    # final answer + citations + done
    assert "citations" in types
    assert "token" in types
    assert types[-1] == "done"

    done_meta = events[-1][1]["generation_metadata"]
    assert done_meta["stopped_reason"] == "completed"
    assert done_meta["tool_call_count"] == 0


@pytest.mark.asyncio
async def test_stream_agent_two_iterations_with_tool(patch_agent) -> None:
    """1st iter: search_code 호출. 2nd iter: 자연어 답변."""
    patch_agent(
        completions=[
            # 1st: tool_call
            _FakeCompletion(
                [
                    _FakeChoice(
                        _FakeMessage(
                            content=None,
                            tool_calls=[_FakeToolCall("tc1", "search_code", {"query": "사용자"})],
                        ),
                        finish_reason="tool_calls",
                    )
                ]
            ),
            # 2nd: final answer
            _FakeCompletion([_FakeChoice(_FakeMessage(content="검색 결과 [1]"))]),
        ],
        tool_result=ToolResult(summary="hits: ...", size=3),
    )

    events: list[tuple[str, dict]] = []
    async for ev in agent_service.stream_agent(
        AgentRequest(query="사용자", collection="c", max_iterations=3)
    ):
        events.append((ev["event"], json.loads(ev["data"])))

    types = [e[0] for e in events]
    assert types.count("iteration_change") == 2  # 2 iteration
    assert types.count("tool_call") == 1
    assert types.count("tool_result") == 1
    # tool_call 의 arguments resolved
    tool_call_ev = next(e for e in events if e[0] == "tool_call")
    assert tool_call_ev[1]["tool"] == "search_code"
    assert tool_call_ev[1]["arguments"] == {"query": "사용자"}
    # tool_result 의 size
    tool_result_ev = next(e for e in events if e[0] == "tool_result")
    assert tool_result_ev[1]["result_size"] == 3
    # final answer
    token_ev = next(e for e in events if e[0] == "token")
    assert "검색 결과" in token_ev[1]["text"]


@pytest.mark.asyncio
async def test_stream_agent_tool_internal_error(patch_agent) -> None:
    """Tool 내부 에러 → tool_error stopped. tool_result event 의 error 박힘."""
    patch_agent(
        completions=[
            _FakeCompletion(
                [
                    _FakeChoice(
                        _FakeMessage(
                            tool_calls=[_FakeToolCall("tc1", "search_code", {"query": "x"})]
                        ),
                        finish_reason="tool_calls",
                    )
                ]
            ),
        ],
        tool_result=RuntimeError("network blip"),
    )
    events: list[tuple[str, dict]] = []
    async for ev in agent_service.stream_agent(
        AgentRequest(query="x", collection="c", max_iterations=3)
    ):
        events.append((ev["event"], json.loads(ev["data"])))

    done_meta = events[-1][1]["generation_metadata"]
    assert done_meta["stopped_reason"] == "tool_error"
    tr = next(e for e in events if e[0] == "tool_result")
    assert "network blip" in tr[1]["error"]


@pytest.mark.asyncio
async def test_stream_agent_llm_error(patch_agent) -> None:
    """LLM call 자체 실패 → error event + return (done 없음)."""

    class _FailingCompletions:
        async def create(self, **kw):
            raise ConnectionError("ollama down")

    class _FailingClient:
        chat = type("C", (), {"completions": _FailingCompletions()})()

    import pytest as _pytest

    monkeypatch = _pytest.MonkeyPatch()
    monkeypatch.setattr(agent_service, "get_client", lambda: _FailingClient())
    try:
        events = []
        async for ev in agent_service.stream_agent(
            AgentRequest(query="x", collection="c", max_iterations=3)
        ):
            events.append((ev["event"], json.loads(ev["data"])))
        types = [e[0] for e in events]
        assert types[-1] == "error"
        assert "ConnectionError" in events[-1][1]["code"]
    finally:
        monkeypatch.undo()


# ===== endpoint with ?stream=true =====


def test_agent_endpoint_stream_true_returns_event_stream(patch_agent) -> None:
    patch_agent(
        completions=[
            _FakeCompletion([_FakeChoice(_FakeMessage(content="짧은 답변"))]),
        ]
    )
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/agent?stream=true",
        json={"query": "x", "collection": "c"},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        body = "".join(resp.iter_text())
    events = _parse_sse_events(body)
    types = [e[0] for e in events]
    assert "metadata" in types
    assert "iteration_change" in types
    assert "citations" in types
    assert "token" in types
    assert types[-1] == "done"


def test_agent_endpoint_stream_false_returns_json(patch_agent) -> None:
    """?stream 미설정 → 기존 AgentResponse JSON."""
    patch_agent(
        completions=[
            _FakeCompletion([_FakeChoice(_FakeMessage(content="동기 답변"))]),
        ]
    )
    client = TestClient(app)
    resp = client.post("/api/agent", json={"query": "x", "collection": "c"})
    assert resp.status_code == 200
    assert "application/json" in resp.headers["content-type"]
    body = resp.json()
    assert "answer" in body
    assert body["answer"] == "동기 답변"
