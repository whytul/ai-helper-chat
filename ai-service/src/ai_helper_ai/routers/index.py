from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.index import IndexRequest, IndexResult
from ai_helper_ai.services import index_service

router = APIRouter(prefix="/api/index", tags=["rag"])


@router.post("", response_model=IndexResult)
async def index(req: IndexRequest) -> IndexResult:
    try:
        return await index_service.index(req)
    except ValueError as e:
        # 미정의 컬렉션 등 입력 검증 실패. startup ensure 정책상 컬렉션은 사전 정의돼 있어야 함.
        raise HTTPException(status_code=400, detail=str(e)) from e
