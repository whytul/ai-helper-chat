"""G1 갈래2(전문읽기) 서비스 — /api/fulltext-ask.

ask_service(갈래1 청크 RAG)와 형제 구조이되 **검색/청킹/임베딩을 우회**한다:
1. document_store 로 doc_id → 원본 전문 회수.
2. 전문 토큰 수 + reserve 가 모델 num_ctx 를 넘으면 **LLM 호출 없이 명시 거부**(거짓 정확성 차단).
3. 들어가면 전문을 footnote [1] 로 stuff → chat_service LLM 호출.
4. 환각 검증(_validate_citations) — 갈래2는 [1]만 유효.

환각검증 정규식·system 프롬프트 톤은 ask_service 와 일관(인용/모른다 지시).
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import AsyncIterator

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.chat import ChatMessage, ChatRequest
from ai_helper_ai.schemas.fulltext import FulltextAskRequest, FulltextAskResponse
from ai_helper_ai.services import chat_service, document_store

logger = logging.getLogger(__name__)

# 갈래2 system 프롬프트 — 단일 문서 전문을 [1] 로 주고 그 안에서만 답하게 한다.
_DEFAULT_SYSTEM_PROMPT = (
    "당신은 문서 분석 보조 AI입니다. 아래에 문서 [1]의 전문(全文)이 주어집니다.\n\n"
    "지시사항:\n"
    "1. 오직 주어진 문서 [1]의 내용만 근거로 사용자 질문에 한국어로 답하세요.\n"
    "2. 답변에서 근거를 인용할 때는 [1] 형식으로 표기하세요.\n"
    "3. 문서에 없는 정보는 추측하지 말고 "
    "'주어진 문서에서 확인할 수 없습니다' 라고 답하세요.\n"
)

_CITATION_RE = re.compile(r"\[(\d+)\]")


def get_system_prompt() -> str:
    """운영 튜닝용 — env 미설정 시 default."""
    return os.getenv("FULLTEXT_SYSTEM_PROMPT", _DEFAULT_SYSTEM_PROMPT)


def _validate_citations(answer: str) -> list[int]:
    """갈래2는 문서 1개 → [1] 만 유효. 그 외 인덱스는 환각."""
    indices = [int(m.group(1)) for m in _CITATION_RE.finditer(answer)]
    return sorted({i for i in indices if i != 1})


def _build_user_message(query: str, title: str, full_text: str) -> str:
    return f"문서 [1] (제목: {title}):\n{full_text}\n\n질문: {query}"


def _context_budget() -> int:
    """전문이 들어가야 할 토큰 한도 = num_ctx - 응답/프롬프트 reserve."""
    return settings.fulltext_num_ctx - settings.fulltext_reserve_tokens


def _reject_message(title: str, tokens: int, budget: int) -> str:
    return (
        f"문서 '{title}'(약 {tokens} 토큰)이 전문읽기 컨텍스트 한도(약 {budget} 토큰)를 "
        "초과하여 전체를 읽을 수 없습니다. 청크 검색(갈래1) 또는 더 큰 컨텍스트 모델을 사용하세요."
    )


def _load(req: FulltextAskRequest) -> tuple[str, str, int, int, bool]:
    """공통 전처리 — (전문, 제목, 토큰수, budget, fits). DocumentNotFoundError 전파."""
    full_text = document_store.read_document(req.doc_id)
    title = document_store.extract_title(full_text, req.doc_id)
    tokens = document_store.count_text_tokens(full_text)
    budget = _context_budget()
    return full_text, title, tokens, budget, tokens <= budget


async def ask(req: FulltextAskRequest) -> FulltextAskResponse:
    """비스트리밍 전문읽기. 전문이 안 들어가면 LLM 호출 없이 거부."""
    full_text, title, tokens, budget, fits = _load(req)

    if not fits:
        logger.warning(
            "fulltext_ask: doc %s rejected — %d tokens > budget %d", req.doc_id, tokens, budget
        )
        return FulltextAskResponse(
            answer=_reject_message(title, tokens, budget),
            doc_id=req.doc_id,
            title=title,
            context_token_count=tokens,
            context_budget=budget,
            fits=False,
        )

    chat_res = await chat_service.chat(
        ChatRequest(
            messages=[
                ChatMessage(role="system", content=get_system_prompt()),
                ChatMessage(role="user", content=_build_user_message(req.query, title, full_text)),
            ],
            temperature=0.2,  # 근거 기반 답변 — 결정적 출력 선호.
        )
    )

    hallucinated = _validate_citations(chat_res.content)
    if hallucinated:
        logger.warning("fulltext_ask: hallucinated citation indices %s", hallucinated)

    return FulltextAskResponse(
        answer=chat_res.content,
        doc_id=req.doc_id,
        title=title,
        context_token_count=tokens,
        context_budget=budget,
        fits=True,
        hallucinated_citations=hallucinated,
    )


# ===== SSE streaming variant (ask_service.stream_ask 와 형제 형식) =====


async def stream_ask(req: FulltextAskRequest) -> AsyncIterator[dict]:
    """SSE generator — event: metadata → citations → token(×N) → done / error.

    doc not found / 전문 초과(거부) / LLM 실패를 모두 generator 안에서 처리(스트림 무중단).
    """
    yield {
        "event": "metadata",
        "data": json.dumps(
            {"endpoint": "fulltext-ask", "model": settings.llm_model, "doc_id": req.doc_id}
        ),
    }

    # 1) 전문 회수 — 없으면 error event 로 종료.
    try:
        full_text, title, tokens, budget, fits = _load(req)
    except document_store.DocumentNotFoundError as e:
        yield {
            "event": "error",
            "data": json.dumps({"code": "DocumentNotFound", "message": str(e)[:200]}),
        }
        return

    # 2) citations event — 갈래2는 문서 1개(=[1]).
    yield {
        "event": "citations",
        "data": json.dumps(
            {
                "doc_id": req.doc_id,
                "title": title,
                "context_token_count": tokens,
                "context_budget": budget,
                "fits": fits,
            }
        ),
    }

    # 3) 전문이 안 들어가면 거부 메시지 토큰 + done (LLM 호출 0).
    if not fits:
        logger.warning(
            "stream fulltext_ask: doc %s rejected — %d tokens > budget %d",
            req.doc_id,
            tokens,
            budget,
        )
        yield {"event": "token", "data": json.dumps({"text": _reject_message(title, tokens, budget)})}
        yield {
            "event": "done",
            "data": json.dumps(
                {"generation_metadata": {"llm_calls": 0, "rejected": True, "fits": False}}
            ),
        }
        return

    # 4) LLM streaming.
    client = get_client()
    answer_buf: list[str] = []
    try:
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": get_system_prompt()},
                {"role": "user", "content": _build_user_message(req.query, title, full_text)},
            ],
            temperature=0.2,
            stream=True,
            timeout=settings.llm_timeout_s,
        )
        async for chunk in stream:
            token = chunk.choices[0].delta.content or ""
            if token:
                answer_buf.append(token)
                yield {"event": "token", "data": json.dumps({"text": token})}
    except Exception as e:
        logger.warning("stream fulltext_ask: LLM streaming error: %s", e)
        yield {
            "event": "error",
            "data": json.dumps(
                {
                    "code": type(e).__name__,
                    "message": str(e)[:200],
                    "partial_response": "".join(answer_buf),
                }
            ),
        }
        return

    # 5) 환각 검증 + done.
    hallucinated = _validate_citations("".join(answer_buf))
    yield {
        "event": "done",
        "data": json.dumps(
            {
                "generation_metadata": {
                    "llm_calls": 1,
                    "fits": True,
                    "context_token_count": tokens,
                    "hallucinated_citations": hallucinated,
                }
            }
        ),
    }
