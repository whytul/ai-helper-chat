"""D9 ask_service 단위 테스트 — search·chat·tokenizer 모킹.

모델·Qdrant 미사용 빠른 경로. truncation/환각 추출/빈 검색 케이스 검증.
"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.ask import AskRequest
from ai_helper_ai.schemas.chat import ChatResponse
from ai_helper_ai.schemas.search import SearchHit, SearchResult
from ai_helper_ai.services import ask_service


def _hit(id_: str, text: str, score: float = 1.0) -> SearchHit:
    return SearchHit(
        id=id_, text=text, score=score, retrieval_score=None, payload={"type": "java_method"}
    )


@pytest.fixture
def patched(monkeypatch):
    """search/chat/tokenizer 모킹 헬퍼. patched.search/chat 으로 AsyncMock 접근."""
    search_mock = AsyncMock()
    chat_mock = AsyncMock()
    # tokenizer 는 sync — 텍스트당 글자 수로 환산해 deterministic.
    monkeypatch.setattr(ask_service, "count_tokens_batch", lambda texts: [len(t) for t in texts])
    monkeypatch.setattr(ask_service.search_service, "search", search_mock)
    monkeypatch.setattr(ask_service.chat_service, "chat", chat_mock)

    class _P:
        search = search_mock
        chat = chat_mock

    return _P()


async def test_ask_happy_path_returns_all_meta(patched) -> None:
    patched.search.return_value = SearchResult(
        hits=[_hit("a", "주문 생성"), _hit("b", "사용자 조회")]
    )
    patched.chat.return_value = ChatResponse(content="주문 생성 [1] 과 사용자 조회 [2].", model="x")

    res = await ask_service.ask(AskRequest(collection="c", query="q"))

    assert res.answer == "주문 생성 [1] 과 사용자 조회 [2]."
    assert [c.id for c in res.citations] == ["a", "b"]
    assert res.chunks_in_context == ["a", "b"]
    assert res.context_token_count == len("주문 생성") + len("사용자 조회")
    assert res.truncated is False
    assert res.hallucinated_citations == []


async def test_ask_empty_search_skips_llm_and_returns_fixed_answer(patched) -> None:
    """빈 검색이면 LLM 호출 회피 — 작은 모델 환각 방어 + 비용/지연 0.

    답변 문구는 system 프롬프트의 '모른다' 지시 문구와 동일(톤 일관).
    """
    patched.search.return_value = SearchResult(hits=[])

    res = await ask_service.ask(AskRequest(collection="c", query="q"))

    # 핵심 — chat 안 불림.
    assert patched.chat.await_count == 0
    assert res.answer == ask_service._NO_CHUNKS_ANSWER
    assert res.citations == []
    assert res.chunks_in_context == []
    assert res.context_token_count == 0
    assert res.truncated is False
    assert res.hallucinated_citations == []


async def test_ask_truncates_when_budget_exceeded(patched, monkeypatch) -> None:
    """단순 prefix slice — 한도 도달 시점 자르고 그 이후 다 drop."""
    monkeypatch.setattr(ask_service, "ASK_CONTEXT_TOKEN_BUDGET", 10)  # 작은 한도.

    patched.search.return_value = SearchResult(
        hits=[
            _hit("a", "abcde"),  # 5 토큰
            _hit("b", "fghij"),  # 5 토큰 — 누적 10 == 한도, 들어감
            _hit("c", "klmno"),  # 5 토큰 — 한도 초과, drop
        ]
    )
    patched.chat.return_value = ChatResponse(content="답.", model="x")

    res = await ask_service.ask(AskRequest(collection="c", query="q"))

    # citations 는 search 결과 전체 보존.
    assert len(res.citations) == 3
    # chunks_in_context 는 budget 안 prefix.
    assert res.chunks_in_context == ["a", "b"]
    assert res.context_token_count == 10
    assert res.truncated is True


async def test_ask_extracts_hallucinated_citation_indices(patched) -> None:
    """답변의 [N] 중 chunks_in_context 범위 밖이면 환각."""
    patched.search.return_value = SearchResult(hits=[_hit("a", "x"), _hit("b", "y")])
    # [1], [2] 정상 / [5] 는 환각 / [foo] 는 무시(숫자만 매칭).
    patched.chat.return_value = ChatResponse(content="A[1] B[2] C[5] D[foo]", model="x")

    res = await ask_service.ask(AskRequest(collection="c", query="q"))

    assert res.hallucinated_citations == [5]
    # 답변 본문은 LLM 원본 보존 — 환각 제거 안 함.
    assert res.answer == "A[1] B[2] C[5] D[foo]"


async def test_ask_passes_rerank_flag_to_search(patched) -> None:
    patched.search.return_value = SearchResult(hits=[])
    patched.chat.return_value = ChatResponse(content="x", model="x")

    await ask_service.ask(AskRequest(collection="c", query="q", rerank=True, top_k=7))

    search_req = patched.search.await_args.args[0]
    assert search_req.rerank is True
    assert search_req.top_k == 7
    assert search_req.collection == "c"


def test_validate_citations_zero_index_is_hallucination() -> None:
    # [0] 은 1-based 인덱싱 위반 → 환각.
    indices = ask_service._validate_citations("foo [0] bar [1]", n_chunks_in_context=2)
    assert indices == [0]


def test_validate_citations_dedupes_and_sorts() -> None:
    # 같은 환각 인덱스 여러 번 → 1번만 노출, 정렬.
    indices = ask_service._validate_citations("[7] [5] [7] [9]", n_chunks_in_context=3)
    assert indices == [5, 7, 9]
