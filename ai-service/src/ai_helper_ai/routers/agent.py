from fastapi import APIRouter, HTTPException, Query
from sse_starlette.sse import EventSourceResponse

from ai_helper_ai.schemas.agent import AgentRequest, AgentResponse
from ai_helper_ai.services.agent import service as agent_service

router = APIRouter(prefix="/api/agent", tags=["rag"])


@router.post("", response_model=AgentResponse)
async def agent(req: AgentRequest, stream: bool = Query(False)):
    """W7 Agentic RAG `/api/agent`.

    Returns AgentResponse (JSON) by default.
    With ``?stream=true``, returns SSE stream (text/event-stream).
    SSE event 형식: metadata → (iteration_change → tool_call → tool_result)×N →
    citations → token → done. 실패 시 error event.
    """
    if stream:
        return EventSourceResponse(agent_service.stream_agent(req), ping=10)
    try:
        return await agent_service.run(req)
    except ValueError as e:
        # search_code 의 미정의 collection 등 — search_service ValueError 전파.
        raise HTTPException(status_code=400, detail=str(e)) from e
