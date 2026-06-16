"""G1 갈래2(전문읽기) MVP — 파일시스템 문서 저장소.

벡터DB/임베딩/청킹을 우회하고 원본 문서를 doc_id 로 직접 다룬다(정확성 우선 = 누락 0).
- doc_id = ``fulltext_docs_dir`` 기준 상대 경로(POSIX). 후일 Postgres 스키마 키로 승격 가능.
- 지원 포맷(MVP) = 텍스트 계열(.md/.txt/.markdown). docx/pptx/xlsx 추출은 갈래1 ingest(Phase 1)에서.

저장소가 비었거나 없어도 list_documents 는 빈 목록을 반환(에러 아님) — 운영 초기 상태 허용.
"""

from __future__ import annotations

from pathlib import Path

from ai_helper_ai.config import settings
from ai_helper_ai.embedding.bge_m3 import count_tokens_batch
from ai_helper_ai.schemas.documents import DocumentInfo

# MVP 지원 확장자 — 별도 추출 없이 텍스트로 그대로 읽는 것만.
_TEXT_SUFFIXES = {".md", ".txt", ".markdown"}


class DocumentNotFoundError(Exception):
    """doc_id 가 저장소에 없거나 저장소 밖(path traversal)을 가리킴."""


def _docs_root() -> Path:
    return Path(settings.fulltext_docs_dir).resolve()


def _resolve_doc_path(doc_id: str) -> Path:
    """doc_id(상대경로) → 절대 경로. 저장소 밖 침투(.. / 절대경로)를 차단."""
    root = _docs_root()
    candidate = (root / doc_id).resolve()
    # candidate 가 root 자신이거나 root 하위가 아니면 거부.
    if candidate != root and root not in candidate.parents:
        raise DocumentNotFoundError(f"doc_id outside docs root: {doc_id}")
    if not candidate.is_file():
        raise DocumentNotFoundError(f"document not found: {doc_id}")
    return candidate


def extract_title(text: str, fallback: str) -> str:
    """마크다운 첫 H1(`# `) → 제목. 없으면 fallback(파일명 stem)."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def count_text_tokens(text: str) -> int:
    """전문 토큰 수 — bge-m3 토크나이저 기준.

    LLM(Gemma) 토크나이저와 정확히 일치하진 않으므로, 컨텍스트 적합 판정 시
    보수적 reserve 마진과 함께 써서 거짓 정확성(silent truncation)을 막는 용도.
    """
    if not text:
        return 0
    return count_tokens_batch([text])[0]


def read_document(doc_id: str) -> str:
    """전문(full text) 반환. UTF-8. 없으면 DocumentNotFoundError."""
    return _resolve_doc_path(doc_id).read_text(encoding="utf-8")


def list_documents() -> list[DocumentInfo]:
    """저장소의 텍스트 문서 목록(doc_id 정렬).

    각 문서를 읽어 토큰 수까지 계산하므로 bge-m3 로드를 트리거한다(MVP 문서 수 소규모 가정).
    """
    root = _docs_root()
    if not root.is_dir():
        return []
    docs: list[DocumentInfo] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        docs.append(
            DocumentInfo(
                doc_id=path.relative_to(root).as_posix(),
                title=extract_title(text, path.stem),
                format=path.suffix.lower().lstrip("."),
                char_count=len(text),
                token_count=count_text_tokens(text),
            )
        )
    return docs
