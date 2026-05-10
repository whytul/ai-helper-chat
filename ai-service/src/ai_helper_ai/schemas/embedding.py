"""bge-m3 임베딩 endpoint 스키마. dense + sparse 만 (ColBERT 미사용)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EmbedRequest(BaseModel):
    # 한 번 호출당 batch 상한 — 모델 메모리 보호 + 응답 크기 제한.
    texts: list[str] = Field(min_length=1, max_length=64)


class EmbedResult(BaseModel):
    # dense: 1024-dim FP32 벡터. cosine similarity 용.
    dense: list[list[float]]
    # sparse: token_id(int) → weight(float) 매핑. BM42-like lexical weights.
    # int 키를 JSON 표현 시 str 로 직렬화하지 않도록 dict[int, float] 유지.
    sparse: list[dict[int, float]]
