from fastapi import APIRouter, HTTPException, Query
from sse_starlette.sse import EventSourceResponse

from ai_helper_ai.schemas.chat import ChatRequest, ChatResponse
from ai_helper_ai.services import chat_service

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest, stream: bool = Query(False)):
    """LLM 직통 대화. ``?stream=true`` 면 SSE(metadata→token→done), 아니면 JSON 완성 응답."""
    if stream:
        return EventSourceResponse(chat_service.stream_chat(req), ping=10)
    try:
        return await chat_service.chat(req)
    except chat_service.LLMUpstreamError as exc:
        raise HTTPException(status_code=502, detail=f"LLM upstream error: {exc}") from exc
