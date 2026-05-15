"""W9 /api/spec/erd e2e — w9_corpus Tier 1~5 입력.

backend 미가용 가정 — `_call_backend_entities` monkey-patch (W7 b2 / W8 패턴 일관).
LLM 실 호출 — 가용 시 description 채움, 실패 시 fallback 메타.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.erd import RelationshipType, parse_backend_entities
from ai_helper_ai.services.spec import erd_spec

_W9_JAVA_DIR = Path(__file__).parent / "eval" / "w9_corpus"


# w9_corpus 의 5개 entity 가 backend `/api/analyze/entities` 로 추출됐을 때 *예상* 응답.
# w9_dataset_design.md §11 의 정답 set 과 일치.
_BACKEND_RESPONSES: dict[str, list[dict[str, Any]]] = {
    "User.java": [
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
                    "nullable": None,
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
                {
                    "fieldName": "name",
                    "columnName": "name",
                    "type": "String",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": 100,
                },
            ],
            "relations": [
                # Tier 2 inverse — dedup 대상.
                {
                    "fieldName": "orders",
                    "kind": "OneToMany",
                    "targetType": "com.example.order.Order",
                    "mappedBy": "user",
                    "joinColumn": None,
                },
            ],
        }
    ],
    "Order.java": [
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
                    "nullable": None,
                    "length": None,
                },
                {
                    "fieldName": "total",
                    "columnName": "total",
                    "type": "Long",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": None,
                },
            ],
            "relations": [
                {
                    "fieldName": "user",
                    "kind": "ManyToOne",
                    "targetType": "com.example.user.User",
                    "mappedBy": None,
                    "joinColumn": "user_id",
                },
                {
                    "fieldName": "cart",
                    "kind": "OneToOne",
                    "targetType": "com.example.cart.Cart",
                    "mappedBy": None,
                    "joinColumn": "cart_id",
                },
                {
                    "fieldName": "payments",
                    "kind": "OneToMany",
                    "targetType": "com.example.payment.Payment",
                    "mappedBy": None,
                    "joinColumn": "order_id",
                },
            ],
        }
    ],
    "Cart.java": [
        {
            "typeFqn": "com.example.cart.Cart",
            "tableName": "carts",
            "columns": [
                {
                    "fieldName": "id",
                    "columnName": "id",
                    "type": "Long",
                    "primaryKey": True,
                    "generated": True,
                    "nullable": None,
                    "length": None,
                },
                {
                    "fieldName": "sessionKey",
                    "columnName": "session_key",
                    "type": "String",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": 64,
                },
            ],
            "relations": [],
        }
    ],
    "Category.java": [
        {
            "typeFqn": "com.example.product.Category",
            "tableName": "categories",
            "columns": [
                {
                    "fieldName": "id",
                    "columnName": "id",
                    "type": "Long",
                    "primaryKey": True,
                    "generated": True,
                    "nullable": None,
                    "length": None,
                },
                {
                    "fieldName": "name",
                    "columnName": "name",
                    "type": "String",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": 100,
                },
            ],
            "relations": [
                {
                    "fieldName": "parent",
                    "kind": "ManyToOne",
                    "targetType": "com.example.product.Category",
                    "mappedBy": None,
                    "joinColumn": "parent_id",
                },
                {
                    "fieldName": "children",
                    "kind": "OneToMany",
                    "targetType": "com.example.product.Category",
                    "mappedBy": "parent",
                    "joinColumn": None,
                },
            ],
        }
    ],
    "Payment.java": [
        {
            "typeFqn": "com.example.payment.Payment",
            "tableName": "payments",
            "columns": [
                {
                    "fieldName": "id",
                    "columnName": "id",
                    "type": "Long",
                    "primaryKey": True,
                    "generated": True,
                    "nullable": None,
                    "length": None,
                },
                {
                    "fieldName": "amount",
                    "columnName": "amount",
                    "type": "Long",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": None,
                },
                {
                    "fieldName": "method",
                    "columnName": "method",
                    "type": "String",
                    "primaryKey": False,
                    "generated": False,
                    "nullable": False,
                    "length": 30,
                },
            ],
            "relations": [],
        }
    ],
}


def _source_to_filename(source: str) -> str | None:
    """source 내용에서 어느 파일인지 식별 — package + class name 으로 매칭."""
    for fname in _BACKEND_RESPONSES:
        class_name = fname.replace(".java", "")
        # source 의 첫 줄들에 `class ClassName` 있음.
        if f"class {class_name}" in source:
            return fname
    return None


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch):
    async def fake(source: str):
        fname = _source_to_filename(source)
        if fname is None:
            return []
        return parse_backend_entities(_BACKEND_RESPONSES[fname])

    monkeypatch.setattr(erd_spec, "_call_backend_entities", fake)
    yield


def test_erd_generates_for_w9_corpus_with_truth_match() -> None:
    """w9_corpus Tier 1~5 entity → ERD 생성. 정답 set 매칭.

    검증 — entity_count=5, dedup 후 relationship=4
    (Tier 4 inverse 1 + Tier 2 inverse 1 제거됐어야 함).
    """
    sources = [(_W9_JAVA_DIR / f).read_text() for f in _BACKEND_RESPONSES]

    client = TestClient(app)
    res = client.post("/api/spec/erd", json={"java_sources": sources})

    assert res.status_code == 200, res.text
    body = res.json()

    # 응답 5개 키 존재.
    for k in ("markdown", "mermaid", "entities", "generation_metadata"):
        assert k in body

    # 정답 set — W9_TRUTH (design 문서 §11).
    entities = body["entities"]
    assert len(entities) == 5  # entity_count

    # bidirectional dedup 후 owning side 관계만:
    # - Order: 3 (user, cart, payments)
    # - Category: 1 (parent — children 은 inverse 제거)
    # - 다른 entity 는 관계 0
    # 합 = 4
    total_rels = sum(len(e["relationships"]) for e in entities)
    assert total_rels == 4, f"expected 4 relationships after dedup, got {total_rels}"

    # 자기참조 — Category 의 parent.
    self_refs = [r for e in entities for r in e["relationships"] if r["is_self_reference"]]
    assert len(self_refs) == 1

    # User 의 orders (inverse) 가 제거됐는지 — User entity 의 relationships 가 빈 list.
    user = next(e for e in entities if e["typeFqn"] == "com.example.user.User")
    assert user["relationships"] == []

    # Mermaid sanity.
    mermaid = body["mermaid"]
    assert "erDiagram" in mermaid
    # Order → User belongs_to → }o--||
    assert "ORDER }o--|| USER" in mermaid
    # Category self-loop.
    assert "CATEGORY }o--|| CATEGORY" in mermaid

    # Markdown anchor.
    md = body["markdown"]
    assert "## User" in md and "## Order" in md and "## Category" in md
    assert "```mermaid" in md
    assert "## Table of Contents" in md

    # GenerationMetadata.
    meta = body["generation_metadata"]
    assert meta["backend_calls"] == 5  # 5 sources
    assert meta["llm_calls"] == 5  # 5 entities
    assert isinstance(meta["llm_fallback_used"], bool)


def test_erd_validates_empty_sources() -> None:
    client = TestClient(app)
    res = client.post("/api/spec/erd", json={"java_sources": []})
    assert res.status_code == 422


def test_relationship_type_mapping_sanity() -> None:
    """JPA kind → RelationshipType enum 매핑 sanity (schema-level)."""
    from ai_helper_ai.schemas.erd import JPA_KIND_TO_TYPE

    assert JPA_KIND_TO_TYPE["OneToMany"] == RelationshipType.has_many
    assert JPA_KIND_TO_TYPE["ManyToOne"] == RelationshipType.belongs_to
    assert JPA_KIND_TO_TYPE["OneToOne"] == RelationshipType.has_one
    assert JPA_KIND_TO_TYPE["ManyToMany"] == RelationshipType.shares
