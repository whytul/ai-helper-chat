"""W7 Agent — Tool 추상화 + search_code / get_call_chain 구현.

설계 (docs/eval/W7_agent_design.md §2):
- Tool 프로토콜 — name/description/parameters_schema/execute. OpenAI tool calling 호환 JSON
  스키마(`{"type": "function", "function": {...}}`) 로 변환 가능.
- 두 도구의 chaining: search_code 응답에 ``function_id`` (W6-2 청크 id 의 ``java_method:``
  prefix 떼서 W4 call graph fqId 형식) → LLM 이 get_call_chain 인자로 그대로 전달.
- per-tool result 1500 토큰 잘림 가드(D19 a) — 누적 컨텍스트 폭발 방지.
- retry 정책(D20): network blip 은 tool 내부 2-3회 retry, 그 외 fail 은 호출자가 처리.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.embedding.bge_m3 import count_tokens_batch
from ai_helper_ai.schemas.search import FilterCondition, SearchRequest
from ai_helper_ai.services import search_service

logger = logging.getLogger(__name__)

# tool 결과 1개의 컨텍스트 토큰 상한 (D19 a). 큰 검색·call_chain 결과 안전선.
# 누적 컨텍스트 한계(D19 b)는 agent loop 가 관리.
_PER_TOOL_RESULT_TOKEN_CAP = 1500

# W6-2 청크 자연 키의 type prefix — function_id 변환에 사용.
_JAVA_METHOD_PREFIX = "java_method:"

# Network blip retry — transient 만. tool 내부 fail(5xx, business error)은 retry 안 함(D20 b).
_TRANSIENT_RETRY = 2
_TRANSIENT_BACKOFF_S = 0.5


@dataclass(frozen=True)
class ToolResult:
    """tool 호출 결과 — agent loop 가 LLM 컨텍스트에 박을 형태.

    summary 는 응답·LLM 입력 양쪽에 사용 (이미 1500 토큰 안). full 은 별도 로그.
    """

    summary: str  # LLM 에 던질 본문 (이미 _PER_TOOL_RESULT_TOKEN_CAP 안)
    size: int  # hit 수 / edge 수 — 메타·디버깅용


@runtime_checkable
class Tool(Protocol):
    """OpenAI tool calling 호환 인터페이스.

    name/description/parameters_schema 가 LLM 에게 노출됨 — D17 검증에서 description 의
    사용 시점 명료성이 chaining 성공을 좌우. 변경 시 description 다듬는 게 핵심.
    """

    name: str
    description: str
    parameters_schema: dict[str, Any]  # JSON Schema (OpenAI function.parameters)

    async def execute(self, arguments: dict[str, Any]) -> ToolResult: ...


def to_openai_spec(tool: Tool) -> dict[str, Any]:
    """OpenAI chat completions 의 ``tools`` 파라미터 형식으로 변환."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.parameters_schema,
        },
    }


def _truncate_summary(text: str, cap: int = _PER_TOOL_RESULT_TOKEN_CAP) -> str:
    """bge-m3 tokenizer 기준 cap 토큰 안으로 자름. 잘림 시 안내 suffix.

    검색 hit / edge list 등 길어질 수 있는 결과 안전선.
    """
    token_count = count_tokens_batch([text])[0]
    if token_count <= cap:
        return text
    # 글자/토큰 비율로 대략 자르기. bge-m3 한국어 평균 1.5~3 char/token → 보수적으로 char 단위.
    # 정확도보다 안전성 — over-truncation OK.
    ratio = cap / token_count
    cut_at = max(1, int(len(text) * ratio * 0.9))  # 0.9 안전 마진
    return text[:cut_at] + f"\n\n... (truncated, original {token_count} tokens > cap {cap})"


def chunk_id_to_function_id(chunk_id: str) -> str:
    """W6-2 청크 id → W4 call graph fqId 변환.

    ``java_method:com.example.Svc.foo(int)`` → ``com.example.Svc.foo(int)``.
    java_method 외 type 은 call graph 대상 아님 (controller_mapping/jpa_entity 등) — caller
    가 알아서 분기 (search_code 가 java_method 위주로 회수되도록 prompt 유도 가능).
    """
    if chunk_id.startswith(_JAVA_METHOD_PREFIX):
        return chunk_id[len(_JAVA_METHOD_PREFIX):]
    return chunk_id  # 그대로 — call graph 에 없으면 backend 가 빈 list 반환


# ===== search_code =====


@dataclass
class SearchCodeTool:
    """W6-2 search_service wrap. rerank opt-in 으로 LLM 이 선택 가능."""

    collection: str
    filter: list[FilterCondition] = field(default_factory=list)

    name: str = field(default="search_code", init=False)
    description: str = field(
        default=(
            "Search the codebase by semantic meaning. "
            "Use when you need to find code related to a concept, feature, or behavior. "
            "Returns top relevant code chunks with their identifiers (id, function_id). "
            "function_id is the input for get_call_chain (chaining)."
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
                        "E.g., 'user creation logic', 'password validation', 'order cancel'."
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
            raise ValueError("search_code: 'query' is required")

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

        # LLM 에 줄 결과 — id/function_id/score/text(앞부분) 위주. payload 풀세트는 제외.
        lines = [f"Found {len(res.hits)} hits:"]
        for i, hit in enumerate(res.hits, start=1):
            fid = chunk_id_to_function_id(hit.id)
            snippet = hit.text[:300].replace("\n", " ")
            score_str = f"{hit.score:.3f}"
            lines.append(
                f"[{i}] id={hit.id} | function_id={fid} | score={score_str}\n    {snippet}"
            )

        summary = _truncate_summary("\n".join(lines))
        return ToolResult(summary=summary, size=len(res.hits))


# ===== get_call_chain =====


@dataclass
class GetCallChainTool:
    """W4 call graph 활용 — backend HTTP 호출.

    backend 미가용 시 httpx 가 raise → agent loop 가 tool_error stopped 로 분기 (D20 b).
    network blip 은 tool 내부 retry (D20 c).
    """

    name: str = field(default="get_call_chain", init=False)
    description: str = field(
        default=(
            "Trace call graph of a specific function. "
            "Use AFTER search_code to extend retrieval — finds related code that semantic "
            "search alone cannot reach. REQUIRES function_id from search_code result."
        ),
        init=False,
    )
    parameters_schema: dict[str, Any] = field(
        default_factory=lambda: {
            "type": "object",
            "properties": {
                "function_id": {
                    "type": "string",
                    "description": (
                        "Fully qualified function id, e.g. "
                        "com.example.UserService.createUser(UserDto). "
                        "Get this from search_code result's function_id field."
                    ),
                },
                "direction": {
                    "type": "string",
                    "enum": ["callers", "callees", "both"],
                    "description": (
                        # (b2) Tier 4 fail 분석 반영 — "impact" 단어가 양방향 모두 가능해
                        # LLM 결정 신호 약함. 구체 의미로 명료화.
                        "'callers' = code that DEPENDS ON this function "
                        "(use for 'who would break if this changes', 'impact analysis', "
                        "'what depends on X'). "
                        "'callees' = code that this function USES "
                        "(use for 'what does this function do', 'what does X call'). "
                        "'both' = combined. "
                        "If unsure, prefer 'both' to gather full context."
                    ),
                },
            },
            "required": ["function_id"],
        }
    )

    async def execute(self, arguments: dict[str, Any]) -> ToolResult:
        function_id = arguments.get("function_id")
        if not function_id:
            raise ValueError("get_call_chain: 'function_id' is required")
        direction = arguments.get("direction", "both")
        if direction not in {"callers", "callees", "both"}:
            raise ValueError(
                f"get_call_chain: invalid direction {direction!r}, "
                "expected callers/callees/both"
            )

        async with httpx.AsyncClient(
            base_url=settings.backend_base_url,
            timeout=settings.backend_timeout_s,
        ) as client:
            # direction=both 일 때 callers/callees 동시 호출 (asyncio.gather).
            # 순차 await 시: 첫 fetch raise 면 두 번째 coroutine 미await → RuntimeWarning.
            # gather + return_exceptions: 한쪽 실패해도 다른 쪽 결과 살리고, 예외는 일관 raise.
            labels: list[str] = []
            coros: list = []
            if direction in {"callers", "both"}:
                labels.append("callers")
                coros.append(self._fetch(client, "callers", function_id))
            if direction in {"callees", "both"}:
                labels.append("callees")
                coros.append(self._fetch(client, "callees", function_id))

            raw_results = await asyncio.gather(*coros, return_exceptions=True)
            # 한쪽이라도 raise 면 그 예외를 위로 전파(D20 b — tool_error 분기).
            # 한쪽만 성공한 경우 부분 결과 무시하고 fail-fast — 운영 디버깅 명확성 우선.
            for r in raw_results:
                if isinstance(r, BaseException):
                    raise r
            results: dict[str, list[dict[str, Any]]] = dict(zip(labels, raw_results, strict=True))

        # LLM 에 줄 결과 정형화.
        lines = [f"Call chain for function_id={function_id} (direction={direction}):"]
        total_edges = 0
        for label, edges in results.items():
            lines.append(f"\n{label} ({len(edges)}):")
            for e in edges:
                lines.append(
                    f"  - {e.get('callerFqId')} → {e.get('calleeFqId')} "
                    f"[kind={e.get('kind')}, resolved={e.get('resolved')}]"
                )
            total_edges += len(edges)

        if total_edges == 0:
            lines.append(
                "\n(no edges — function_id may not exist in call graph, or not yet indexed)"
            )

        summary = _truncate_summary("\n".join(lines))
        return ToolResult(summary=summary, size=total_edges)

    async def _fetch(
        self, client: httpx.AsyncClient, kind: str, function_id: str
    ) -> list[dict[str, Any]]:
        """transient network blip retry (D20 c). 5xx/4xx 는 retry 안 함."""
        path = f"/api/analyze/{kind}/{function_id}"
        last_exc: Exception | None = None
        for attempt in range(_TRANSIENT_RETRY + 1):
            try:
                resp = await client.get(path)
                resp.raise_for_status()
                return resp.json()
            except (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout) as e:
                last_exc = e
                if attempt < _TRANSIENT_RETRY:
                    logger.warning(
                        "get_call_chain transient error (attempt %d/%d): %s",
                        attempt + 1,
                        _TRANSIENT_RETRY + 1,
                        e,
                    )
                    await asyncio.sleep(_TRANSIENT_BACKOFF_S * (attempt + 1))
                    continue
            # 그 외 httpx.HTTPStatusError 등은 즉시 raise (tool_error 분기).
        assert last_exc is not None
        raise last_exc
