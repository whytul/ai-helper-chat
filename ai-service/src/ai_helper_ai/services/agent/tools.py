"""Agent — Tool 추상화 + search_doc 구현.

W_chatbot_fork_design § 6 박힘 답습:
- chatbot fork 본질 = 일반 도메인 RAG. 1차 tool = search_doc 만.
- Phase 2 외부 tool (HR/근태/메일/일정) = upstream agent loop 답습 + 별 Tool 박힘.

설계:
- Tool 프로토콜 — name/description/parameters_schema/execute. OpenAI tool calling 호환.
- per-tool result 1500 토큰 잘림 가드 — 누적 컨텍스트 폭발 방지.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

from ai_helper_ai.embedding.bge_m3 import count_tokens_batch
from ai_helper_ai.schemas.search import FilterCondition, SearchRequest
from ai_helper_ai.services import search_service

logger = logging.getLogger(__name__)

# tool 결과 1개의 컨텍스트 토큰 상한. 누적 컨텍스트 한계는 agent loop 가 관리.
_PER_TOOL_RESULT_TOKEN_CAP = 1500


@dataclass(frozen=True)
class ToolResult:
    """tool 호출 결과 — agent loop 가 LLM 컨텍스트에 박을 형태."""

    summary: str  # LLM 에 던질 본문 (이미 _PER_TOOL_RESULT_TOKEN_CAP 안)
    size: int  # hit 수 — 메타·디버깅용


@runtime_checkable
class Tool(Protocol):
    """OpenAI tool calling 호환 인터페이스."""

    name: str
    description: str
    parameters_schema: dict[str, Any]

    async def execute(self, arguments: dict[str, Any]) -> ToolResult: ...


def to_openai_spec(tool: Tool) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters_schema,
        },
    }


def _truncate_summary(text: str, cap: int = _PER_TOOL_RESULT_TOKEN_CAP) -> str:
    token_count = count_tokens_batch([text])[0]
    if token_count <= cap:
        return text
    ratio = cap / token_count
    cut_at = max(1, int(len(text) * ratio * 0.9))
    return text[:cut_at] + f"\n\n... (truncated, original {token_count} tokens > cap {cap})"


# ===== search_doc =====


@dataclass
class SearchDocTool:
    """문서 corpus 의미 검색 — search_service 답습.

    collection 은 보통 "docs". filter 박힘 옵션 (path prefix / heading_level 등).
    """

    collection: str
    filter: list[FilterCondition] = field(default_factory=list)

    name: str = field(default="search_doc", init=False)
    description: str = field(
        default=(
            "Search the document corpus (manuals/wiki) by semantic meaning. "
            "Use when answering user questions about documented information. "
            "Returns top relevant document sections with their identifiers "
            "(id, doc_path, section_path)."
        ),
        init=False,
    )
    parameters_schema: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Natural language description of what to find. "
                        "E.g., 'how to configure OAuth', 'API rate limits', '연차 신청 절차'."
                    ),
                },
                "top_k": {
                    "type": "integer",
                    "description": "Number of results (default 5, max 20).",
                },
                "rerank": {
                    "type": "boolean",
                    "description": (
                        "Apply cross-encoder reranker for higher precision. "
                        "Slower (~2s on CPU). Use for ambiguous queries or final-stage precision."
                    ),
                },
            },
            "required": ["query"],
        }
    )

    async def execute(self, arguments: dict[str, Any]) -> ToolResult:
        query = arguments.get("query")
        if not query:
            raise ValueError("search_doc: 'query' is required")

        top_k = int(arguments.get("top_k", 5))
        top_k = max(1, min(top_k, 20))
        rerank = bool(arguments.get("rerank", False))

        res = await search_service.search(
            SearchRequest(
                collection=self.collection,
                query=query,
                top_k=top_k,
                rerank=rerank,
                filter=self.filter,
            )
        )

        # LLM 에 줄 결과 — id / section_path / score / snippet 위주.
        lines = [f"Found {len(res.hits)} hits:"]
        for i, hit in enumerate(res.hits, start=1):
            payload = hit.payload or {}
            section_path = payload.get("section_path", "")
            doc_path = payload.get("doc_path", "")
            locator = f"{doc_path}#{payload['anchor']}" if payload.get("anchor") else doc_path
            snippet = hit.text[:300].replace("\n", " ")
            score_str = f"{hit.score:.3f}"
            lines.append(
                f"[{i}] id={hit.id} | {section_path} | {locator} | score={score_str}\n"
                f"    {snippet}"
            )

        summary = _truncate_summary("\n".join(lines))
        return ToolResult(summary=summary, size=len(res.hits))
