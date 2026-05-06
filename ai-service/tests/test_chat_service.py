from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.chat import ChatMessage, ChatRequest
from ai_helper_ai.services import chat_service


def _fake_completion(content: str) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


@pytest.mark.asyncio
async def test_chat_returns_completion_content(monkeypatch: pytest.MonkeyPatch) -> None:
    create = AsyncMock(return_value=_fake_completion("hello back"))
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(chat_service, "get_client", lambda: fake_client)

    req = ChatRequest(messages=[ChatMessage(role="user", content="hi")])
    res = await chat_service.chat(req)

    assert res.content == "hello back"
    create.assert_awaited_once()
    kwargs = create.await_args.kwargs
    assert kwargs["messages"] == [{"role": "user", "content": "hi"}]
    assert kwargs["temperature"] == 0.7


@pytest.mark.asyncio
async def test_chat_uses_request_model_override(monkeypatch: pytest.MonkeyPatch) -> None:
    create = AsyncMock(return_value=_fake_completion("ok"))
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(chat_service, "get_client", lambda: fake_client)

    req = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="custom-model")
    res = await chat_service.chat(req)

    assert res.model == "custom-model"
    assert create.await_args.kwargs["model"] == "custom-model"


@pytest.mark.asyncio
async def test_chat_wraps_upstream_error(monkeypatch: pytest.MonkeyPatch) -> None:
    create = AsyncMock(side_effect=RuntimeError("boom"))
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(chat_service, "get_client", lambda: fake_client)

    req = ChatRequest(messages=[ChatMessage(role="user", content="hi")])
    with pytest.raises(chat_service.LLMUpstreamError, match="boom"):
        await chat_service.chat(req)
