from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.ask import AskRequest, AskResponse
from ai_helper_ai.services import ask_service

router = APIRouter(prefix="/api/ask", tags=["rag"])


@router.post("", response_model=AskResponse)
async def ask(req: AskRequest) -> AskResponse:
    try:
        return await ask_service.ask(req)
    except ValueError as e:
        # 미정의 collection 등 search_service.ValueError 가 위로 전파됨.
        raise HTTPException(status_code=400, detail=str(e)) from e
