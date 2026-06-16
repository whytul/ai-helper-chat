"""G1 갈래2(전문읽기) — /api/fulltext-ask endpoint.

POST /api/fulltext-ask {doc_id, query}      → FulltextAskResponse (JSON)
POST /api/fulltext-ask?stream=true {...}    → SSE (metadata → citations → token×N → done / error)

전문이 모델 컨텍스트에 들어가지 않으면 LLM 호출 없이 명시 거부(fits=False) — 서비스 단 처리.
"""

from fastapi import APIRouter, HTTPException, Query
from sse_starlette.sse import EventSourceResponse

from ai_helper_ai.schemas.fulltext import FulltextAskRequest, FulltextAskResponse
from ai_helper_ai.services import fulltext_ask_service
from ai_helper_ai.services.document_store import DocumentNotFoundError

router = APIRouter(prefix="/api/fulltext-ask", tags=["rag"])


@router.post("", response_model=FulltextAskResponse)
async def fulltext_ask(req: FulltextAskRequest, stream: bool = Query(False)):
    """단일 문서 전문읽기 RAG. ``?stream=true`` 면 SSE(text/event-stream)."""
    if stream:
        # doc not found / LLM 실패는 generator 안에서 error event 로 처리.
        return EventSourceResponse(fulltext_ask_service.stream_ask(req), ping=10)
    try:
        return await fulltext_ask_service.ask(req)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
