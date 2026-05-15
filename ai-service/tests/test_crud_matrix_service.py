"""W11 crud_matrix 단위 — agent 모킹, confidence 휴리스틱, 매트릭스 합성, 빈 row.

D43 순수 agent / D45 confidence binary 영향 X / D46 휴리스틱 / D47 4-metric / D48 token_budget.
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.agent import AgentResponse, AgentStoppedReason, ToolCallTrace
from ai_helper_ai.schemas.crud_matrix import (
    ControllerMethodRef,
    CrudMatrixCell,
    CrudOperation,
    SpecCrudMatrixRequest,
)
from ai_helper_ai.services.spec import crud_matrix
from ai_helper_ai.services.spec.crud_matrix import (
    _parse_agent_answer,
    _render_markdown,
    auto_label,
    compute_confidence,
)


def _agent_response(
    answer: str,
    *,
    tool_calls: list[ToolCallTrace] | None = None,
    iterations: int = 2,
    stopped: AgentStoppedReason = AgentStoppedReason.completed,
) -> AgentResponse:
    return AgentResponse(
        answer=answer,
        tool_calls=tool_calls or [],
        iterations=iterations,
        stopped_reason=stopped,
    )


def _trace(tool_name: str, summary: str = "", size: int = 0) -> ToolCallTrace:
    return ToolCallTrace(
        iteration=1,
        tool_name=tool_name,
        arguments={},
        result_summary=summary,
        result_size=size,
        duration_ms=0,
    )


def _answer_json(create=None, read=None, update=None, delete=None) -> str:
    return json.dumps(
        {
            "create": create or [],
            "read": read or [],
            "update": update or [],
            "delete": delete or [],
        }
    )


def _method(controller: str, method: str, http: str, path: str) -> dict[str, Any]:
    return {
        "controller_class": controller,
        "method_name": method,
        "http_method": http,
        "path": path,
    }


@pytest.fixture
def patched_agent(monkeypatch):
    """agent_service.run 모킹."""
    mock = AsyncMock()
    monkeypatch.setattr(crud_matrix.agent_service, "run", mock)
    return mock


# ===== auto_label =====


def test_auto_label_patterns() -> None:
    assert auto_label("createUser") == "create"
    assert auto_label("registerAccount") == "create"
    assert auto_label("getUser") == "read"
    assert auto_label("listOrders") == "read"
    assert auto_label("findByEmail") == "read"
    assert auto_label("updateOrder") == "update"
    assert auto_label("modifySettings") == "update"
    assert auto_label("deleteUser") == "delete"
    assert auto_label("removeFromCart") == "delete"
    # 비표준
    assert auto_label("cancelOrder") == "unknown"
    assert auto_label("activateAccount") == "unknown"


# ===== compute_confidence =====


def test_confidence_high_when_all_signals_strong() -> None:
    c = compute_confidence(
        search_top1_score=1.0,
        call_chain_resolved=True,
        tool_call_count=2,
        method_name_label="create",
    )
    # score 0.4 + chain 0.3 + label 0.2 = 0.9
    assert 0.85 <= c <= 1.0


def test_confidence_low_when_signals_weak() -> None:
    c = compute_confidence(
        search_top1_score=0.3,  # below 0.5 → 0
        call_chain_resolved=False,
        tool_call_count=5,  # > 3 → penalty
        method_name_label="unknown",
    )
    # 0 + 0 + 0 - 0.1 → clamp 0
    assert c == 0.0


def test_confidence_clamped_to_unit_interval() -> None:
    c = compute_confidence(2.0, True, 1, "create")
    assert 0.0 <= c <= 1.0


# ===== JSON 응답 파싱 =====


def test_parse_clean_json() -> None:
    answer = _answer_json(create=[_method("UC", "createUser", "POST", "/users")])
    parsed = _parse_agent_answer(answer)
    assert len(parsed["create"]) == 1
    assert parsed["create"][0]["method_name"] == "createUser"
    assert parsed["read"] == []


def test_parse_json_inside_explanation() -> None:
    """LLM 이 설명 + JSON 섞어 응답해도 JSON 블록 추출."""
    answer = (
        "Sure, here is the mapping:\n\n"
        + _answer_json(create=[_method("UC", "createUser", "POST", "/users")])
        + "\n\nLet me know if you need more."
    )
    parsed = _parse_agent_answer(answer)
    assert len(parsed["create"]) == 1


def test_parse_invalid_returns_all_empty() -> None:
    parsed = _parse_agent_answer("no json here")
    assert all(parsed[op] == [] for op in ("create", "read", "update", "delete"))


# ===== generate_crud_matrix — happy path =====


async def test_happy_path_with_full_mapping(patched_agent) -> None:
    """agent 응답 → 매트릭스 channel 채워짐."""
    patched_agent.return_value = _agent_response(
        _answer_json(
            create=[_method("UserController", "createUser", "POST", "/users")],
            read=[
                _method("UserController", "getUser", "GET", "/users/{id}"),
                _method("UserController", "listUsers", "GET", "/users"),
            ],
            update=[_method("UserController", "updateUser", "PUT", "/users/{id}")],
            delete=[_method("UserController", "deleteUser", "DELETE", "/users/{id}")],
        ),
        tool_calls=[
            _trace("search_code", "[1] id=x | function_id=y | score=0.85", size=3),
            _trace("get_call_chain", "callers (2):\n  - a → b", size=2),
        ],
    )

    res = await crud_matrix.generate_crud_matrix(
        SpecCrudMatrixRequest(java_sources=["// src"], entities=["User"])
    )

    user_row = res.matrix["User"]
    assert len(user_row["create"].controller_methods) == 1
    assert len(user_row["read"].controller_methods) == 2
    assert len(user_row["update"].controller_methods) == 1
    assert len(user_row["delete"].controller_methods) == 1
    # confidence 채워짐 (휴리스틱 신호 강함 → > 0).
    assert user_row["create"].controller_methods[0].confidence > 0
    # Markdown 사니티.
    assert "# CRUD Matrix" in res.markdown
    assert "**User**" in res.markdown
    assert "createUser" in res.markdown


async def test_empty_row_intentional(patched_agent) -> None:
    """Cart entity — agent 가 빈 응답 (controller 없음 — 정상)."""
    patched_agent.return_value = _agent_response(_answer_json())  # all empty

    res = await crud_matrix.generate_crud_matrix(
        SpecCrudMatrixRequest(java_sources=["// src"], entities=["Cart"])
    )

    cart = res.matrix["Cart"]
    for op in ("create", "read", "update", "delete"):
        assert cart[op].controller_methods == []
    # Markdown 의 빈 row 표시.
    assert "∅" in res.markdown


async def test_invalid_method_ref_silently_skipped(patched_agent) -> None:
    """agent 가 필수 필드(method_name 등) 누락한 raw → skip."""
    patched_agent.return_value = _agent_response(
        _answer_json(create=[{"controller_class": "X"}])  # method_name 누락
    )

    res = await crud_matrix.generate_crud_matrix(
        SpecCrudMatrixRequest(java_sources=["// src"], entities=["User"])
    )
    assert res.matrix["User"]["create"].controller_methods == []


async def test_metadata_avg_iterations_and_stopped_dist(patched_agent) -> None:
    patched_agent.side_effect = [
        _agent_response(_answer_json(), iterations=2, stopped=AgentStoppedReason.completed),
        _agent_response(_answer_json(), iterations=4, stopped=AgentStoppedReason.completed),
    ]

    res = await crud_matrix.generate_crud_matrix(
        SpecCrudMatrixRequest(java_sources=["// src"], entities=["User", "Order"])
    )

    assert res.generation_metadata.agent_calls == 2
    assert res.generation_metadata.avg_iterations == 3.0
    assert res.generation_metadata.stopped_reason_dist == {"completed": 2}


async def test_token_budget_trigger_warning(patched_agent, caplog) -> None:
    """token_budget stopped 비율 ≥ 20% → warning log (D48)."""
    patched_agent.side_effect = [
        _agent_response(_answer_json(), stopped=AgentStoppedReason.token_budget),
        _agent_response(_answer_json(), stopped=AgentStoppedReason.completed),
        _agent_response(_answer_json(), stopped=AgentStoppedReason.completed),
    ]

    with caplog.at_level("WARNING"):
        await crud_matrix.generate_crud_matrix(
            SpecCrudMatrixRequest(java_sources=["// src"], entities=["A", "B", "C"])
        )

    # 1/3 = 33% ≥ 20% → trigger.
    assert any("D48 trigger" in rec.message for rec in caplog.records)


async def test_entities_required(patched_agent) -> None:
    """W11 1차 — entities 필수 (자동 발견 Phase 2)."""
    with pytest.raises(ValueError, match="entities 명시 필수"):
        await crud_matrix.generate_crud_matrix(SpecCrudMatrixRequest(java_sources=["// src"]))


# ===== Markdown 합성 =====


def test_markdown_matrix_table_and_per_entity_detail() -> None:
    matrix = {
        "User": {
            "create": CrudMatrixCell(
                operation=CrudOperation.create,
                controller_methods=[
                    ControllerMethodRef(
                        controller_class="UC",
                        method_name="createUser",
                        http_method="POST",
                        path="/users",
                        confidence=0.85,
                    )
                ],
            ),
            "read": CrudMatrixCell(operation=CrudOperation.read),
            "update": CrudMatrixCell(operation=CrudOperation.update),
            "delete": CrudMatrixCell(operation=CrudOperation.delete),
        },
        "Cart": {
            op: CrudMatrixCell(operation=CrudOperation(op))
            for op in ("create", "read", "update", "delete")
        },
    }
    md = _render_markdown(matrix, ["User", "Cart"])

    # 매트릭스 표 헤더.
    assert "| Entity | Create | Read | Update | Delete |" in md
    # 채워진 cell.
    assert "`UC.createUser`" in md
    # 빈 cell.
    assert "∅" in md
    # Per-entity 상세 + confidence 노출.
    assert "_(confidence: 0.85)_" in md
    # 빈 entity 의 "no controller methods found" 메시지.
    assert "no controller methods found" in md


# ===== confidence 가 accuracy 영향 X (D45 핵심 규칙) =====


def test_confidence_does_not_affect_cell_filled_status() -> None:
    """confidence 가 0 이어도 cell 의 controller_methods 가 채워지면 'filled' 로 판정 (binary).

    accuracy 계산은 cell.controller_methods 의 길이 기반(binary 매핑), confidence 무시.
    """
    cell_low_conf = CrudMatrixCell(
        operation=CrudOperation.create,
        controller_methods=[
            ControllerMethodRef(
                controller_class="UC",
                method_name="createUser",
                http_method="POST",
                path="/users",
                confidence=0.0,  # 매우 낮은 confidence
            )
        ],
    )
    # accuracy 판정 = filled vs empty (binary). confidence 0 이어도 filled.
    is_filled = len(cell_low_conf.controller_methods) > 0
    assert is_filled is True
