"""D9 — /api/ask 단순 RAG 서비스.

흐름:
1. ``search_service.search`` 로 top-K 청크 회수 (rerank opt-in — W6-2 일관).
2. 토큰 budget 가드 — bge-m3 tokenizer 로 청크 본문 토큰 합산, ``ASK_CONTEXT_TOKEN_BUDGET``
   초과 시 *단순 prefix slice* (정렬 순서에서 한도 도달 시점 자름, 뒤쪽 다 drop).
   greedy bin-packing 은 reranker 순서 의미 깸 → 미채택(W6-2 의 단일 식·변경 금지선 정신 일관).
3. system 프롬프트 + 청크 컨텍스트 stuff:
   - 청크는 footnote `[1] {본문}` 형식. **청크 ID 미노출** — 작은 모델(gemma4:e4b) 환각 방어 +
     토큰 비용↓. 인덱스↔ID 매핑은 응답의 ``chunks_in_context`` 순서로 제공.
   - "근거 없으면 모른다고 답하라" 지시 필수.
4. chat_service 로 LLM 호출.
5. ``validate_citations`` 후처리 — 답변의 ``[N]`` 인용 추출, ``1..len(chunks_in_context)``
   범위 밖이면 환각으로 메타에 노출. 답변 본문은 LLM 원본 보존(투명성).
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import AsyncIterator

from ai_helper_ai.config import settings
from ai_helper_ai.embedding.bge_m3 import count_tokens_batch
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.ask import AskRequest, AskResponse, Citation
from ai_helper_ai.schemas.chat import ChatMessage, ChatRequest
from ai_helper_ai.schemas.search import SearchRequest
from ai_helper_ai.services import chat_service, search_service

logger = logging.getLogger(__name__)

# 컨텍스트 토큰 한도 — 청크 본문 합산(system 프롬프트·query 제외).
# gemma4:e4b 컨텍스트 32K 가정 시 청크 stuff 에 8K 안배(나머지는 system + query + 응답).
# LLM 모델 변경·운영 환경별로 조정 가능하게 env (W6-2 의 MAX_RERANK_CANDIDATES 패턴 일관).
ASK_CONTEXT_TOKEN_BUDGET = int(os.getenv("ASK_CONTEXT_TOKEN_BUDGET", "8000"))

# system 프롬프트 — 운영 튜닝 위해 env override.
# 핵심 지시:
#   (a) 근거 없으면 모른다 — 환각 방어.
#   (b) footnote [N] 인용 — 청크 ID 미노출, 짧은 인덱스로 환각 최소화.
#   (c) 한국어 답변 — 가상 SI 도메인.
_DEFAULT_SYSTEM_PROMPT = (
    "당신은 SI 코드베이스 분석 보조 AI입니다. 아래에 검색된 청크들이 주어집니다. "
    "각 청크에는 [1], [2], ... 와 같은 번호가 매겨져 있습니다.\n\n"
    "지시사항:\n"
    "1. 주어진 청크들을 근거로 사용자 질문에 한국어로 답하세요.\n"
    "2. 답변에서 근거 청크를 인용할 때는 [1], [2] 형식으로 표기하세요.\n"
    "3. 청크에 없는 정보는 추측하지 말고 "
    "'주어진 문서에서 확인할 수 없습니다' 라고 답하세요.\n"
)


def get_system_prompt() -> str:
    """운영 튜닝용 — env 미설정 시 default 사용."""
    return os.getenv("ASK_SYSTEM_PROMPT", _DEFAULT_SYSTEM_PROMPT)


# 답변 본문의 [N] 인용 추출. 한 자 이상 숫자만 허용 — `[abc]`, `[1, 2]` 같은 형식 무시.
_CITATION_RE = re.compile(r"\[(\d+)\]")


def _extract_citation_indices(answer: str) -> list[int]:
    """답변에서 인용 인덱스 list — 중복 보존(같은 [1] 여러 번도 별 항목)."""
    return [int(m.group(1)) for m in _CITATION_RE.finditer(answer)]


def _validate_citations(answer: str, n_chunks_in_context: int) -> list[int]:
    """1..N 범위 밖 인덱스 = 환각. 중복 제거 + 정렬."""
    indices = _extract_citation_indices(answer)
    hallucinated = {i for i in indices if i < 1 or i > n_chunks_in_context}
    return sorted(hallucinated)


def _truncate_by_token_budget(
    citations: list[Citation], budget: int
) -> tuple[list[Citation], int, bool]:
    """단순 prefix slice — 한도 도달 시점에 자르고 그 이후 다 drop.

    Returns:
        (chunks_in_context, total_tokens, truncated)
    """
    if not citations:
        return [], 0, False

    # 한 번에 토큰 카운트 — bge-m3 tokenizer batch(모델 1회 로드 비용 amortize).
    texts = [c.text for c in citations]
    token_counts = count_tokens_batch(texts)

    chunks: list[Citation] = []
    total = 0
    for citation, tc in zip(citations, token_counts, strict=True):
        if total + tc > budget:
            # 한도 초과 청크부터 drop. truncated=True.
            return chunks, total, True
        chunks.append(citation)
        total += tc
    return chunks, total, False


def _build_user_message(query: str, chunks: list[Citation]) -> str:
    """user 메시지 — system 프롬프트가 지시한 footnote 인덱스 형식으로 청크 박음.

    청크 ID 는 미노출(인덱스만). 작은 모델 환각 방어 + 토큰 비용↓.
    빈 chunks 케이스는 호출 전에 ask() 가 차단 — 이 함수는 chunks >= 1 을 가정.
    """
    parts = [f"검색된 청크 ({len(chunks)}개):"]
    for i, citation in enumerate(chunks, start=1):
        parts.append(f"\n[{i}]\n{citation.text}")
    parts.append(f"\n\n질문: {query}")
    return "\n".join(parts)


# 빈 검색 결과 응답 문구 — system 프롬프트의 "모른다" 지시 문구와 동일(톤 일관).
# LLM 호출 회피로 비용·지연 0 + 작은 모델 환각 방어(system 지시 어김 위험 제거).
_NO_CHUNKS_ANSWER = "주어진 문서에서 관련 내용을 찾을 수 없습니다."


async def ask(req: AskRequest) -> AskResponse:
    """단순 RAG flow — 검색 → (빈 결과면 즉시 응답) → truncation → LLM stuff → 환각 검증."""
    # 1) 검색 — W6-2 search_service 그대로 (rerank opt-in, retrieval_score 보존).
    search_res = await search_service.search(
        SearchRequest(
            collection=req.collection,
            query=req.query,
            top_k=req.top_k,
            rerank=req.rerank,
            filter=req.filter,
        )
    )

    citations = [
        Citation(
            id=hit.id,
            text=hit.text,
            score=hit.score,
            retrieval_score=hit.retrieval_score,
            payload=hit.payload,
        )
        for hit in search_res.hits
    ]

    # 2) 빈 검색이면 LLM 호출 회피 — 고정 응답.
    # 작은 모델(gemma4:e4b) 이 system 의 "모른다" 지시 어겨 일반 지식으로 답할 위험 차단.
    if not citations:
        return AskResponse(answer=_NO_CHUNKS_ANSWER)

    # 3) 토큰 budget prefix slice.
    chunks_in_context, context_tokens, truncated = _truncate_by_token_budget(
        citations, ASK_CONTEXT_TOKEN_BUDGET
    )
    if truncated:
        logger.warning(
            "ask: context truncated — %d/%d chunks fit in %d token budget",
            len(chunks_in_context),
            len(citations),
            ASK_CONTEXT_TOKEN_BUDGET,
        )

    # 4) LLM 호출 — system + user 두 메시지.
    chat_res = await chat_service.chat(
        ChatRequest(
            messages=[
                ChatMessage(role="system", content=get_system_prompt()),
                ChatMessage(role="user", content=_build_user_message(req.query, chunks_in_context)),
            ],
            temperature=0.2,  # 인용·근거 답변이라 결정적 출력 선호.
        )
    )

    # 5) 환각 검증 — 답변의 [N] 중 1..len(chunks_in_context) 범위 밖.
    hallucinated = _validate_citations(chat_res.content, len(chunks_in_context))
    if hallucinated:
        logger.warning(
            "ask: hallucinated citation indices %s (chunks_in_context=%d)",
            hallucinated,
            len(chunks_in_context),
        )

    return AskResponse(
        answer=chat_res.content,
        citations=citations,
        chunks_in_context=[c.id for c in chunks_in_context],
        context_token_count=context_tokens,
        truncated=truncated,
        hallucinated_citations=hallucinated,
    )


# ===== D11 SSE streaming variant =====


async def stream_ask(req: AskRequest) -> AsyncIterator[dict]:
    """SSE generator — D11/D102 event 형식 (metadata/citations/token/done/error).

    sse-starlette EventSourceResponse 가 dict {"event": ..., "data": ...} 받아
    text/event-stream 형식으로 자동 변환 + ping=10s keepalive.

    흐름 (D107 옵션 A — search 동기 + LLM streaming):
    1. metadata event (endpoint/model/collection)
    2. search 동기 → citations event (chunks_in_context 포함)
    3. 빈 검색이면 고정 응답 token event + done (LLM 호출 회피)
    4. LLM stream=True → 각 token 마다 token event
    5. 답변 본문 누적 + 환각 검증 → done event (generation_metadata)
    6. LLM 실패 시 error event (partial_response 동반)
    """
    yield {
        "event": "metadata",
        "data": json.dumps(
            {
                "endpoint": "ask",
                "model": settings.llm_model,
                "collection": req.collection,
            }
        ),
    }

    # 1) 검색 (동기)
    search_res = await search_service.search(
        SearchRequest(
            collection=req.collection,
            query=req.query,
            top_k=req.top_k,
            rerank=req.rerank,
            filter=req.filter,
        )
    )
    citations = [
        Citation(
            id=hit.id,
            text=hit.text,
            score=hit.score,
            retrieval_score=hit.retrieval_score,
            payload=hit.payload,
        )
        for hit in search_res.hits
    ]

    # 2) 빈 검색 — citations + 고정 token + done
    if not citations:
        yield {
            "event": "citations",
            "data": json.dumps({"citations": [], "chunks_in_context": []}),
        }
        yield {"event": "token", "data": json.dumps({"text": _NO_CHUNKS_ANSWER})}
        yield {
            "event": "done",
            "data": json.dumps(
                {
                    "generation_metadata": {
                        "llm_calls": 0,
                        "no_chunks": True,
                        "hallucinated_citations": [],
                    }
                }
            ),
        }
        return

    # 3) 토큰 budget prefix slice
    chunks_in_context, context_tokens, truncated = _truncate_by_token_budget(
        citations, ASK_CONTEXT_TOKEN_BUDGET
    )

    # 4) citations event (chunks_in_context 포함)
    yield {
        "event": "citations",
        "data": json.dumps(
            {
                "citations": [c.model_dump() for c in citations],
                "chunks_in_context": [c.id for c in chunks_in_context],
                "context_token_count": context_tokens,
                "truncated": truncated,
            }
        ),
    }

    # 5) LLM streaming
    client = get_client()
    answer_buf: list[str] = []
    try:
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": get_system_prompt()},
                {
                    "role": "user",
                    "content": _build_user_message(req.query, chunks_in_context),
                },
            ],
            temperature=0.2,
            stream=True,
            timeout=settings.llm_timeout_s,
        )
        async for chunk in stream:
            token = chunk.choices[0].delta.content or ""
            if token:
                answer_buf.append(token)
                yield {"event": "token", "data": json.dumps({"text": token})}
    except Exception as e:
        logger.warning("stream_ask: LLM streaming error: %s", e)
        yield {
            "event": "error",
            "data": json.dumps(
                {
                    "code": type(e).__name__,
                    "message": str(e)[:200],
                    "partial_response": "".join(answer_buf),
                }
            ),
        }
        return

    # 6) 환각 검증 + done
    full_answer = "".join(answer_buf)
    hallucinated = _validate_citations(full_answer, len(chunks_in_context))
    yield {
        "event": "done",
        "data": json.dumps(
            {
                "generation_metadata": {
                    "llm_calls": 1,
                    "hallucinated_citations": hallucinated,
                    "context_token_count": context_tokens,
                    "truncated": truncated,
                }
            }
        ),
    }
