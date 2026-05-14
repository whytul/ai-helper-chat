"""W9 contract — backend `/api/analyze/entities` 응답 형식 검증.

W8 contract test 패턴 일관 — backend 응답 형식 drift 즉시 감지.
"""

from __future__ import annotations

from typing import Any

import pytest

from ai_helper_ai.schemas.erd import RelationshipType, parse_backend_entities

# backend EntityAnalysis 응답 sample — W5 단계에서 검증된 형식.
_SAMPLE: list[dict[str, Any]] = [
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
            {
                "fieldName": "orders",
                "kind": "OneToMany",
                "targetType": "com.example.order.Order",
                "mappedBy": "user",
                "joinColumn": None,
            }
        ],
    }
]


def test_sample_backend_response_parses() -> None:
    entities = parse_backend_entities(_SAMPLE)

    assert len(entities) == 1
    e = entities[0]
    assert e.typeFqn == "com.example.user.User"
    assert e.tableName == "users"
    assert len(e.columns) == 2
    pk = e.columns[0]
    assert pk.primaryKey is True and pk.generated is True
    email = e.columns[1]
    assert email.length == 200 and email.nullable is False

    # mappedBy 가 채워진 inverse side — dedup 은 service 가 처리, parse 단계엔 보존.
    assert len(e.relationships) == 1
    rel = e.relationships[0]
    assert rel.relationship_type == RelationshipType.has_many
    assert rel.mapped_by == "user"
    assert rel.source_entity == "User"
    assert rel.target_entity == "Order"


def test_unknown_kind_silently_skipped() -> None:
    """backend 가 알 수 없는 kind (예: Embedded) 보내도 parse 통과 — skip."""
    raw = [
        {
            "typeFqn": "com.example.X",
            "tableName": "xs",
            "columns": [],
            "relations": [
                {
                    "fieldName": "addr",
                    "kind": "Embedded",  # 우리 RelationshipType enum 없음 — skip.
                    "targetType": "com.example.Address",
                    "mappedBy": None,
                    "joinColumn": None,
                }
            ],
        }
    ]
    entities = parse_backend_entities(raw)
    assert entities[0].relationships == []


def test_self_reference_detected() -> None:
    raw = [
        {
            "typeFqn": "com.example.Category",
            "tableName": "categories",
            "columns": [],
            "relations": [
                {
                    "fieldName": "parent",
                    "kind": "ManyToOne",
                    "targetType": "com.example.Category",
                    "mappedBy": None,
                    "joinColumn": "parent_id",
                }
            ],
        }
    ]
    entities = parse_backend_entities(raw)
    assert entities[0].relationships[0].is_self_reference is True


def test_required_field_missing_raises() -> None:
    broken = [
        {
            "tableName": "x",  # typeFqn 누락
            "columns": [],
            "relations": [],
        }
    ]
    with pytest.raises((KeyError, ValueError)):
        parse_backend_entities(broken)
