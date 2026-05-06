import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.schemas.sql_inference import SqlInferenceRequest
from ai_helper_ai.services import sql_inference_service


def _completion(content: str) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def _client_returning(*responses: str) -> SimpleNamespace:
    create = AsyncMock(side_effect=[_completion(r) for r in responses])
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), create


@pytest.mark.asyncio
async def test_infer_returns_validated_result(monkeypatch: pytest.MonkeyPatch) -> None:
    valid = json.dumps(
        {
            "tables": ["users"],
            "statement_type": "SELECT",
            "confidence": "MEDIUM",
            "reasoning": "where절 동적태그 union",
        }
    )
    fake_client, create = _client_returning(valid)
    monkeypatch.setattr(sql_inference_service, "get_client", lambda: fake_client)

    req = SqlInferenceRequest(sql="SELECT * FROM users AND name = ?", statement_type_hint="SELECT")
    res = await sql_inference_service.infer(req)

    assert res.tables == ["users"]
    assert res.statement_type == "SELECT"
    assert res.confidence == "MEDIUM"
    assert create.await_count == 1


@pytest.mark.asyncio
async def test_infer_retries_on_invalid_response(monkeypatch: pytest.MonkeyPatch) -> None:
    bad = "this is not json"
    good = json.dumps(
        {"tables": ["orders"], "statement_type": "DELETE", "confidence": "HIGH", "reasoning": ""}
    )
    fake_client, create = _client_returning(bad, good)
    monkeypatch.setattr(sql_inference_service, "get_client", lambda: fake_client)

    res = await sql_inference_service.infer(
        SqlInferenceRequest(sql="DELETE FROM orders WHERE id = ?")
    )
    assert res.tables == ["orders"]
    assert create.await_count == 2


@pytest.mark.asyncio
async def test_infer_raises_after_two_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_client, _ = _client_returning("nonsense", "still bad")
    monkeypatch.setattr(sql_inference_service, "get_client", lambda: fake_client)

    with pytest.raises(sql_inference_service.SqlInferenceError):
        await sql_inference_service.infer(SqlInferenceRequest(sql="SELECT 1"))


@pytest.mark.asyncio
async def test_infer_wraps_upstream_error(monkeypatch: pytest.MonkeyPatch) -> None:
    create = AsyncMock(side_effect=RuntimeError("upstream down"))
    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(sql_inference_service, "get_client", lambda: fake_client)

    with pytest.raises(sql_inference_service.SqlInferenceError, match="upstream down"):
        await sql_inference_service.infer(SqlInferenceRequest(sql="SELECT 1"))


def test_endpoint_validates_request_body() -> None:
    client = TestClient(app)
    res = client.post("/api/infer/sql", json={"sql": ""})  # min_length 위반
    assert res.status_code == 422


def test_endpoint_invokes_service(monkeypatch: pytest.MonkeyPatch) -> None:
    valid = json.dumps(
        {"tables": ["t"], "statement_type": "SELECT", "confidence": "HIGH", "reasoning": ""}
    )
    fake_client, _ = _client_returning(valid)
    monkeypatch.setattr(sql_inference_service, "get_client", lambda: fake_client)

    client = TestClient(app)
    res = client.post("/api/infer/sql", json={"sql": "SELECT * FROM t"})
    assert res.status_code == 200
    body = res.json()
    assert body["tables"] == ["t"]
    assert body["confidence"] == "HIGH"
