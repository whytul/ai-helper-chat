"""W6-2 search_service ``_resolve_n`` 단위 — 모델·Qdrant 미사용 빠른 경로.

resolve_n 의 분기·상한·하한 정상화 로직만 검증. embedding/qdrant 마커 없음.
"""

from __future__ import annotations

import pytest

from ai_helper_ai.services import search_service
from ai_helper_ai.services.search_service import _resolve_n


def test_resolve_n_rerank_off_returns_top_k() -> None:
    assert _resolve_n(rerank=False, rerank_candidates=None, top_k=10) == 10


def test_resolve_n_rerank_off_ignores_candidates_with_warning(caplog) -> None:
    # candidates 값 들어와도 무시 + 로그 경고 — silent OK.
    with caplog.at_level("WARNING"):
        n = _resolve_n(rerank=False, rerank_candidates=50, top_k=10)
    assert n == 10
    assert "ignored" in caplog.text


def test_resolve_n_rerank_on_default_is_4x_top_k() -> None:
    # None → top_k × _PREFETCH_MULTIPLIER (=4). W6-1D baseline 배수와 일치.
    assert _resolve_n(rerank=True, rerank_candidates=None, top_k=10) == 40


def test_resolve_n_rerank_on_explicit_value() -> None:
    assert _resolve_n(rerank=True, rerank_candidates=60, top_k=10) == 60


def test_resolve_n_rerank_on_below_top_k_is_normalized_silently() -> None:
    # 5 < top_k=10 — 무의미한 조합. silent 정상화(클라 실수 아닌 비논리 보정).
    assert _resolve_n(rerank=True, rerank_candidates=5, top_k=10) == 10


def test_resolve_n_rerank_on_above_max_raises(monkeypatch) -> None:
    # 운영 상한 초과 시 silent clamp 아니라 명확한 ValueError — 디버깅 함정 회피.
    monkeypatch.setattr(search_service, "MAX_RERANK_CANDIDATES", 100)
    with pytest.raises(ValueError, match="server max 100"):
        _resolve_n(rerank=True, rerank_candidates=200, top_k=10)
