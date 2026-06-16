from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.chat import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)


class LLMUpstreamError(Exception):
    pass


async def chat(req: ChatRequest) -> ChatResponse:
    client = get_client()
    model = req.model or settings.llm_model
    try:
        completion = await client.chat.completions.create(
            model=model,
            messages=[m.model_dump() for m in req.messages],
            temperature=req.temperature,
        )
    except Exception as exc:
        raise LLMUpstreamError(str(exc)) from exc

    content = completion.choices[0].message.content or ""
    return ChatResponse(content=content, model=model)


# ===== SSE streaming variant (RAG 우회 — 출처/citation 없음) =====


async def stream_chat(req: ChatRequest) -> AsyncIterator[dict]:
    """LLM 직통 대화 SSE — event: metadata → token(×N) → done / error.

    ask/fulltext 와 달리 검색/출처가 없어 citations event 도 없다(순수 LLM).
    개발/코드 생성 등 RAG 가 필요 없는 용도.
    """
    model = req.model or settings.llm_model
    yield {
        "event": "metadata",
        "data": json.dumps({"endpoint": "chat", "model": model}),
    }

    client = get_client()
    answer_buf: list[str] = []
    try:
        stream = await client.chat.completions.create(
            model=model,
            messages=[m.model_dump() for m in req.messages],
            temperature=req.temperature,
            stream=True,
            timeout=settings.llm_timeout_s,
        )
        async for chunk in stream:
            token = chunk.choices[0].delta.content or ""
            if token:
                answer_buf.append(token)
                yield {"event": "token", "data": json.dumps({"text": token})}
    except Exception as e:
        logger.warning("stream_chat: LLM streaming error: %s", e)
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

    yield {
        "event": "done",
        "data": json.dumps({"generation_metadata": {"llm_calls": 1}}),
    }
