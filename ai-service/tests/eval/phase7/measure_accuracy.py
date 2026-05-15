"""Phase 7 — 정확성 metric 계산 helper.

각 endpoint 의 응답 → 정답 set 매칭. 자동 계산 (정형 truth 기반) 위주, 정성 평가는
Phase 2 부채 (별 sample 정성).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class MetricResult:
    """단일 metric 측정 결과 + threshold 매칭."""

    metric_name: str
    measured_value: float
    threshold_min: float
    passed: bool


# ===== 일반 set-based metric =====


def set_recall(predicted: set[Any], expected: set[Any]) -> float:
    """|expected ∩ predicted| / |expected|. expected 가 빈 set 이면 1.0 (true negative)."""
    if not expected:
        return 1.0
    return len(expected & predicted) / len(expected)


def set_precision(predicted: set[Any], expected: set[Any]) -> float:
    """|expected ∩ predicted| / |predicted|. predicted 가 빈 set 이면 1.0 (no false positive)."""
    if not predicted:
        return 1.0
    return len(expected & predicted) / len(predicted)


def f1(precision: float, recall: float) -> float:
    """2 × P × R / (P + R)."""
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


# ===== W12 chain edge =====


def chain_edge_recall(
    predicted_edges: list[tuple[str, str]], expected_edges: list[tuple[str, str]]
) -> float:
    """W12 chain_edge_recall — (from, to) 쌍 set 비교."""
    return set_recall(set(predicted_edges), set(expected_edges))


def chain_edge_precision(
    predicted_edges: list[tuple[str, str]], expected_edges: list[tuple[str, str]]
) -> float:
    return set_precision(set(predicted_edges), set(expected_edges))


# ===== W13 component =====


def component_recall(predicted_ids: list[str], expected_ids: list[str]) -> float:
    """W13 component_recall — component id set 비교."""
    return set_recall(set(predicted_ids), set(expected_ids))


def dependency_edge_recall(
    predicted_edges: list[tuple[str, str]], expected_edges: list[tuple[str, str]]
) -> float:
    return set_recall(set(predicted_edges), set(expected_edges))


# ===== W14 test generation =====


def parse_valid_rate(generated_tests: list[dict[str, Any]]) -> float:
    """W14 — generated_test.parse_valid 누적 비율."""
    if not generated_tests:
        return 0.0
    valid = sum(1 for t in generated_tests if t.get("parse_valid", False))
    return valid / len(generated_tests)


def mockito_setup_correctness(
    predicted_mocks: list[set[str]], expected_mocks: list[set[str]]
) -> float:
    """W14 — 각 target method 별 expected mock set 과의 평균 Jaccard 일치율.

    Jaccard = |predicted ∩ expected| / |predicted ∪ expected|. 두 set 다 빈 경우 1.0.
    """
    if len(predicted_mocks) != len(expected_mocks) or not predicted_mocks:
        return 0.0
    scores = []
    for p, e in zip(predicted_mocks, expected_mocks, strict=True):
        union = p | e
        if not union:
            scores.append(1.0)  # 둘 다 빈 set — perfect match
            continue
        scores.append(len(p & e) / len(union))
    return sum(scores) / len(scores)


# ===== W15 impact analysis =====


def caller_recall(predicted_callers: list[str], expected_callers: list[str]) -> float:
    return set_recall(set(predicted_callers), set(expected_callers))


def caller_precision(predicted_callers: list[str], expected_callers: list[str]) -> float:
    return set_precision(set(predicted_callers), set(expected_callers))


# ===== W11 CRUD matrix =====


def crud_accuracy(
    predicted_matrix: dict[str, dict[str, list[str]]],
    expected_matrix: dict[str, dict[str, list[str]]],
) -> float:
    """W11 — entity × CRUD cell 별 method set 일치율.

    각 cell 별 set match (정확 일치 = 1.0, 다르면 0.0). 빈 cell 도 일치 검증.
    """
    cells_total = 0
    cells_match = 0
    all_entities = set(predicted_matrix.keys()) | set(expected_matrix.keys())
    operations = ("create", "read", "update", "delete")

    for entity in all_entities:
        for op in operations:
            pred = set(predicted_matrix.get(entity, {}).get(op, []))
            exp = set(expected_matrix.get(entity, {}).get(op, []))
            cells_total += 1
            if pred == exp:
                cells_match += 1

    if cells_total == 0:
        return 0.0
    return cells_match / cells_total


# ===== Threshold 매칭 =====


def evaluate_metric(
    metric_name: str, measured_value: float, threshold_min: float
) -> MetricResult:
    """단일 metric 측정값 → threshold 매칭."""
    return MetricResult(
        metric_name=metric_name,
        measured_value=measured_value,
        threshold_min=threshold_min,
        passed=measured_value >= threshold_min,
    )


def summarize_results(results: list[MetricResult]) -> dict[str, Any]:
    """전체 결과 요약."""
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    return {
        "total_metrics": total,
        "passed_count": passed,
        "failed_count": total - passed,
        "pass_rate": passed / total if total else 0.0,
        "failures": [
            {
                "metric": r.metric_name,
                "measured": r.measured_value,
                "threshold": r.threshold_min,
            }
            for r in results
            if not r.passed
        ],
    }
