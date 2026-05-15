"""D9 — /api/ask 단순 RAG endpoint 스키마.

흐름: 사용자 query → 검색(W6-2 reranker opt-in) → 청크 컨텍스트 stuff → LLM 답변 + 인용.

설계 결정 (memory D9 / W6-2_design 의 패턴 일관):
- `rerank: bool = False` — W6-2 opt-in 원칙. CPU 비용·안전한 롤아웃·A/B 자연성.
- `top_k: int = 5` — 'lost in the middle' 회피 + 토큰 예산 안전선. schema sanity bound `le=20`.
- 응답 메타 6개 (answer/citations/chunks_in_context/context_token_count/truncated/
  hallucinated_citations) **모두 항상 존재** — Optional 회피, 키 부재 = 응답 누락 의미.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from ai_helper_ai.schemas.search import FilterCondition


class AskRequest(BaseModel):
    collection: str = Field(min_length=1)
    query: str = Field(min_length=1)
    top_k: int = Field(
        default=5,
        ge=1,
        le=20,
        description=(
            "LLM 컨텍스트에 stuff 할 청크 수. 5 default — 'lost in the middle' 회피 + "
            "안전한 토큰 예산(평균 청크 200~500 토큰 × 5 = 1~2.5K). "
            "상한 20 은 schema sanity bound — 실제 컨텍스트 잘림은 service 단 "
            "token budget 가드가 처리."
        ),
    )
    # W6-2 opt-in. True 시 reranker 통과(CPU 면 query 당 ~2초 추가).
    rerank: bool = False
    # AND 조합. 빈 리스트면 무필터.
    filter: list[FilterCondition] = Field(default_factory=list)


class Citation(BaseModel):
    # 호출 측이 인덱싱 시 보낸 자연 키 (Qdrant point uuid 가 아님).
    id: str
    # 청크 본문 — UI 미리보기·footnote 매핑에 사용.
    text: str
    # rerank on: reranker confidence / off: RRF score.
    score: float
    # rerank on 시 RRF 원본 보존. off 시 None.
    retrieval_score: float | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class AskResponse(BaseModel):
    # LLM 원본 그대로 — 환각 인용도 답변엔 보존(투명성). 메타로 경고만.
    answer: str
    # 검색된 전체 hits(reranker 통과 후 순서). 빈 검색 결과면 [].
    citations: list[Citation] = Field(default_factory=list)
    # LLM 이 실제로 본 청크 id (citations 의 prefix, 정렬 순서 그대로).
    # footnote 인덱스 매핑: [1] ↔ chunks_in_context[0], ... [N] ↔ chunks_in_context[N-1].
    chunks_in_context: list[str] = Field(default_factory=list)
    # 컨텍스트에 들어간 청크 본문 토큰 합 (system 프롬프트·query 제외).
    context_token_count: int = 0
    # token budget 초과로 뒤쪽 청크 잘렸나.
    truncated: bool = False
    # 답변 본문의 [N] 인용 중 chunks_in_context 범위 밖인 인덱스(환각).
    # 빈 list = 환각 없음. 답변 본문은 LLM 원본 보존(클라가 표시 정책 결정).
    hallucinated_citations: list[int] = Field(default_factory=list)
