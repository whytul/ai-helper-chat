from fastapi import APIRouter, HTTPException, Query
from sse_starlette.sse import EventSourceResponse

from ai_helper_ai.schemas.ask import AskRequest, AskResponse
from ai_helper_ai.services import ask_service

router = APIRouter(prefix="/api/ask", tags=["rag"])


@router.post("", response_model=AskResponse)
async def ask(req: AskRequest, stream: bool = Query(False)):
    """단순 RAG `/api/ask`.

    Returns AskResponse (JSON) by default.
    With ``?stream=true``, returns SSE stream (text/event-stream).
    SSE event 형식: metadata → citations → token (×N) → done.
    실패 시 error event (partial_response 동반).
    """
    if stream:
        return EventSourceResponse(ask_service.stream_ask(req), ping=10)
    try:
        return await ask_service.ask(req)
    except ValueError as e:
        # 미정의 collection 등 search_service.ValueError 가 위로 전파됨.
        raise HTTPException(status_code=400, detail=str(e)) from e
