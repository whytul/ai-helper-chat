"""검색 서비스 — query 임베딩 → Qdrant Query API (RRF prefetch fusion).

흐름:
1. 컬렉션 spec 검증.
2. 쿼리 텍스트 임베딩 — dense + sparse.
3. Query API 의 ``prefetch`` 두 갈래 (dense / sparse) → ``Fusion.RRF`` 로 합산.
   - prefetch limit 은 top_k 의 4 배 (정규 RAG 관행: fusion 후보 풀을 충분히 확보).
4. payload 의 ``_external_id`` 를 hit.id 로 복원, 그 외 메타는 그대로 반환.
"""

from __future__ import annotations

import asyncio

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
from ai_helper_ai.services import embedding_service
from ai_helper_ai.vectorstore.qdrant import (
    DENSE_VECTOR_NAME,
    EXTERNAL_ID_KEY,
    SPARSE_VECTOR_NAME,
    TEXT_KEY,
    get_client,
    get_collection_spec,
)

# prefetch 후보 풀 배수. 너무 작으면 fusion 의미 약해짐, 너무 크면 응답 시간↑.
# bge-m3 + RRF 조합 관행 4 배.
_PREFETCH_MULTIPLIER = 4


async def search(req: SearchRequest) -> SearchResult:
    spec = get_collection_spec(req.collection)
    if spec is None:
        raise ValueError(f"unknown collection: {req.collection!r}")

    embedded = await embedding_service.embed(EmbedRequest(texts=[req.query]))
    dense_vec = embedded.dense[0]
    sparse_map = embedded.sparse[0]

    qfilter = _to_qdrant_filter(req.filter)
    prefetch_limit = req.top_k * _PREFETCH_MULTIPLIER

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
        limit=req.top_k,
        with_payload=True,
    )

    hits: list[SearchHit] = []
    for point in response.points:
        payload = dict(point.payload or {})
        external_id = payload.pop(EXTERNAL_ID_KEY, str(point.id))
        # _text 는 별도 hit.text 필드로 노출 — payload 엔 안 남김(중복 회피).
        # _indexed_at 등 다른 _-prefix 메타는 payload 에 그대로 두어 디버깅 가능.
        text = payload.pop(TEXT_KEY, "")
        hits.append(
            SearchHit(id=external_id, text=text, score=point.score, payload=payload)
        )
    return SearchResult(hits=hits)


def _to_qdrant_filter(conditions: list) -> Filter | None:
    if not conditions:
        return None
    must = [FieldCondition(key=c.key, match=MatchValue(value=c.value)) for c in conditions]
    return Filter(must=must)
