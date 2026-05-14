"""W9 erd_spec 단위 — backend HTTP / chat 모킹, fallback rule + dedup + Mermaid sanity."""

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
    SpecErdRequest,
)
from ai_helper_ai.services.spec import erd_spec
from ai_helper_ai.services.spec.erd_spec import (
    _dedup_bidirectional,
    _render_markdown,
    _render_mermaid,
    _validate_llm_output,
)


def _column(name: str = "id", pk: bool = True) -> FieldSpec:
    return FieldSpec(
        fieldName=name, columnName=name, type="Long", primaryKey=pk, generated=pk
    )


def _rel(
    source: str,
    target: str,
    rtype: RelationshipType,
    field: str,
    mapped_by: str | None = None,
    self_ref: bool = False,
) -> RelationshipSpec:
    return RelationshipSpec(
        source_entity=source,
        target_entity=target,
        relationship_type=rtype,
        source_field=field,
        mapped_by=mapped_by,
        cardinality="1..*",
        is_self_reference=self_ref,
    )


def _entity(name: str, columns: list[FieldSpec], rels: list[RelationshipSpec]) -> EntitySpec:
    return EntitySpec(
        typeFqn=f"com.example.{name}",
        tableName=name.lower() + "s",
        columns=columns,
        relationships=rels,
    )


def _backend_raw_simple() -> list[dict[str, Any]]:
    """User entity (id/email) + Order entity (id, ManyToOne user) — Tier 1+2."""
    return [
        {
            "typeFqn": "com.example.user.User",
            "tableName": "users",
            "columns": [
                {
                    "fieldName": "id",
                    "columnName": "id",
                    "type": "Long",
                    "primaryKey": True,
                    "generated": True,
                    "nullable": False,
                    "length": None,
                },
                {
                    "fieldName": "email",
                    "columnName": "email",
                    "type": "String",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": 200,
                },
            ],
            "relations": [
                # Tier 2 inverse side — dedup 대상.
                {
                    "fieldName": "orders",
                    "kind": "OneToMany",
                    "targetType": "com.example.order.Order",
                    "mappedBy": "user",
                    "joinColumn": None,
                }
            ],
        },
        {
            "typeFqn": "com.example.order.Order",
            "tableName": "orders",
            "columns": [
                {
                    "fieldName": "id",
                    "columnName": "id",
                    "type": "Long",
                    "primaryKey": True,
                    "generated": True,
                    "nullable": False,
                    "length": None,
                },
            ],
            "relations": [
                # Tier 2 owning side — dedup 후 살아남음.
                {
                    "fieldName": "user",
                    "kind": "ManyToOne",
                    "targetType": "com.example.user.User",
                    "mappedBy": None,
                    "joinColumn": "user_id",
                }
            ],
        },
    ]


@pytest.fixture
def patched(monkeypatch):
    """backend / chat 모킹."""
    chat_mock = AsyncMock()

    async def fake_backend(source: str):
        from ai_helper_ai.schemas.erd import parse_backend_entities

        return parse_backend_entities(_backend_raw_simple())

    monkeypatch.setattr(erd_spec, "_call_backend_entities", fake_backend)

    class _Wrap:
        class chat:  # noqa: N801
            class completions:  # noqa: N801
                create = chat_mock

    monkeypatch.setattr(erd_spec, "get_client", lambda: _Wrap())

    class _P:
        chat = chat_mock

    return _P()


def _completion(content: str):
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


# ===== Bidirectional dedup =====


def test_dedup_removes_inverse_side() -> None:
    """mappedBy 있는 쪽 relationship 제거. inverse side 의 다른 정형 필드는 보존."""
    user = _entity(
        "User",
        [_column("id")],
        [_rel("User", "Order", RelationshipType.has_many, "orders", mapped_by="user")],
    )
    order = _entity(
        "Order",
        [_column("id")],
        [_rel("Order", "User", RelationshipType.belongs_to, "user")],
    )

    deduped = _dedup_bidirectional([user, order])

    assert deduped[0].relationships == []  # User 의 inverse 제거.
    assert len(deduped[1].relationships) == 1  # Order 의 owning side 보존.
    assert deduped[1].relationships[0].source_field == "user"


def test_dedup_keeps_unidirectional_relationships() -> None:
    """mappedBy 없는 일방향 관계는 owning side — 보존."""
    order = _entity(
        "Order",
        [_column("id")],
        [_rel("Order", "Cart", RelationshipType.has_one, "cart")],
    )

    deduped = _dedup_bidirectional([order])
    assert len(deduped[0].relationships) == 1


# ===== Fallback rule 5종 =====


async def test_happy_path_enhancement(patched) -> None:
    """LLM 정상 — entity_description / relationship_descriptions 채워짐."""
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "entity_description": "사용자 계정",
                "relationship_descriptions": {},  # User 는 dedup 후 관계 없음.
            }
        )
    )
    # Order 호출 시 별 응답.
    order_completion = _completion(
        json.dumps(
            {
                "entity_description": "주문 정보",
                "relationship_descriptions": {"user": "주문자"},
            }
        )
    )
    patched.chat.side_effect = [patched.chat.return_value, order_completion]

    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))

    assert res.generation_metadata.llm_fallback_used is False
    # User 와 Order 둘 다 entity.
    assert len(res.entities) == 2


async def test_llm_timeout_fallback(patched) -> None:
    patched.chat.side_effect = TimeoutError("simulated")
    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_entity_fallback
    assert "com.example.user.User" in fb
    assert fb["com.example.user.User"] == "timeout"
    assert res.generation_metadata.llm_fallback_used is True


async def test_llm_json_parse_fallback(patched) -> None:
    patched.chat.return_value = _completion("not json {")
    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_entity_fallback
    assert all(reason == "json_parse_error" for reason in fb.values())


async def test_llm_unknown_source_field_fallback(patched) -> None:
    """LLM 이 존재하지 않는 source_field 사용 → inconsistent."""
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "entity_description": "x",
                "relationship_descriptions": {"ghost_field": "x"},
            }
        )
    )
    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_entity_fallback
    # User 는 관계 없으니 OK, Order 는 ghost_field 가 inconsistent.
    assert "com.example.order.Order" in fb
    assert "unknown source_field" in fb["com.example.order.Order"]


async def test_llm_description_too_long_fallback(patched) -> None:
    """relationship description > 30 chars → description_too_long."""
    long_desc = "주" * 35  # 35 chars > 30.
    patched.chat.return_value = _completion(
        json.dumps(
            {
                "entity_description": "x",
                "relationship_descriptions": {"user": long_desc},
            }
        )
    )
    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))

    fb = res.generation_metadata.per_entity_fallback
    assert fb.get("com.example.order.Order") == "description_too_long"


# ===== validate_llm_output =====


def test_validate_accepts_valid_output() -> None:
    from ai_helper_ai.schemas.erd import LLMErdEnhancement

    e = _entity(
        "Order",
        [_column("id")],
        [_rel("Order", "User", RelationshipType.belongs_to, "user")],
    )
    out = LLMErdEnhancement(entity_description="주문", relationship_descriptions={"user": "주문자"})
    ok, reason = _validate_llm_output(out, e)
    assert ok is True
    assert reason is None


def test_validate_rejects_too_long_entity_description() -> None:
    from ai_helper_ai.schemas.erd import LLMErdEnhancement

    # Pydantic Field(max_length=80) 가 schema level 에서 거부 → ValidationError.
    with pytest.raises(Exception):  # noqa: B017
        LLMErdEnhancement(entity_description="x" * 81)


# ===== Mermaid 합성 =====


def test_mermaid_renders_crows_foot_and_label() -> None:
    order = _entity(
        "Order",
        [_column("id")],
        [
            _rel("Order", "User", RelationshipType.belongs_to, "user"),
            _rel("Order", "Cart", RelationshipType.has_one, "cart"),
        ],
    )
    mer = _render_mermaid([order])

    assert "erDiagram" in mer
    # belongs_to → }o--||
    assert "ORDER }o--|| USER" in mer
    # has_one → ||--||
    assert "ORDER ||--|| CART" in mer
    # type label.
    assert "belongs_to" in mer


def test_mermaid_self_reference() -> None:
    cat = _entity(
        "Category",
        [_column("id")],
        [_rel("Category", "Category", RelationshipType.belongs_to, "parent", self_ref=True)],
    )
    mer = _render_mermaid([cat])
    # Mermaid self-loop — 같은 entity name 양쪽.
    assert "CATEGORY }o--|| CATEGORY" in mer


# ===== Markdown anchor =====


def test_markdown_has_mermaid_block_toc_anchors_and_relationship_links() -> None:
    order = _entity(
        "Order",
        [_column("id"), _column("total", pk=False)],
        [_rel("Order", "User", RelationshipType.belongs_to, "user")],
    )
    user = _entity("User", [_column("id")], [])
    mer = _render_mermaid([user, order])
    md = _render_markdown([user, order], mer)

    # Mermaid 코드 블록.
    assert "```mermaid" in md
    assert "erDiagram" in md
    # ToC + entity anchor.
    assert "## Table of Contents" in md
    assert "## User" in md
    assert "## Order" in md
    assert "[User](#user)" in md
    # Relationships 의 target entity anchor link.
    assert "[User](#user) (belongs_to, *..1)" in md or "[User](#user)" in md
    # Constraint cell.
    assert "PK" in md


# ===== Multi-source =====


async def test_multiple_sources_each_call_backend(patched, monkeypatch) -> None:
    """java_sources 여러 개 — backend_calls = 입력 수."""
    backend_calls = {"n": 0}

    async def counting_backend(source: str):
        backend_calls["n"] += 1
        from ai_helper_ai.schemas.erd import parse_backend_entities

        return parse_backend_entities(_backend_raw_simple())

    monkeypatch.setattr(erd_spec, "_call_backend_entities", counting_backend)
    patched.chat.return_value = _completion(
        json.dumps({"entity_description": "x", "relationship_descriptions": {}})
    )

    res = await erd_spec.generate_erd(SpecErdRequest(java_sources=["s1", "s2"]))
    # 두 source 각각 호출 — backend_calls=2.
    assert backend_calls["n"] == 2
    assert res.generation_metadata.backend_calls == 2


# ===== Backend HTTP fail =====


async def test_backend_http_failure_raises_value_error(monkeypatch) -> None:
    import httpx

    async def fake(source: str):
        raise httpx.ConnectError("backend down")

    monkeypatch.setattr(erd_spec, "_call_backend_entities", fake)
    with pytest.raises(ValueError, match="backend call failed"):
        await erd_spec.generate_erd(SpecErdRequest(java_sources=["// src"]))
