"""Markdown 문서 → IndexItem-호환 chunk list.

W_chatbot_fork_design § 2/§ 5 박힘 답습:
- chunk 단위 = H1/H2/H3 heading section.
- 자연 키 = doc:{doc_path}:section:{anchor} (멱등 갱신).
- payload = doc_path + section_title + heading_level + anchor + section_path (위계).
- 빈 section (heading 만, body X) = chunk 박힘 X.

H4 이하 = 부모 section 본문 안 박힘 (Phase 2 옵션). 산출물 platform spec 박힘 X — 단순.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+?)\s*$")


@dataclass
class DocumentChunk:
    """기존 IndexRequest.items 의 IndexItem 호환 형식.

    id/text/payload 를 그대로 dict 화 박아 /api/index 에 박힘.
    """

    id: str
    text: str
    payload: dict[str, object] = field(default_factory=dict)


def slugify(title: str) -> str:
    """heading title → anchor (Markdown 표준 GFM-ish).

    - 소문자
    - 영숫자·한글·하이픈 외 제거
    - 공백 → 하이픈
    - 양끝 하이픈 정리
    """
    text = title.lower().strip()
    text = re.sub(r"[^\w\s\-가-힣]", "", text, flags=re.UNICODE)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or "section"


def chunk_markdown(content: str, doc_path: str) -> list[DocumentChunk]:
    """Markdown content → DocumentChunk list.

    H1/H2/H3 단위 split. body 없는 section 은 skip.
    section_path = "H1 title > H2 title > H3 title" (현재 heading 위계).
    """
    chunks: list[DocumentChunk] = []
    heading_stack: list[str] = []  # index = level-1
    current_level: int = 0
    current_title: str = ""
    current_anchor: str = ""
    current_body: list[str] = []

    def flush() -> None:
        if current_level == 0:
            return
        body = "\n".join(current_body).strip()
        if not body:
            return
        section_path = " > ".join(heading_stack[:current_level])
        chunks.append(
            DocumentChunk(
                id=f"doc:{doc_path}:section:{current_anchor}",
                text=body,
                payload={
                    "doc_path": doc_path,
                    "section_title": current_title,
                    "heading_level": current_level,
                    "anchor": current_anchor,
                    "section_path": section_path,
                },
            )
        )

    for line in content.splitlines():
        m = _HEADING_RE.match(line)
        if m:
            flush()
            level = len(m.group(1))
            title = m.group(2).strip()
            # heading stack 정정 — 위계 stack 유지.
            heading_stack = heading_stack[: level - 1] + [title]
            current_level = level
            current_title = title
            current_anchor = slugify(title)
            current_body = []
        elif current_level > 0:
            current_body.append(line)
        # heading 박히기 전 line = preamble — 박지 마.

    flush()
    return chunks
