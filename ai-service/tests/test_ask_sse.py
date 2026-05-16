"""D11 ask SSE streaming — backend·LLM·Qdrant monkey-patch.

검증 영역:
- event 형식 (metadata → citations → token → done)
- 빈 검색 fallback (LLM 호출 없이 고정 token + done)
- error event (LLM 실패 시 partial_response 동반)
- stream_ask generator 직접 호출 + ?stream=true endpoint
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.ask import AskRequest
from ai_helper_ai.schemas.search import SearchHit, SearchResult
from ai_helper_ai.services import ask_service

# ===== fake LLM stream =====


class _FakeChoice:
    def __init__(self, content: str) -> None:
        self.delta = type("Delta", (), {"content": content})()


class _FakeChunk:
    def __init__(self, content: str) -> None:
        self.choices = [_FakeChoice(content)]


class _FakeStream:
    """async iterator returning fake LLM chunks."""

    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._idx = 0

    def __aiter__(self) -> _FakeStream:
        return self

    async def __anext__(self) -> _FakeChunk:
        if self._idx >= len(self._tokens):
            raise StopAsyncIteration
        token = self._tokens[self._idx]
        self._idx += 1
        return _FakeChunk(token)


class _FakeCompletions:
    def __init__(self, tokens: list[str] | Exception) -> None:
        self._tokens = tokens

    async def create(self, **kwargs: Any) -> Any:
        if isinstance(self._tokens, Exception):
            raise self._tokens
        # stream=True → return AsyncStream
        return _FakeStream(self._tokens)


class _FakeChatNamespace:
    def __init__(self, tokens: list[str] | Exception) -> None:
        self.completions = _FakeCompletions(tokens)


class _FakeClient:
    def __init__(self, tokens: list[str] | Exception) -> None:
        self.chat = _FakeChatNamespace(tokens)


# ===== fixture =====


@pytest.fixture
def patch_llm(monkeypatch: pytest.MonkeyPatch):
    """LLM client + search_service 둘 다 monkey-patch."""

    def _apply(*, tokens: list[str] | Exception, hits: list[SearchHit] | None = None):
        monkeypatch.setattr(ask_service, "get_client", lambda: _FakeClient(tokens))

        async def fake_search(req):
            return SearchResult(hits=hits or [])

        monkeypatch.setattr(ask_service.search_service, "search", fake_search)

    return _apply


def _parse_sse_events(raw: str) -> list[tuple[str, dict]]:
    """SSE text → list of (event_name, data_dict)."""
    events = []
    cur_event = None
    for line in raw.splitlines():
        if line.startswith("event:"):
            cur_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            data = line.split(":", 1)[1].strip()
            try:
                events.append((cur_event, json.loads(data)))
            except json.JSONDecodeError:
                events.append((cur_event, {"_raw": data}))
            cur_event = None
        # ":" (comment / ping) 무시
    return events


def _make_hit(hid: str, text: str, score: float = 0.8) -> SearchHit:
    return SearchHit(id=hid, text=text, score=score, retrieval_score=None, payload={})


# ===== stream_ask generator direct =====


@pytest.mark.asyncio
async def test_stream_ask_empty_search_yields_fixed_response(patch_llm) -> None:
    """빈 검색 → citations(빈) + token(고정) + done. LLM 호출 0."""
    patch_llm(tokens=[], hits=[])
    events = []
    async for ev in ask_service.stream_ask(AskRequest(collection="c", query="x")):
        events.append(ev["event"])
    assert events == ["metadata", "citations", "token", "done"]


@pytest.mark.asyncio
async def test_stream_ask_with_hits_streams_tokens(patch_llm) -> None:
    """검색 hit 있으면 metadata → citations → token (N) → done."""
    patch_llm(
        tokens=["사용자", " 생성", " [1]"],
        hits=[_make_hit("h1", "createUser body")],
    )
    events: list[tuple[str, Any]] = []
    async for ev in ask_service.stream_ask(AskRequest(collection="c", query="사용자")):
        data = json.loads(ev["data"])
        events.append((ev["event"], data))

    types = [e[0] for e in events]
    assert types[0] == "metadata"
    assert types[1] == "citations"
    # token event N개
    token_events = [e for e in events if e[0] == "token"]
    assert len(token_events) == 3
    assert "".join(t[1]["text"] for t in token_events) == "사용자 생성 [1]"
    assert types[-1] == "done"

    done_meta = events[-1][1]["generation_metadata"]
    assert done_meta["llm_calls"] == 1
    assert done_meta["hallucinated_citations"] == []


@pytest.mark.asyncio
async def test_stream_ask_llm_error_emits_partial_response(patch_llm) -> None:
    """LLM 실패 시 error event + partial_response (그동안 token 비었어도 OK)."""
    patch_llm(
        tokens=RuntimeError("network blip"),
        hits=[_make_hit("h1", "body")],
    )
    events: list[tuple[str, dict]] = []
    async for ev in ask_service.stream_ask(AskRequest(collection="c", query="x")):
        events.append((ev["event"], json.loads(ev["data"])))

    types = [e[0] for e in events]
    assert types[-1] == "error"
    err = events[-1][1]
    assert err["code"] == "RuntimeError"
    assert err["partial_response"] == ""  # no token before error


@pytest.mark.asyncio
async def test_stream_ask_hallucinated_citations_detected(patch_llm) -> None:
    """답변에 [N] 인용 중 chunks_in_context 범위 밖이면 done.generation_metadata 에 박힘."""
    patch_llm(
        tokens=["답 ", "[1] ", "[99]"],  # [99] 환각 (chunks_in_context 1개)
        hits=[_make_hit("h1", "body")],
    )
    events = []
    async for ev in ask_service.stream_ask(AskRequest(collection="c", query="x")):
        events.append((ev["event"], json.loads(ev["data"])))
    done_meta = events[-1][1]["generation_metadata"]
    assert done_meta["hallucinated_citations"] == [99]


# ===== endpoint with ?stream=true =====


def test_ask_endpoint_stream_true_returns_event_stream(patch_llm) -> None:
    patch_llm(tokens=["hi"], hits=[_make_hit("h1", "body")])
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/ask?stream=true",
        json={"collection": "c", "query": "x"},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        body = "".join(resp.iter_text())
    events = _parse_sse_events(body)
    types = [e[0] for e in events]
    assert "metadata" in types
    assert "citations" in types
    assert "token" in types
    assert types[-1] == "done"


def test_ask_endpoint_stream_false_returns_json(patch_llm) -> None:
    """?stream 미설정 또는 false → 기존 AskResponse JSON."""
    patch_llm(tokens=[], hits=[])  # empty hits → fixed response
    client = TestClient(app)
    resp = client.post("/api/ask", json={"collection": "c", "query": "x"})
    assert resp.status_code == 200
    assert "application/json" in resp.headers["content-type"]
    body = resp.json()
    assert "answer" in body
