"""bge-m3 임베딩 sanity test.

⚠️ 첫 실행 시 모델 다운로드(~2GB) — HuggingFace Hub 접근 필요.
이후 ``~/.cache/huggingface`` 캐시로 재사용.

망분리 환경에선 ``BGE_M3_MODEL_PATH`` env 로 사전 다운로드 디렉토리를 가리킬 것.
"""

from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.embedding import EmbedRequest
from ai_helper_ai.services import embedding_service


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb)


# 첫 모델 로딩이 무거우므로 module-scope 로 모아 한 번만 다운로드.
pytestmark = pytest.mark.embedding


@pytest.mark.asyncio
async def test_embed_returns_dense_and_sparse() -> None:
    res = await embedding_service.embed(EmbedRequest(texts=["사용자 생성 함수"]))

    assert len(res.dense) == 1
    assert len(res.dense[0]) == 1024  # bge-m3 dense 차원
    assert len(res.sparse) == 1
    # sparse 는 token_id → weight, 빈 dict 가 아닐 것 (의미있는 텍스트라면).
    assert len(res.sparse[0]) > 0
    # 키는 int (token_id), 값은 float (weight).
    sample_key = next(iter(res.sparse[0]))
    assert isinstance(sample_key, int)
    assert isinstance(res.sparse[0][sample_key], float)


@pytest.mark.asyncio
async def test_relevant_doc_has_higher_cosine() -> None:
    """의미적으로 관련된 문서가 무관한 문서보다 cosine 이 커야 함."""
    res = await embedding_service.embed(
        EmbedRequest(
            texts=[
                "사용자 생성 함수",  # query
                "public User createUser(UserDto dto) { ... }",  # 관련
                "public List<Order> findOrders() { ... }",  # 무관
            ]
        )
    )

    cos_relevant = _cos(res.dense[0], res.dense[1])
    cos_unrelated = _cos(res.dense[0], res.dense[2])

    assert cos_relevant > cos_unrelated, (
        f"관련 문서 cosine({cos_relevant:.4f}) 이 무관 문서 cosine({cos_unrelated:.4f}) 보다 작음"
    )


def test_endpoint_validates_request_body() -> None:
    client = TestClient(app)
    # texts 빈 배열 → min_length 위반.
    res = client.post("/api/embed", json={"texts": []})
    assert res.status_code == 422


def test_endpoint_returns_dense_sparse() -> None:
    client = TestClient(app)
    res = client.post("/api/embed", json={"texts": ["hello world"]})
    assert res.status_code == 200
    body = res.json()
    assert "dense" in body and "sparse" in body
    assert len(body["dense"]) == 1
    assert len(body["dense"][0]) == 1024
