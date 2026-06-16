"""G1 갈래2(전문읽기) — 문서 목록 스키마.

doc_id = fulltext_docs_dir 기준 상대 경로(POSIX). 문서 동일성 키이자, 후일
Postgres 단일화 시 스키마 키로 그대로 승격 가능하도록 상대경로 + 메타 분리 구조.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class DocumentInfo(BaseModel):
    # 저장소 루트 기준 상대 경로(POSIX). 동일성 키.
    doc_id: str
    # 마크다운 첫 H1, 없으면 파일명(stem).
    title: str
    # 확장자(점 제외): md / txt / markdown.
    format: str
    char_count: int
    # bge-m3 토크나이저 기준 근사 토큰 수(LLM 토크나이저와 다를 수 있음).
    # 클라가 "전문읽기 가능 여부(num_ctx 이내)"를 가늠하는 용도.
    token_count: int


class DocumentListResponse(BaseModel):
    documents: list[DocumentInfo] = Field(default_factory=list)
