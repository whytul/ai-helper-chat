from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.chat import ChatRequest, ChatResponse
from ai_helper_ai.services import chat_service

router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    try:
        return await chat_service.chat(req)
    except chat_service.LLMUpstreamError as exc:
        raise HTTPException(status_code=502, detail=f"LLM upstream error: {exc}") from exc
