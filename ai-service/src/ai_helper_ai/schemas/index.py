"""인덱싱 endpoint 스키마.

설계:
- 외부 ``id`` 는 자연 키 문자열(예: ``doc:guide/onboarding.md#section-3``). 내부에서
  uuid5 로 변환되어 Qdrant point id 가 됨. 같은 자연 키 = 같은 point → 자동 멱등 갱신.
- ``payload`` 는 자유 형식 메타. ``doc_path``, ``section_path`` 등 청크 메타 매핑은 W6-1C 결정사항.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class IndexItem(BaseModel):
    # 자연 키. uuid5 변환되어 Qdrant point id 가 됨. 빈 문자열 금지.
    id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    # 자유 메타. type/file_path/class_fq/method 등은 호출 측 책임 (W6-1C 결정).
    payload: dict[str, Any] = Field(default_factory=dict)


class IndexRequest(BaseModel):
    collection: str = Field(min_length=1)
    # 한 호출당 batch 상한 — 임베딩 메모리 + Qdrant upsert 페이로드 보호.
    items: list[IndexItem] = Field(min_length=1, max_length=128)


class IndexResult(BaseModel):
    indexed: int
    # 호출 측이 보낸 원본 자연 키 그대로 반사 (Qdrant point uuid 는 노출 안 함 — D5 fallback 가능성).  # noqa: E501
    ids: list[str]
