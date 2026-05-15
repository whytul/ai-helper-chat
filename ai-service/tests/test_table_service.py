"""W10 table_spec 단위 — W9 chaining + LLM 보강 + Markdown sanity."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from unittest.mock import AsyncMock

import pytest

from ai_helper_ai.schemas.erd import (
    EntitySpec,
    FieldSpec,
    RelationshipSpec,
    RelationshipType,
)
from ai_helper_ai.schemas.table import SpecTableRequest
from ai_helper_ai.services.spec import table_spec
from ai_helper_ai.services.spec.table_spec import (
    _render_markdown,
    _to_table_spec,
    _validate_llm_output,
)


def _column(
    name: str, *, pk: bool = False, type_: str = "String", length: int | None = None
) -> FieldSpec:
    return FieldSpec(
        fieldName=name,
        columnName=name,
        type=type_,
        primaryKey=pk,
        generated=pk,
        nullable=not pk,
        length=length,
    )


def _entity(
    fqn: str,
    table: str,
    columns: list[FieldSpec],
    rels: list[RelationshipSpec] | None = None,
) -> EntitySpec:
    return EntitySpec(typeFqn=fqn, tableName=table, columns=columns, relationships=rels or [])


def _backend_user_order() -> list[EntitySpec]:
    """W9 dedup 후 가정 — User(관계 0) + Order(belongs_to User)."""
    user = _entity(
        "com.example.User",
        "users",
        [_column("id", pk=True, type_="Long"), _column("email", length=200)],
    )
    order = _entity(
        "com.example.Order",
        "orders",
        [_column("id", pk=True, type_="Long")],
        [
            RelationshipSpec(
                source_entity="Order",
                target_entity="User",
                relationship_type=RelationshipType.belongs_to,
                source_field="user",
                cardinality="*..1",
            )
        ],
    )
    return [user, order]


@pytest.fixture
def patched(monkeypatch):
    """W9 chaining 함수 + chat 모킹."""
    chat_mock = AsyncMock()

    async def fake_backend(source: str):
        return _backend_user_order()

    # table_spec 가 erd_spec 모듈 속성 접근 → erd_spec patch.
    monkeypatch.setattr(table_spec.erd_spec, "_call_backend_entities", fake_backend)

    class _Wrap:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                create = chat_mock

    monkeypatch.setattr(table_spec, "get_client", lambda: _Wrap())

    class _P:
        chat = chat_mock

    return _P()


def _completion(content: str) -> Any:
    @dataclass
    class _Msg:
        content: str

    @dataclass
    class _Choice:
        message: _Msg

    @dataclass
    class _Comp:
        choices: list

    return _Comp(choices=[_Choice(message=_Msg(content=content))])


# ===== Happy path =====


async def test_happy_path_enhancement(patched) -> None:
    """table_description / column_descriptions 채워짐."""
    user_resp = _completion(
        json.dumps(
            {
                "table_description": "사용자 계정",
                "column_descriptions": {"id": "PK", "email": "로그인 이메일"},
            }
        )
    )
    order_resp = _completion(
        json.dumps({"table_description": "주문 정보", "column_descriptions": {"id": "PK"}})
    )
    patched.chat.side_effect = [user_resp, order_resp]

    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    assert res.generation_metadata.llm_fallback_used is False
    assert len(res.tables) == 2

    user = next(t for t in res.tables if t.tableName == "users")
    assert user.description == "사용자 계정"
    email_col = next(c for c in user.columns if c.columnName == "email")
    assert email_col.description == "로그인 이메일"


# ===== Fallback 5종 =====


async def test_llm_timeout_fallback(patched) -> None:
    patched.chat.side_effect = TimeoutError("simulated")
    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_table_fallback
    assert fb == {"users": "timeout", "orders": "timeout"}
    assert res.generation_metadata.llm_fallback_used is True
    # 정형 그대로.
    user = next(t for t in res.tables if t.tableName == "users")
    assert user.description == ""
    assert user.columns[1].description == ""  # email column.


async def test_llm_json_parse_fallback(patched) -> None:
    patched.chat.return_value = _completion("not json {")
    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_table_fallback
    assert all(reason == "json_parse_error" for reason in fb.values())


async def test_llm_unknown_column_fallback(patched) -> None:
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "table_description": "x",
                "column_descriptions": {"ghost_col": "x"},
            }
        )
    )
    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_table_fallback
    assert "unknown column" in fb["users"]


async def test_llm_description_too_long_fallback(patched) -> None:
    long_desc = "x" * 60  # 60 > 50.
    patched.chat.return_value = _completion(
        json.dumps(
            {"table_description": "x", "column_descriptions": {"id": long_desc}}
        )
    )
    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    assert res.generation_metadata.per_table_fallback["users"] == "description_too_long"


async def test_llm_generic_error_fallback(patched) -> None:
    patched.chat.side_effect = RuntimeError("upstream 503")
    res = await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))

    assert all(
        reason.startswith("llm_error:")
        for reason in res.generation_metadata.per_table_fallback.values()
    )


# ===== validate_llm_output 단위 =====


def test_validate_accepts_valid_output() -> None:
    from ai_helper_ai.schemas.table import LLMTableEnhancement

    entity = _entity("com.example.X", "xs", [_column("id", pk=True)])
    out = LLMTableEnhancement(table_description="x", column_descriptions={"id": "PK"})
    ok, reason = _validate_llm_output(out, entity)
    assert ok is True
    assert reason is None


def test_validate_rejects_long_column_description() -> None:
    from ai_helper_ai.schemas.table import LLMTableEnhancement

    entity = _entity("com.example.X", "xs", [_column("id", pk=True)])
    out = LLMTableEnhancement(
        table_description="x",
        column_descriptions={"id": "x" * 51},
    )
    ok, reason = _validate_llm_output(out, entity)
    assert ok is False
    assert reason == "description_too_long"


# ===== Markdown 합성 =====


def test_markdown_has_toc_columns_table_relationship_link() -> None:
    user = _to_table_spec(
        _entity("com.example.User", "users", [_column("id", pk=True, type_="Long")]),
        "사용자 정보",
    )
    md = _render_markdown([user])

    assert "# Table Definitions" in md
    assert "## Table of Contents" in md
    assert "[users](#users)" in md
    assert "## users" in md
    assert "*사용자 정보*" in md
    assert "**Entity FQN**: `com.example.User`" in md
    # Column 표 헤더.
    assert "| Column | Field | Type | Constraint | Description |" in md


def test_markdown_renders_column_type_with_length() -> None:
    user = _to_table_spec(
        _entity(
            "com.example.User",
            "users",
            [_column("email", length=200), _column("id", pk=True, type_="Long")],
        ),
        "",
    )
    md = _render_markdown([user])
    assert "`String(200)`" in md
    assert "PK, auto" in md  # id 의 constraint.
    assert "NOT NULL" in md  # email 의 constraint.


def test_markdown_relationships_section() -> None:
    order = _to_table_spec(
        _entity(
            "com.example.Order",
            "orders",
            [_column("id", pk=True, type_="Long")],
            [
                RelationshipSpec(
                    source_entity="Order",
                    target_entity="User",
                    relationship_type=RelationshipType.belongs_to,
                    source_field="user",
                    cardinality="*..1",
                    description="주문자",
                )
            ],
        ),
        "주문 정보",
    )
    md = _render_markdown([order])
    assert "**Relationships** (from W9 ERD):" in md
    assert "[User](#users)" in md  # target → users tableName anchor.
    assert "belongs_to" in md
    assert "주문자" in md


# ===== Backend HTTP fail =====


async def test_backend_http_failure_raises_value_error(monkeypatch) -> None:
    import httpx

    async def fake(source: str):
        raise httpx.ConnectError("backend down")

    monkeypatch.setattr(table_spec.erd_spec, "_call_backend_entities", fake)
    with pytest.raises(ValueError, match="backend call failed"):
        await table_spec.generate_table_spec(SpecTableRequest(java_sources=["// src"]))
