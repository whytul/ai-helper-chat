"""W6-2 reranker 모듈·서비스 단위 테스트.

embedding 마커 — bge-reranker-v2-m3 다운로드 + 추론 필요. CI 망분리 시 ``-m 'not embedding'``.
Qdrant 불필요 (singleton·service 만 검증, e2e 는 test_index_search.py 에).
"""

from __future__ import annotations

import pytest

from ai_helper_ai.reranker import bge_reranker_v2_m3 as rr_module
from ai_helper_ai.reranker.bge_reranker_v2_m3 import (
    _load,
    compute_scores,
    get_model_id,
    reset_model_for_test,
)
from ai_helper_ai.services import rerank_service

pytestmark = pytest.mark.embedding


@pytest.fixture(autouse=True)
def _reset_singleton():
    yield
    reset_model_for_test()


def test_load_singleton() -> None:
    """double-checked locking — 두 번 호출 시 같은 인스턴스."""
    m1, t1, d1 = _load()
    m2, t2, d2 = _load()
    assert m1 is m2
    assert t1 is t2
    assert d1 == d2


def test_get_model_id_returns_default() -> None:
    # env override 안 했을 때 기본 모델 id.
    assert get_model_id() == "BAAI/bge-reranker-v2-m3"


def test_compute_scores_empty_returns_empty() -> None:
    # 빈 입력 가드 — 모델 로드 자체 안 함(빠른 path).
    assert compute_scores([]) == []


def test_compute_scores_strong_positive_pair_is_positive_logit() -> None:
    """raw logit sanity — 강한 양성 페어는 양수.

    bge-reranker raw logit 은 양성→양수, 음성→음수 가 일반 경향이지만 페어 강도에 따라
    변동. *충분히 강한* 양성("주문 생성" / "주문을 생성한다") 으로 박아야 flaky 회피.
    """
    scores = compute_scores([("주문 생성", "주문을 생성한다")])
    assert len(scores) == 1
    assert isinstance(scores[0], float)
    assert scores[0] > 0.0, f"강한 양성 페어인데 logit={scores[0]} — 모델/로드 문제 의심"


def test_compute_scores_normalize_returns_unit_interval() -> None:
    """normalize=True 시 sigmoid 통과 → [0, 1]. FlagReranker compute_score(normalize=True) 와 의미 동일."""  # noqa: E501
    scores = compute_scores(
        [("주문 생성", "주문을 생성한다"), ("주문 생성", "고양이 사료")],
        normalize=True,
    )
    assert len(scores) == 2
    assert all(0.0 <= s <= 1.0 for s in scores), scores
    # 강한 양성 > 강한 음성 — 상대 비교도 함께.
    assert scores[0] > scores[1]


async def test_rerank_empty_candidates_returns_empty() -> None:
    scores = await rerank_service.rerank("query", [])
    assert scores == []


async def test_rerank_preserves_input_order_and_ranks_correctly() -> None:
    """입력 순서 보존 + 의미 sanity (강한 양성 > 다른 후보)."""
    candidates = [
        ("a", "주문을 생성하는 메서드"),
        ("b", "사용자 이메일 조회"),
        ("c", "상품 가격 수정 로직"),
    ]
    scores = await rerank_service.rerank("주문 생성", candidates)
    assert len(scores) == 3
    assert all(isinstance(s, float) for s in scores)
    # 첫 후보 점수가 다른 둘보다 명확히 높아야 함 — reranker 가치 sanity.
    assert scores[0] > scores[1]
    assert scores[0] > scores[2]


async def test_rerank_single_candidate_returns_singleton_list() -> None:
    """단일 페어 케이스 — list[float] 보장."""
    scores = await rerank_service.rerank("주문", [("only", "주문을 생성한다")])
    assert isinstance(scores, list)
    assert len(scores) == 1
    assert isinstance(scores[0], float)


def test_load_uses_cpu_fp32_when_no_cuda() -> None:
    """CPU 환경(macOS dev) — 디바이스가 cpu, FP16 미사용 확인."""
    import torch

    if torch.cuda.is_available():
        pytest.skip("CUDA 가용 환경 — CPU 분기 검증 스킵")
    _load()
    assert rr_module._device == torch.device("cpu")
    assert rr_module._use_fp16 is False
