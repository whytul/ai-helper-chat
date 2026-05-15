"""Phase 7 운영 검증 마일스톤 — D90 임계값 사전 정의 (cherry-picking 방지).

docs/eval/phase7_milestone_design.md §4 박힌 값. 측정 후 임계값 변경 X — 실패 시
fail-fast + 후속 부채 (코드 변경 또는 임계값 재검토는 별 design 사이클).
"""

from __future__ import annotations

from typing import Final, TypedDict


class RuntimeThreshold(TypedDict):
    """모든 endpoint 공통 운영 metric."""

    p50_max_s: float
    p95_max_s: float
    p99_max_s: float
    llm_fallback_max_rate: float
    concurrent_10x_p50_multiplier_max: float  # 10x 동시 시 p50 증가율 한도
    memory_peak_max_mb: float


class AccuracyThreshold(TypedDict):
    """endpoint 별 정확성 metric. 미정의 metric 은 무시 (Phase 2 부채)."""

    metric_name: str  # 예: "Recall@10", "chain_edge_recall"
    min_value: float


# === D90 — 운영 metric (모든 endpoint 공통) ===

RUNTIME: Final[RuntimeThreshold] = {
    "p50_max_s": 3.0,
    "p95_max_s": 10.0,
    "p99_max_s": 30.0,
    "llm_fallback_max_rate": 0.10,
    "concurrent_10x_p50_multiplier_max": 2.0,
    "memory_peak_max_mb": 4096.0,
}


# === D90 — Endpoint 별 정확성 metric ===
#
# 각 endpoint key = 측정 시 사용. 없는 endpoint 는 운영 metric 만 측정.

ACCURACY: Final[dict[str, list[AccuracyThreshold]]] = {
    "search_w6": [
        {"metric_name": "Recall@10", "min_value": 0.85},
        {"metric_name": "nDCG@10", "min_value": 0.75},
    ],
    "search_w6_rerank": [
        {"metric_name": "delta_Recall@10", "min_value": 0.02},
    ],
    "ask_d9": [
        {"metric_name": "citation_validity", "min_value": 0.9},
        # hallucinated_citations < 5% (반전 — measure_accuracy 가 1.0 - rate 매칭)
        {"metric_name": "non_hallucinated_rate", "min_value": 0.95},
    ],
    "agent_w7": [
        {"metric_name": "multi_hop_recall", "min_value": 0.7},
        {"metric_name": "stopped_completed_rate", "min_value": 0.8},
    ],
    "spec_api_w8": [
        {"metric_name": "endpoint_coverage", "min_value": 0.95},
    ],
    "spec_erd_w9": [
        {"metric_name": "relationship_recall", "min_value": 0.9},
    ],
    "spec_table_w10": [
        {"metric_name": "column_recall", "min_value": 0.95},
    ],
    "spec_crud_matrix_w11": [
        {"metric_name": "crud_accuracy", "min_value": 0.85},
        {"metric_name": "matrix_recall_strict", "min_value": 0.75},
    ],
    "spec_sequence_w12": [
        {"metric_name": "chain_edge_recall", "min_value": 0.8},
        {"metric_name": "chain_edge_precision", "min_value": 0.7},
    ],
    "spec_component_w13": [
        {"metric_name": "component_recall", "min_value": 0.85},
        {"metric_name": "dependency_edge_recall", "min_value": 0.7},
    ],
    "dev_test_gen_w14": [
        {"metric_name": "parse_valid_rate", "min_value": 0.8},
        {"metric_name": "mockito_setup_correctness", "min_value": 0.85},
    ],
    "dev_impact_w15": [
        {"metric_name": "caller_recall", "min_value": 0.9},
        {"metric_name": "caller_precision", "min_value": 0.85},
    ],
}


# === D90 — num_ctx 충분성 ===

NUM_CTX: Final[dict[str, float]] = {
    "p95_context_tokens_max": 16000.0,  # 운영 Modelfile gemma4-e4b-16k 권장
    "token_budget_stopped_max_rate": 0.05,
}


# === 합격/실패 정의 ===


def overall_verdict(
    failed_runtime: int,
    failed_accuracy: int,
    failed_num_ctx: int,
    total_metrics: int,
) -> str:
    """phase7_milestone_design.md §4.

    - 합격: 모든 임계값 통과 → W16 진입 그대로
    - 부분 실패: 1~3개 실패 → 해당 영역 부채 + W16 진입 (다른 영역)
    - 전체 실패: 50%+ 실패 → 마일스톤 재실행, 임계값 재검토 X (코드 변경 우선)
    """
    failed_total = failed_runtime + failed_accuracy + failed_num_ctx
    if failed_total == 0:
        return "pass"
    if total_metrics == 0:
        return "no_data"
    if failed_total / total_metrics >= 0.5:
        return "fail_total"
    if failed_total <= 3:
        return "fail_partial"
    return "fail_significant"
