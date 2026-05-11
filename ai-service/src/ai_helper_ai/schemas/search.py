"""검색 endpoint 스키마.

설계:
- dense + sparse hybrid 검색. fusion 방식은 RRF (D4 결정 — bge-m3 권장, 점수 스케일 무관).
- ``filter`` 1차는 단순 must=AND (key/value match) 만. 복잡 필터는 W7 (Agentic RAG) 시점.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class FilterCondition(BaseModel):
    key: str = Field(min_length=1)
    # 단순 equality. range/regex 등은 W7.
    value: Any


class SearchRequest(BaseModel):
    collection: str = Field(min_length=1)
    query: str = Field(min_length=1)
    top_k: int = Field(default=10, ge=1, le=100)
    # AND 조합. 빈 리스트면 무필터.
    filter: list[FilterCondition] = Field(default_factory=list)


class SearchHit(BaseModel):
    # 호출 측이 인덱싱 시 보낸 원본 자연 키. payload 의 _external_id 에서 복원.
    id: str
    # 청크 본문 — LLM 컨텍스트에 그대로 던질 수 있도록 별도 필드로 노출.
    # 인덱싱 시 자동 박혔던 _text payload 에서 복원되며 응답 payload 에선 제거됨.
    text: str
    score: float
    payload: dict[str, Any]


class SearchResult(BaseModel):
    hits: list[SearchHit]
