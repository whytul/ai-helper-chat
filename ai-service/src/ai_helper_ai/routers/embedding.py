from fastapi import APIRouter

from ai_helper_ai.schemas.embedding import EmbedRequest, EmbedResult
from ai_helper_ai.services import embedding_service

router = APIRouter(prefix="/api/embed", tags=["embedding"])


@router.post("", response_model=EmbedResult)
async def embed(req: EmbedRequest) -> EmbedResult:
    return await embedding_service.embed(req)
