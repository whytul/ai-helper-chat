"""검색 서비스 — query 임베딩 → Qdrant Query API (RRF prefetch fusion) + 선택적 rerank.

흐름:
1. 컬렉션 spec 검증.
2. ``N`` 계산 — rerank on: ``rerank_candidates`` (default ``top_k×4``), off: ``top_k``.
3. 쿼리 텍스트 임베딩 — dense + sparse.
4. Query API 의 ``prefetch`` 두 갈래 (dense / sparse) → ``Fusion.RRF`` 로 합산.
   - prefetch limit = ``N × 4`` (변경 금지선 — 아래 _PREFETCH_MULTIPLIER 주석 참조).
   - query_points limit = ``N`` (rerank on 일 때 reranker 입력 풀 사이즈와 동일).
5. rerank on 이면 후보 ``N`` 개를 bge-reranker-v2-m3 통과 → reranker score 로 재정렬 후 top_k 절단.
   rerank off 면 ``N == top_k`` 이라 5 단계 자체 스킵.
6. payload 의 ``_external_id`` 를 hit.id 로 복원. RRF score 는 ``retrieval_score`` 로 보존.

상세 디자인 / 결정 근거: docs/eval/W6-2_design.md
"""

from __future__ import annotations

import asyncio
import logging
import os

from qdrant_client.http.models import (
    FieldCondition,
    Filter,
    FusionQuery,
    MatchValue,
    Prefetch,
    SparseVector,
)
from qdrant_client.http.models import Fusion as FusionEnum

from ai_helper_ai.schemas.embedding import EmbedRequest
from ai_helper_ai.schemas.search import SearchHit, SearchRequest, SearchResult
from ai_helper_ai.services import embedding_service, rerank_service
from ai_helper_ai.vectorstore.qdrant import (
    DENSE_VECTOR_NAME,
    EXTERNAL_ID_KEY,
    SPARSE_VECTOR_NAME,
    TEXT_KEY,
    get_client,
    get_collection_spec,
)

logger = logging.getLogger(__name__)

# === 변경 금지선 ===
# prefetch 후보 풀 배수. fusion 풀 ≫ fusion output 이어야 RRF 의 본질(dense·sparse 상호 보완) 산다.
# 풀 = output 이면 두 list 합집합 정렬 수준으로 약화. ×4 는 W6-1D baseline 의 배수와 일치 —
# rerank on 경로도 동일 압축비 유지해 A/B 공정성 보존(reranker 효과를 fusion 풀 차이가 오염 X).
# 변경 시 docs/eval/W6-2_design.md §3 참조 후 baseline 재측정 필요.
_PREFETCH_MULTIPLIER = 4

# 운영 상한 — 환경(CPU/GPU)별 정책. CPU FP16 기준 ~30초 응답 가드.
# pydantic ge=1 은 절대선(음수/0)만 거부. 환경별 상한은 여기서 env-driven.
# GPU 도입 시 env 로 500~1000 상향 검토 (운영 default 후속 결정 — D10).
MAX_RERANK_CANDIDATES = int(os.getenv("MAX_RERANK_CANDIDATES", "200"))


def _resolve_n(rerank: bool, rerank_candidates: int | None, top_k: int) -> int:
    """후보 풀 크기 ``N`` 정상화.

    - rerank off: ``N = top_k`` (W6-1 경로 — baseline 식 일치).
    - rerank on:  ``N = rerank_candidates`` (None → ``top_k × _PREFETCH_MULTIPLIER``).

    초과 시 ``ValueError`` raise — silent clamp 회피(디버깅 함정). router 가 400 으로 변환.
    하한 ``max(N, top_k)`` 는 silent 정상화 — 무의미한 값 조합 보정(클라 실수 아님).
    """
    if not rerank:
        if rerank_candidates is not None:
            # rerank off 인데 candidates 가 들어옴 — 무시되니 사용자에게 알림(에러 X).
            logger.warning(
                "rerank_candidates=%d ignored — rerank=False", rerank_candidates
            )
        return top_k

    n = rerank_candidates if rerank_candidates is not None else top_k * _PREFETCH_MULTIPLIER
    if n > MAX_RERANK_CANDIDATES:
        raise ValueError(
            f"rerank_candidates={n} > server max {MAX_RERANK_CANDIDATES}"
        )
    return max(n, top_k)


async def search(req: SearchRequest) -> SearchResult:
    spec = get_collection_spec(req.collection)
    if spec is None:
        raise ValueError(f"unknown collection: {req.collection!r}")

    n = _resolve_n(req.rerank, req.rerank_candidates, req.top_k)
    prefetch_limit = n * _PREFETCH_MULTIPLIER

    embedded = await embedding_service.embed(EmbedRequest(texts=[req.query]))
    dense_vec = embedded.dense[0]
    sparse_map = embedded.sparse[0]

    qfilter = _to_qdrant_filter(req.filter)

    prefetch: list[Prefetch] = [
        Prefetch(
            query=dense_vec,
            using=DENSE_VECTOR_NAME,
            limit=prefetch_limit,
            filter=qfilter,
        ),
    ]
    if spec.sparse and sparse_map:
        indices = list(sparse_map.keys())
        values = [sparse_map[i] for i in indices]
        prefetch.append(
            Prefetch(
                query=SparseVector(indices=indices, values=values),
                using=SPARSE_VECTOR_NAME,
                limit=prefetch_limit,
                filter=qfilter,
            )
        )

    client = get_client()
    # query_points 는 sync (qdrant-client). event loop 차단 회피.
    response = await asyncio.to_thread(
        client.query_points,
        collection_name=req.collection,
        prefetch=prefetch,
        query=FusionQuery(fusion=FusionEnum.RRF),
        limit=n,
        with_payload=True,
    )

    # 후보 정규화 — (external_id, text, retrieval_score, payload) 튜플.
    candidates: list[tuple[str, str, float, dict]] = []
    for point in response.points:
        payload = dict(point.payload or {})
        external_id = payload.pop(EXTERNAL_ID_KEY, str(point.id))
        text = payload.pop(TEXT_KEY, "")
        candidates.append((external_id, text, point.score, payload))

    if req.rerank and candidates:
        # reranker 통과 — score 재계산, retrieval_score 보존.
        pairs = [(cid, ctext) for cid, ctext, _, _ in candidates]
        rerank_scores = await rerank_service.rerank(req.query, pairs)
        ranked = [
            (cid, ctext, rerank_scores[i], retrieval_score, payload)
            for i, (cid, ctext, retrieval_score, payload) in enumerate(candidates)
        ]
        # rerank score 내림차순 정렬 + top_k 절단.
        ranked.sort(key=lambda x: x[2], reverse=True)
        ranked = ranked[: req.top_k]
        hits = [
            SearchHit(
                id=cid, text=ctext, score=rscore, retrieval_score=retr, payload=payload
            )
            for cid, ctext, rscore, retr, payload in ranked
        ]
    else:
        # rerank off — RRF score 가 그대로 hit.score. retrieval_score=None.
        hits = [
            SearchHit(id=cid, text=ctext, score=rscore, retrieval_score=None, payload=payload)
            for cid, ctext, rscore, payload in candidates
        ]

    return SearchResult(hits=hits)


def _to_qdrant_filter(conditions: list) -> Filter | None:
    if not conditions:
        return None
    must = [FieldCondition(key=c.key, match=MatchValue(value=c.value)) for c in conditions]
    return Filter(must=must)
