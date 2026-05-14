"""W10 /api/spec/table e2e — w9_corpus 재사용 + backend monkey-patch.

LLM 실 호출 — 가용 시 description 채움, 실패 시 fallback 메타.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.erd import parse_backend_entities
from ai_helper_ai.services.spec import erd_spec

# W10 이 chaining 으로 erd_spec._call_backend_entities 사용 — 같은 함수 monkey-patch.
from tests.test_erd import _BACKEND_RESPONSES, _source_to_filename

_W9_JAVA_DIR = Path(__file__).parent / "eval" / "w9_corpus"


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch):
    """w9_corpus 의 .java → 사전 정의된 backend 응답으로 매핑 (W7 b2 / W8 / W9 패턴 일관)."""

    async def fake(source: str):
        fname = _source_to_filename(source)
        if fname is None:
            return []
        return parse_backend_entities(_BACKEND_RESPONSES[fname])

    monkeypatch.setattr(erd_spec, "_call_backend_entities", fake)
    yield


def test_table_spec_generates_for_w9_corpus() -> None:
    """w9_corpus 5 entity → 5 table 정의서. column description LLM 보강 sanity.

    검증:
    - table_count = 5
    - column_count_total = 14 (User 3 + Order 2 + Cart 2 + Category 2 + Payment 3) — sum 확인.
    - Markdown 의 column 표 / Entity FQN / ToC 형식
    - LLM 가용 시 description 채워짐, 실패 시 fallback 메타.
    """
    sources = [(_W9_JAVA_DIR / f).read_text() for f in _BACKEND_RESPONSES]

    client = TestClient(app)
    res = client.post("/api/spec/table", json={"java_sources": sources})

    assert res.status_code == 200, res.text
    body = res.json()

    # 응답 키 sanity.
    assert "markdown" in body and "tables" in body and "generation_metadata" in body

    # table_count = 5.
    tables = body["tables"]
    assert len(tables) == 5
    table_names = {t["tableName"] for t in tables}
    assert table_names == {"users", "orders", "carts", "categories", "payments"}

    # column_count_total — W9_BACKEND_RESPONSES 의 columns 합.
    column_total = sum(len(t["columns"]) for t in tables)
    assert column_total == 12, f"expected 12 columns total, got {column_total}"
    # (W9 corpus: User 3 + Order 2 + Cart 2 + Category 2 + Payment 3 = 12)

    # Markdown sanity.
    md = body["markdown"]
    assert "# Table Definitions" in md
    assert "## Table of Contents" in md
    for tname in ("users", "orders", "carts", "categories", "payments"):
        assert f"## {tname}" in md
    assert "| Column | Field | Type | Constraint | Description |" in md

    # Metadata.
    meta = body["generation_metadata"]
    assert meta["backend_calls"] == 5
    assert meta["llm_calls"] == 5
    assert isinstance(meta["llm_fallback_used"], bool)
    assert isinstance(meta["per_table_fallback"], dict)


def test_table_validates_empty_sources() -> None:
    client = TestClient(app)
    res = client.post("/api/spec/table", json={"java_sources": []})
    assert res.status_code == 422
