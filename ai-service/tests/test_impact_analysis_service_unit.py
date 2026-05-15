"""W15 impact_analysis service 내부 함수 unit — backend·search·LLM 미호출.

검증 영역:
- `compute_impact_confidence` — W11 D45 패턴 답습 휴리스틱 (depth/edge_count/discovered/annotation)
- `_validate_risk_assessments` — enum 강제 / max_length / new caller 차단
- `_extract_class_annotations` — W13 패턴 재사용 (annotation + suffix)
- `_caller_short` / `_fq_to_type` / `_safe_mermaid_id`
"""

from __future__ import annotations

from ai_helper_ai.schemas.impact_analysis import (
    AffectedCaller,
    ImpactRiskAssessment,
)
from ai_helper_ai.services.dev import impact_analysis

# ===== compute_impact_confidence =====


def test_confidence_high_for_direct_controller_caller() -> None:
    """depth=1 + Controller annotation + many edges → confidence ↑."""
    score = impact_analysis.compute_impact_confidence(
        depth=1, edge_count=5, discovered_via="w4_callers", caller_annotation="Controller"
    )
    assert score >= 0.85


def test_confidence_low_for_deep_unknown_caller() -> None:
    """depth=5 + edge=0 + search 발견 + annotation 없음 → confidence ↓."""
    score = impact_analysis.compute_impact_confidence(
        depth=5, edge_count=0, discovered_via="search_code", caller_annotation=None
    )
    assert score <= 0.35


def test_confidence_w4_higher_than_search() -> None:
    """같은 caller 가 w4 vs search 발견 시 w4 가 confidence ↑."""
    base_args = {"depth": 1, "edge_count": 1, "caller_annotation": "Service"}
    w4_score = impact_analysis.compute_impact_confidence(**base_args, discovered_via="w4_callers")
    search_score = impact_analysis.compute_impact_confidence(
        **base_args, discovered_via="search_code"
    )
    assert w4_score > search_score


def test_confidence_clamped_to_unit_interval() -> None:
    """가중합이 0~1 밖으로 나가지 않음."""
    score = impact_analysis.compute_impact_confidence(
        depth=100, edge_count=-5, discovered_via="w4_callers", caller_annotation="Controller"
    )
    assert 0.0 <= score <= 1.0


# ===== _validate_risk_assessments =====


def _make_callers() -> list[AffectedCaller]:
    return [
        AffectedCaller(
            caller_fq_id="com.example.user.UserController.createUser",
            caller_short="UserController",
            depth=1,
            edge_count=1,
            discovered_via="w4_callers",
            impact=ImpactRiskAssessment(risk_level="medium", rationale="", confidence=0.0),
        ),
        AffectedCaller(
            caller_fq_id="com.example.order.OrderService.createOrder",
            caller_short="OrderService",
            depth=2,
            edge_count=1,
            discovered_via="w4_callers",
            impact=ImpactRiskAssessment(risk_level="medium", rationale="", confidence=0.0),
        ),
    ]


def test_validate_accepts_valid_enum_levels() -> None:
    callers = _make_callers()
    raw = [
        {
            "caller_fq_id": "com.example.user.UserController.createUser",
            "risk_level": "high",
            "rationale": "REST endpoint",
        },  # noqa: E501
        {
            "caller_fq_id": "com.example.order.OrderService.createOrder",
            "risk_level": "medium",
            "rationale": "cross-domain",
        },  # noqa: E501
    ]
    result, fallback = impact_analysis._validate_risk_assessments(callers, raw)
    assert fallback == 0
    assert result["com.example.user.UserController.createUser"][0] == "high"
    assert result["com.example.order.OrderService.createOrder"][0] == "medium"


def test_validate_rejects_invalid_enum() -> None:
    callers = _make_callers()
    raw = [
        {
            "caller_fq_id": "com.example.user.UserController.createUser",
            "risk_level": "critical",
            "rationale": "...",
        },  # noqa: E501
    ]
    result, fallback = impact_analysis._validate_risk_assessments(callers, raw)
    assert fallback == 1
    assert result == {}


def test_validate_rejects_unknown_caller() -> None:
    callers = _make_callers()
    raw = [{"caller_fq_id": "com.unknown.X.method", "risk_level": "high", "rationale": "..."}]
    result, fallback = impact_analysis._validate_risk_assessments(callers, raw)
    assert fallback == 1
    assert result == {}


def test_validate_truncates_long_rationale() -> None:
    callers = _make_callers()
    long_text = "가" * 200
    raw = [
        {
            "caller_fq_id": "com.example.user.UserController.createUser",
            "risk_level": "high",
            "rationale": long_text,
        }
    ]
    result, _ = impact_analysis._validate_risk_assessments(callers, raw)
    assert len(result["com.example.user.UserController.createUser"][1]) <= 80


def test_validate_normalizes_case() -> None:
    """LLM 이 'HIGH' / 'High' 대신 'high' 로 normalize."""
    callers = _make_callers()
    raw = [
        {
            "caller_fq_id": "com.example.user.UserController.createUser",
            "risk_level": "HIGH",
            "rationale": "x",
        },  # noqa: E501
    ]
    result, fallback = impact_analysis._validate_risk_assessments(callers, raw)
    assert fallback == 0
    assert result["com.example.user.UserController.createUser"][0] == "high"


# ===== _extract_class_annotations (W13 패턴 재사용) =====


_CONTROLLER_SRC = """
package com.example.user;

@RestController
public class UserController {}
"""

_SERVICE_SRC = """
package com.example.user;

public class UserService {}
"""


def test_extract_annotation_picks_up_rest_controller() -> None:
    sources = [_CONTROLLER_SRC]
    ann = impact_analysis._extract_class_annotations(sources, "com.example.user.UserController")
    assert ann == "Controller"


def test_extract_annotation_falls_back_to_suffix() -> None:
    """annotation 없는 class — 클래스명 suffix 휴리스틱."""
    sources = [_SERVICE_SRC]
    ann = impact_analysis._extract_class_annotations(sources, "com.example.user.UserService")
    assert ann == "Service"


def test_extract_annotation_returns_none_when_missing() -> None:
    sources = [_CONTROLLER_SRC]
    ann = impact_analysis._extract_class_annotations(sources, "com.example.unknown.X")
    assert ann is None


# ===== _caller_short / _fq_to_type / _safe_mermaid_id =====


def test_caller_short_returns_type_name() -> None:
    assert (
        impact_analysis._caller_short("com.example.user.UserController.createUser")
        == "UserController"
    )


def test_fq_to_type_strips_method() -> None:
    assert (
        impact_analysis._fq_to_type("com.example.user.UserService.findByEmail")
        == "com.example.user.UserService"
    )


def test_safe_mermaid_id_replaces_dots() -> None:
    assert (
        impact_analysis._safe_mermaid_id("com.example.user.UserService.findByEmail")
        == "com_example_user_UserService_findByEmail"
    )
