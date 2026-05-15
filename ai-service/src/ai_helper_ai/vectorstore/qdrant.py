"""Qdrant 클라이언트 + 컬렉션 startup ensure.

설계 결정 (W6-1B, 메모리 D5):
- 클라이언트 싱글톤 lazy. env 기반 (QDRANT_HOST/PORT/GRPC_PORT/USE_GRPC/API_KEY).
- 컬렉션은 startup 시 코드의 COLLECTIONS spec 으로 ensure (Flyway 패턴).
  endpoint 는 미정의 컬렉션이면 400. 자동 ensure 안 함 → 고스트 컬렉션·spec drift 차단.
- spec drift(차원/distance/sparse 유무 변화) 검출 시 startup fail — 운영자가 의도적으로
  drop+재인덱싱 절차를 결정해야 함. 기존 컬렉션을 함부로 갈아엎지 않음.

point id 정책 (W6-1B):
- 외부 id(str, 자연 키) → uuid5(NAMESPACE) 결정적 변환. 같은 자연 키 = 같은 uuid → upsert 멱등.
- payload 에 ``_external_id`` 자동 박아 검색 결과에서 원본 자연 키 식별 가능.
"""

from __future__ import annotations

import logging
import threading
import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    SparseVectorParams,
    VectorParams,
)

from ai_helper_ai.config import COLLECTIONS, CollectionSpec, settings

logger = logging.getLogger(__name__)

# 자연 키 → point uuid 변환용 namespace. 한 번 정해서 고정 (변경 시 모든 id 가 바뀌어
# 전체 재인덱싱 필요). 임의의 UUIDv4 한 번 뽑은 값.
NAMESPACE_UUID = uuid.UUID("6f1c7e3d-4a2b-4d8e-9f0c-1234567890ab")

_DENSE_VECTOR_NAME = "dense"
_SPARSE_VECTOR_NAME = "sparse"
_EXTERNAL_ID_KEY = "_external_id"
# 인덱싱 시 자동 박힘 — 검색 hit 의 별도 필드로 노출(LLM 컨텍스트용 본문).
_TEXT_KEY = "_text"
# 인덱싱 시각 (UTC ISO 8601). 청크 디버깅·TTL 식별용. payload 에 그대로 남김.
_INDEXED_AT_KEY = "_indexed_at"
# 모델 family ("bge-m3"). family 교체(예: → qwen3-embedding) 시 마이그레이션 추적.
_EMBEDDING_MODEL_KEY = "_embedding_model"
# 정확한 모델 id/path ("BAAI/bge-m3" 또는 BGE_M3_MODEL_PATH 값). 같은 family 내 revision 변경 추적.
_MODEL_VERSION_KEY = "_model_version"
# 청크 본문의 토큰 수 (bge-m3 tokenizer 기준). LLM 컨텍스트 budget·청크 size 분포 분석.
_TOKEN_COUNT_KEY = "_token_count"
# 인덱싱 trigger 한 사용자 (X-User-Id 헤더, 없으면 dev). 운영 audit 용. 청크 owner 아님 — 행위 추적.
_INGESTION_USER_KEY = "_ingestion_user"

_lock = threading.Lock()
_client: QdrantClient | None = None


def get_client() -> QdrantClient:
    """싱글톤 lazy. 첫 호출 시 connection 시도(connect 자체는 lazy 일 수 있음)."""
    global _client
    if _client is not None:
        return _client
    with _lock:
        if _client is not None:
            return _client
        _client = _build_client()
        return _client


def _build_client() -> QdrantClient:
    if settings.qdrant_use_grpc:
        return QdrantClient(
            host=settings.qdrant_host,
            grpc_port=settings.qdrant_grpc_port,
            prefer_grpc=True,
            api_key=settings.qdrant_api_key,
        )
    return QdrantClient(
        host=settings.qdrant_host,
        port=settings.qdrant_port,
        api_key=settings.qdrant_api_key,
    )


def reset_client_for_test() -> None:
    """테스트 격리용 — 운영 코드는 호출 금지."""
    global _client
    with _lock:
        if _client is not None:
            try:  # noqa: SIM105
                _client.close()
            except Exception:  # noqa: BLE001 — close 실패는 reset 흐름에서 무시.
                pass
        _client = None


def get_collection_spec(name: str) -> CollectionSpec | None:
    """endpoint 입력 검증용 — 미정의 컬렉션이면 None 반환."""
    for spec in COLLECTIONS:
        if spec.name == name:
            return spec
    return None


def ensure_collections() -> None:
    """COLLECTIONS spec 으로 컬렉션 ensure. drift 시 raise.

    호출 시점: ai-service startup (lifespan). 테스트에서 직접 호출도 OK.
    """
    client = get_client()
    existing = {c.name for c in client.get_collections().collections}
    for spec in COLLECTIONS:
        if spec.name in existing:
            _verify_spec(client, spec)
        else:
            _create_collection(client, spec)
            logger.info("qdrant: created collection %s (dim=%d)", spec.name, spec.dense_dim)


def _create_collection(client: QdrantClient, spec: CollectionSpec) -> None:
    distance = _distance_enum(spec.distance)
    vectors_config: dict[str, VectorParams] = {
        _DENSE_VECTOR_NAME: VectorParams(size=spec.dense_dim, distance=distance),
    }
    sparse_vectors_config: dict[str, SparseVectorParams] | None = None
    if spec.sparse:
        sparse_vectors_config = {_SPARSE_VECTOR_NAME: SparseVectorParams()}
    client.create_collection(
        collection_name=spec.name,
        vectors_config=vectors_config,
        sparse_vectors_config=sparse_vectors_config,
    )


def _verify_spec(client: QdrantClient, spec: CollectionSpec) -> None:
    """기존 컬렉션 spec 과 코드 spec 비교. drift 면 raise (운영 보호).

    검사 항목: dense 차원, distance, sparse 유무. payload 인덱스·HNSW 튜닝 등 운영 파라미터는 미검사.
    """  # noqa: E501
    info = client.get_collection(spec.name)
    actual_vectors: Any = info.config.params.vectors
    actual_dense = (
        actual_vectors.get(_DENSE_VECTOR_NAME) if isinstance(actual_vectors, dict) else None
    )
    if actual_dense is None:
        raise RuntimeError(
            f"qdrant collection {spec.name!r}: missing named vector {_DENSE_VECTOR_NAME!r}"
        )
    if actual_dense.size != spec.dense_dim:
        raise RuntimeError(
            f"qdrant collection {spec.name!r}: dense_dim drift "
            f"(actual={actual_dense.size}, spec={spec.dense_dim}) — "
            "재인덱싱 필요 (drop + recreate)"
        )
    expected_distance = _distance_enum(spec.distance)
    if actual_dense.distance != expected_distance:
        raise RuntimeError(
            f"qdrant collection {spec.name!r}: distance drift "
            f"(actual={actual_dense.distance}, spec={expected_distance})"
        )
    actual_sparse_cfg = info.config.params.sparse_vectors
    has_sparse = bool(actual_sparse_cfg) and _SPARSE_VECTOR_NAME in actual_sparse_cfg
    if has_sparse != spec.sparse:
        raise RuntimeError(
            f"qdrant collection {spec.name!r}: sparse presence drift "
            f"(actual={has_sparse}, spec={spec.sparse})"
        )


def _distance_enum(name: str) -> Distance:
    try:
        return Distance(name)  # qdrant_client.Distance(value="Cosine") 식 매칭.
    except ValueError as e:
        raise ValueError(f"unsupported distance: {name!r}") from e


def to_point_id(external_id: str) -> str:
    """외부 자연 키 → deterministic uuid5. 같은 키 = 같은 uuid → upsert 멱등."""
    return str(uuid.uuid5(NAMESPACE_UUID, external_id))


# 호출 측에서 vector name·payload key 를 일관되게 쓸 수 있도록 export.
DENSE_VECTOR_NAME = _DENSE_VECTOR_NAME
SPARSE_VECTOR_NAME = _SPARSE_VECTOR_NAME
EXTERNAL_ID_KEY = _EXTERNAL_ID_KEY
TEXT_KEY = _TEXT_KEY
INDEXED_AT_KEY = _INDEXED_AT_KEY
EMBEDDING_MODEL_KEY = _EMBEDDING_MODEL_KEY
MODEL_VERSION_KEY = _MODEL_VERSION_KEY
TOKEN_COUNT_KEY = _TOKEN_COUNT_KEY
INGESTION_USER_KEY = _INGESTION_USER_KEY
