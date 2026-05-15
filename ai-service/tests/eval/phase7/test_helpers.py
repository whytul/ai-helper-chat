"""Phase 7 측정 helper unit test — endpoint 호출 미의존, 외부 자원 미요구.

대상:
- thresholds.py — D90 임계값 dict 구조 검증
- measure_runtime.py — LatencyStats / measure_call / asyncio fixture
- measure_accuracy.py — set-based metric (recall/precision/f1)
"""

from __future__ import annotations

import asyncio

import pytest

from tests.eval.phase7 import measure_accuracy, measure_runtime, thresholds


# ===== thresholds =====


def test_runtime_threshold_keys() -> None:
    """RUNTIME dict 의 모든 key 가 사전 정의됨."""
    expected_keys = {
        "p50_max_s",
        "p95_max_s",
        "p99_max_s",
        "llm_fallback_max_rate",
        "concurrent_10x_p50_multiplier_max",
        "memory_peak_max_mb",
    }
    assert set(thresholds.RUNTIME.keys()) == expected_keys


def test_accuracy_threshold_covers_all_phase456_endpoints() -> None:
    """Phase 4/5/6 의 모든 endpoint 가 ACCURACY dict 에 박힘."""
    expected_endpoints = {
        "search_w6",
        "search_w6_rerank",
        "ask_d9",
        "agent_w7",
        "spec_api_w8",
        "spec_erd_w9",
        "spec_table_w10",
        "spec_crud_matrix_w11",
        "spec_sequence_w12",
        "spec_component_w13",
        "dev_test_gen_w14",
        "dev_impact_w15",
    }
    assert set(thresholds.ACCURACY.keys()) == expected_endpoints


def test_overall_verdict_pass() -> None:
    assert thresholds.overall_verdict(0, 0, 0, 10) == "pass"


def test_overall_verdict_fail_partial() -> None:
    assert thresholds.overall_verdict(1, 1, 0, 10) == "fail_partial"


def test_overall_verdict_fail_total_when_50pct_failed() -> None:
    assert thresholds.overall_verdict(3, 2, 0, 10) == "fail_total"


# ===== measure_runtime =====


def test_compute_latency_stats_empty_returns_zeros() -> None:
    stats = measure_runtime.compute_latency_stats([])
    assert stats.count == 0
    assert stats.p50_s == 0.0


def test_compute_latency_stats_basic_distribution() -> None:
    samples = [
        measure_runtime.LatencySample(elapsed_s=t, success=True)
        for t in [0.1, 0.2, 0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 10.0]
    ]
    stats = measure_runtime.compute_latency_stats(samples)
    assert stats.count == 10
    assert stats.success_count == 10
    # p50 ~ 3.0 (index 5 of sorted), p95 ~ 10.0
    assert 2.0 <= stats.p50_s <= 4.0
    assert stats.p95_s >= 6.0
    assert stats.min_s == 0.1
    assert stats.max_s == 10.0


def test_compute_latency_stats_includes_failures() -> None:
    samples = [
        measure_runtime.LatencySample(elapsed_s=0.5, success=True),
        measure_runtime.LatencySample(elapsed_s=10.0, success=False, error_msg="timeout"),
    ]
    stats = measure_runtime.compute_latency_stats(samples)
    assert stats.success_count == 1
    assert stats.failure_count == 1


@pytest.mark.asyncio
async def test_measure_call_captures_success() -> None:
    async def fast_call():
        await asyncio.sleep(0.01)
        return {"value": 42}

    sample = await measure_runtime.measure_call(
        fast_call, metadata_extractor=lambda r: {"value": r["value"]}
    )
    assert sample.success is True
    assert sample.elapsed_s > 0
    assert sample.metadata["value"] == 42


@pytest.mark.asyncio
async def test_measure_call_captures_failure() -> None:
    async def failing_call():
        raise RuntimeError("boom")

    sample = await measure_runtime.measure_call(failing_call)
    assert sample.success is False
    assert "RuntimeError" in (sample.error_msg or "")


@pytest.mark.asyncio
async def test_measure_serial_runs_n_times() -> None:
    counter = {"n": 0}

    async def call():
        counter["n"] += 1
        return None

    samples = await measure_runtime.measure_serial(call, n=5)
    assert counter["n"] == 5
    assert len(samples) == 5


@pytest.mark.asyncio
async def test_measure_concurrent_runs_in_parallel() -> None:
    """asyncio.gather 로 동시 호출 — 순차 보다 빠름."""

    async def slow_call():
        await asyncio.sleep(0.05)
        return None

    import time

    start = time.perf_counter()
    samples = await measure_runtime.measure_concurrent(slow_call, concurrency=10)
    elapsed = time.perf_counter() - start
    # 동시 10 호출 — 순차였다면 0.5s, 동시면 ~0.05s.
    assert elapsed < 0.3
    assert len(samples) == 10


def test_llm_fallback_rate_bool_metadata() -> None:
    samples = [
        measure_runtime.LatencySample(0.1, True, metadata={"llm_fallback_used": False}),
        measure_runtime.LatencySample(0.1, True, metadata={"llm_fallback_used": True}),
        measure_runtime.LatencySample(0.1, True, metadata={"llm_fallback_used": False}),
        measure_runtime.LatencySample(0.1, True, metadata={"llm_fallback_used": True}),
    ]
    rate = measure_runtime.llm_fallback_rate(samples, "llm_fallback_used")
    assert rate == 0.5


def test_llm_fallback_rate_float_metadata() -> None:
    samples = [
        measure_runtime.LatencySample(0.1, True, metadata={"label_fallback_rate": 0.1}),
        measure_runtime.LatencySample(0.1, True, metadata={"label_fallback_rate": 0.3}),
    ]
    rate = measure_runtime.llm_fallback_rate(samples, "label_fallback_rate")
    assert abs(rate - 0.2) < 0.001


# ===== measure_accuracy =====


def test_set_recall_basic() -> None:
    assert measure_accuracy.set_recall({1, 2, 3}, {1, 2, 3, 4}) == 0.75
    assert measure_accuracy.set_recall(set(), {1}) == 0.0
    assert measure_accuracy.set_recall({1}, set()) == 1.0  # true negative


def test_set_precision_basic() -> None:
    assert measure_accuracy.set_precision({1, 2, 3, 4}, {1, 2, 3}) == 0.75
    assert measure_accuracy.set_precision(set(), {1}) == 1.0  # no false positive


def test_f1_basic() -> None:
    assert measure_accuracy.f1(0.5, 0.5) == 0.5
    assert measure_accuracy.f1(0.0, 0.0) == 0.0
    assert abs(measure_accuracy.f1(0.8, 0.6) - 0.6857) < 0.001


def test_chain_edge_recall_w12_pattern() -> None:
    predicted = [("A", "B"), ("B", "C")]
    expected = [("A", "B"), ("B", "C"), ("C", "D")]
    assert measure_accuracy.chain_edge_recall(predicted, expected) == 2 / 3


def test_component_recall_w13_pattern() -> None:
    predicted = ["User.Controller", "User.Service", "Order.Entity"]
    expected = ["User.Controller", "User.Service", "Order.Entity", "Cart.Entity"]
    assert measure_accuracy.component_recall(predicted, expected) == 0.75


def test_parse_valid_rate_w14_pattern() -> None:
    tests = [{"parse_valid": True}, {"parse_valid": True}, {"parse_valid": False}]
    assert abs(measure_accuracy.parse_valid_rate(tests) - 2 / 3) < 0.001


def test_mockito_setup_correctness_jaccard_average() -> None:
    """각 target 별 Jaccard 평균. 두 set 다 빈 경우 1.0 (perfect)."""
    predicted = [{"A", "B"}, {"X"}, set()]
    expected = [{"A", "B"}, {"X", "Y"}, set()]
    # Jaccard: 1.0 + 0.5 + 1.0 = 2.5 / 3 = 0.833...
    score = measure_accuracy.mockito_setup_correctness(predicted, expected)
    assert abs(score - 2.5 / 3) < 0.001


def test_caller_recall_w15_pattern() -> None:
    predicted = ["UserController.signUp", "OrderService.placeOrder"]
    expected = [
        "UserController.signUp",
        "OrderService.placeOrder",
        "OrderController.create",
    ]
    assert abs(measure_accuracy.caller_recall(predicted, expected) - 2 / 3) < 0.001


def test_crud_accuracy_full_match() -> None:
    """모든 cell 일치 → 1.0."""
    matrix = {
        "User": {"create": ["UserController.createUser"], "read": [], "update": [], "delete": []},
        "Order": {"create": [], "read": ["OrderController.getOrder"], "update": [], "delete": []},
    }
    assert measure_accuracy.crud_accuracy(matrix, matrix) == 1.0


def test_crud_accuracy_partial_match() -> None:
    """8 cell 중 1 개 다름 → 7/8 = 0.875."""
    pred = {
        "User": {"create": ["A"], "read": [], "update": [], "delete": []},
        "Order": {"create": [], "read": ["B"], "update": [], "delete": []},
    }
    exp = {
        "User": {"create": ["A"], "read": [], "update": [], "delete": []},
        "Order": {"create": [], "read": ["DIFFERENT"], "update": [], "delete": []},
    }
    assert abs(measure_accuracy.crud_accuracy(pred, exp) - 7 / 8) < 0.001


def test_evaluate_metric_passes_when_above_threshold() -> None:
    result = measure_accuracy.evaluate_metric("test", 0.9, 0.85)
    assert result.passed is True


def test_evaluate_metric_fails_when_below_threshold() -> None:
    result = measure_accuracy.evaluate_metric("test", 0.7, 0.85)
    assert result.passed is False


def test_summarize_results_includes_failures_only() -> None:
    results = [
        measure_accuracy.MetricResult("a", 0.9, 0.8, True),
        measure_accuracy.MetricResult("b", 0.5, 0.8, False),
        measure_accuracy.MetricResult("c", 0.7, 0.6, True),
    ]
    summary = measure_accuracy.summarize_results(results)
    assert summary["total_metrics"] == 3
    assert summary["passed_count"] == 2
    assert summary["failed_count"] == 1
    assert len(summary["failures"]) == 1
    assert summary["failures"][0]["metric"] == "b"
