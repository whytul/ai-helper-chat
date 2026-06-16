"""G1 fulltext_ask_service 단위 테스트 — 전문 stuff / 컨텍스트 초과 거부 / 환각.

document_store(파일IO·bge-m3)와 chat_service(LLM)를 모킹해 모델 미사용 빠른 경로.
핵심 검증: 전문이 컨텍스트를 넘으면 **LLM 을 호출하지 않고 거부**(거짓 정확성 차단).
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.chat import ChatResponse
from ai_helper_ai.schemas.fulltext import FulltextAskRequest
from ai_helper_ai.services import fulltext_ask_service

_SAMPLE = "# Acme\nVPN 주소 vpn.acme.internal:4433"


@pytest.fixture
def patched(monkeypatch):
    chat_mock = AsyncMock()
    monkeypatch.setattr(fulltext_ask_service.chat_service, "chat", chat_mock)
    monkeypatch.setattr(
        fulltext_ask_service.document_store, "read_document", lambda doc_id: _SAMPLE
    )
    # tokenizer 모킹 — 글자 수로 deterministic.
    monkeypatch.setattr(
        fulltext_ask_service.document_store, "count_text_tokens", lambda text: len(text)
    )

    class _P:
        chat = chat_mock

    return _P()


def _set_ctx(monkeypatch, num_ctx: int, reserve: int) -> None:
    monkeypatch.setattr(fulltext_ask_service.settings, "fulltext_num_ctx", num_ctx)
    monkeypatch.setattr(fulltext_ask_service.settings, "fulltext_reserve_tokens", reserve)


async def test_fulltext_ask_happy_path_stuffs_full_text(patched, monkeypatch) -> None:
    _set_ctx(monkeypatch, num_ctx=10_000, reserve=100)
    patched.chat.return_value = ChatResponse(
        content="VPN 주소는 vpn.acme.internal:4433 입니다 [1].", model="x"
    )

    res = await fulltext_ask_service.ask(FulltextAskRequest(doc_id="acme.md", query="VPN 주소?"))

    assert res.fits is True
    assert res.doc_id == "acme.md"
    assert res.title == "Acme"  # 첫 H1
    assert res.context_token_count == len(_SAMPLE)
    assert res.context_budget == 10_000 - 100
    assert res.hallucinated_citations == []
    assert patched.chat.await_count == 1
    # 전문이 user 메시지에 통째로 들어갔는지.
    user_msg = patched.chat.await_args.args[0].messages[1].content
    assert "vpn.acme.internal:4433" in user_msg


async def test_fulltext_ask_rejects_oversized_without_calling_llm(patched, monkeypatch) -> None:
    # budget(=5) < 전문 토큰 → 거부.
    _set_ctx(monkeypatch, num_ctx=10, reserve=5)

    res = await fulltext_ask_service.ask(FulltextAskRequest(doc_id="acme.md", query="q"))

    assert res.fits is False
    assert patched.chat.await_count == 0  # 핵심 — LLM 호출 0
    assert res.context_budget == 5
    assert "초과" in res.answer


async def test_fulltext_ask_flags_hallucinated_citation(patched, monkeypatch) -> None:
    _set_ctx(monkeypatch, num_ctx=10_000, reserve=100)
    # [1] 정상 / [2] 환각(문서 1개) / [foo] 무시.
    patched.chat.return_value = ChatResponse(content="답 [1] 그리고 [2] 와 [foo]", model="x")

    res = await fulltext_ask_service.ask(FulltextAskRequest(doc_id="a.md", query="q"))

    assert res.hallucinated_citations == [2]
    assert res.answer == "답 [1] 그리고 [2] 와 [foo]"  # 본문 원본 보존


def test_validate_citations_only_index_one_valid() -> None:
    assert fulltext_ask_service._validate_citations("[1] [1] [3] [2]") == [2, 3]
