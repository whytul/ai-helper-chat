"""G1 갈래2(전문읽기) — /api/fulltext-ask 스키마.

흐름: doc_id 로 원본 전문 회수 → 벡터DB/청킹 우회 → 전문을 LLM 컨텍스트에 통째로 stuff → 답변.
citation 은 항상 문서 1개 = ``[1]``.

정확성 우선 설계: 전문이 모델 컨텍스트(num_ctx - reserve)에 들어가지 않으면 **LLM 을 호출하지
않고 명시 거부**한다(fits=False). silent truncation 으로 그럴듯하게 틀린 답이 나오는
거짓 정확성을 원천 차단.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class FulltextAskRequest(BaseModel):
    # document_store 의 doc_id(저장소 기준 상대경로 POSIX).
    doc_id: str = Field(min_length=1)
    query: str = Field(min_length=1)


class FulltextAskResponse(BaseModel):
    # LLM 원본 답변. fits=False 면 "문서가 커서 전문읽기 불가"라는 거부 안내.
    answer: str
    doc_id: str
    title: str
    # 전문 토큰 수(bge-m3 근사). 적합 판정의 좌변.
    context_token_count: int
    # 적합 판정 기준 = num_ctx - reserve.
    context_budget: int
    # 전문이 컨텍스트 budget 안에 들어갔나. False면 LLM 호출 0(명시 거부).
    fits: bool
    # 답변 본문의 [N] 중 1 범위 밖(환각). 갈래2는 문서 1개라 [1]만 유효.
    hallucinated_citations: list[int] = Field(default_factory=list)
