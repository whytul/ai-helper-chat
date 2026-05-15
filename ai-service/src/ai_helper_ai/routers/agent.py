from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.agent import AgentRequest, AgentResponse
from ai_helper_ai.services.agent import service as agent_service

router = APIRouter(prefix="/api/agent", tags=["rag"])


@router.post("", response_model=AgentResponse)
async def agent(req: AgentRequest) -> AgentResponse:
    try:
        return await agent_service.run(req)
    except ValueError as e:
        # search_code 의 미정의 collection 등 — search_service ValueError 전파.
        raise HTTPException(status_code=400, detail=str(e)) from e
