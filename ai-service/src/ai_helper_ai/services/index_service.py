"""인덱싱 서비스 — 텍스트 batch → bge-m3 embed → Qdrant upsert.

호출 흐름:
1. 컬렉션 spec 검증 (미정의면 ValueError → 400 변환).
2. 텍스트들 한 번에 임베딩 (dense + sparse 동시 추출 — bge-m3 의 강점).
3. PointStruct 생성 — point id = uuid5(자연 키), payload 에 _external_id 박음.
4. ``wait=True`` upsert — 동기 보장 (W6-1B 의 단순함 우선; 비동기/배치는 W6-1D 평가 시).
"""

from __future__ import annotations

import asyncio

from qdrant_client.http.models import PointStruct, SparseVector

from ai_helper_ai.schemas.embedding import EmbedRequest
from ai_helper_ai.schemas.index import IndexRequest, IndexResult
from ai_helper_ai.services import embedding_service
from ai_helper_ai.vectorstore.qdrant import (
    DENSE_VECTOR_NAME,
    EXTERNAL_ID_KEY,
    SPARSE_VECTOR_NAME,
    get_client,
    get_collection_spec,
    to_point_id,
)


async def index(req: IndexRequest) -> IndexResult:
    spec = get_collection_spec(req.collection)
    if spec is None:
        # router 가 400 으로 변환.
        raise ValueError(f"unknown collection: {req.collection!r}")

    texts = [item.text for item in req.items]
    embedded = await embedding_service.embed(EmbedRequest(texts=texts))

    points: list[PointStruct] = []
    for item, dense_vec, sparse_map in zip(
        req.items, embedded.dense, embedded.sparse, strict=True
    ):
        # payload 에 _external_id 박음 — 검색 시 원본 자연 키 복원용.
        payload = dict(item.payload)
        payload[EXTERNAL_ID_KEY] = item.id

        vector: dict[str, list[float] | SparseVector] = {DENSE_VECTOR_NAME: dense_vec}
        if spec.sparse:
            indices = list(sparse_map.keys())
            values = [sparse_map[i] for i in indices]
            vector[SPARSE_VECTOR_NAME] = SparseVector(indices=indices, values=values)

        points.append(
            PointStruct(id=to_point_id(item.id), vector=vector, payload=payload)
        )

    client = get_client()
    # qdrant-client 의 upsert 는 sync. event loop 차단 회피용 to_thread.
    await asyncio.to_thread(
        client.upsert, collection_name=req.collection, points=points, wait=True
    )

    return IndexResult(indexed=len(req.items), ids=[item.id for item in req.items])
