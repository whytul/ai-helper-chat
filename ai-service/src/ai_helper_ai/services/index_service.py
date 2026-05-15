"""인덱싱 서비스 — 텍스트 batch → bge-m3 embed → Qdrant upsert.

호출 흐름:
1. 컬렉션 spec 검증 (미정의면 ValueError → 400 변환).
2. 텍스트들 한 번에 임베딩 (dense + sparse 동시 추출 — bge-m3 의 강점).
3. PointStruct 생성 — point id = uuid5(자연 키), payload 에 _external_id 박음.
4. ``wait=True`` upsert — 동기 보장 (W6-1B 의 단순함 우선; 비동기/배치는 W6-1D 평가 시).
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from qdrant_client.http.models import PointStruct, SparseVector

from ai_helper_ai.context import get_user_id
from ai_helper_ai.embedding.bge_m3 import count_tokens_batch, get_model_id
from ai_helper_ai.schemas.embedding import EmbedRequest
from ai_helper_ai.schemas.index import IndexRequest, IndexResult
from ai_helper_ai.services import embedding_service
from ai_helper_ai.vectorstore.qdrant import (
    DENSE_VECTOR_NAME,
    EMBEDDING_MODEL_KEY,
    EXTERNAL_ID_KEY,
    INDEXED_AT_KEY,
    INGESTION_USER_KEY,
    MODEL_VERSION_KEY,
    SPARSE_VECTOR_NAME,
    TEXT_KEY,
    TOKEN_COUNT_KEY,
    get_client,
    get_collection_spec,
    to_point_id,
)

# 모델 family 식별자 (qwen3-embedding 등 다른 family 로 교체 시 변경). 정확한 revision 은 _model_version.  # noqa: E501
_EMBEDDING_MODEL_FAMILY = "bge-m3"


async def index(req: IndexRequest) -> IndexResult:
    spec = get_collection_spec(req.collection)
    if spec is None:
        # router 가 400 으로 변환.
        raise ValueError(f"unknown collection: {req.collection!r}")

    texts = [item.text for item in req.items]
    embedded = await embedding_service.embed(EmbedRequest(texts=texts))
    token_counts = await asyncio.to_thread(count_tokens_batch, texts)
    # batch 단위 단일 인덱싱 시각 — 청크별로 ms 단위 차이 안 의미. UTC ISO 8601.
    indexed_at = datetime.now(UTC).isoformat()
    model_version = get_model_id()
    ingestion_user = get_user_id()

    points: list[PointStruct] = []
    for item, dense_vec, sparse_map, token_count in zip(
        req.items, embedded.dense, embedded.sparse, token_counts, strict=True
    ):
        # payload 자동 박힘 — 추적성·표시·필터 메타. 사후 추가 불가한 시점 정보 우선.
        # backend 인프라 필요한 _pipeline_version, _batch_id 는 별 단계.
        payload = dict(item.payload)
        payload[EXTERNAL_ID_KEY] = item.id
        payload[TEXT_KEY] = item.text
        payload[INDEXED_AT_KEY] = indexed_at
        payload[EMBEDDING_MODEL_KEY] = _EMBEDDING_MODEL_FAMILY
        payload[MODEL_VERSION_KEY] = model_version
        payload[TOKEN_COUNT_KEY] = token_count
        payload[INGESTION_USER_KEY] = ingestion_user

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
