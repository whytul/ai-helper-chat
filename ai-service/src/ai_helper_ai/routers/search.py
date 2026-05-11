from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.search import SearchRequest, SearchResult
from ai_helper_ai.services import search_service

router = APIRouter(prefix="/api/search", tags=["rag"])


@router.post("", response_model=SearchResult)
async def search(req: SearchRequest) -> SearchResult:
    try:
        return await search_service.search(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
