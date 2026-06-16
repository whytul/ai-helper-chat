"""G1 갈래2(전문읽기) — 문서 목록 endpoint.

GET /api/documents — 저장소(fulltext_docs_dir)의 텍스트 문서 목록.
갈래2는 "어떤 문서를 읽을지"를 사용자가 고르는 게 MVP 전제 → 이 목록이 그 선택지를 제공한다.
"""

from fastapi import APIRouter

from ai_helper_ai.schemas.documents import DocumentListResponse
from ai_helper_ai.services import document_store

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=DocumentListResponse)
async def list_documents() -> DocumentListResponse:
    """저장소의 텍스트 문서 목록(doc_id/title/format/토큰수). 저장소가 비면 빈 목록."""
    return DocumentListResponse(documents=document_store.list_documents())
