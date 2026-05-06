from fastapi.testclient import TestClient

from ai_helper_ai.context import REQUEST_ID_HEADER
from ai_helper_ai.main import app


def test_validation_error_includes_request_id_header_and_body() -> None:
    client = TestClient(app)
    res = client.post(
        "/api/chat",
        json={"messages": []},
        headers={REQUEST_ID_HEADER: "req-validation"},
    )

    assert res.status_code == 422
    assert res.headers.get(REQUEST_ID_HEADER) == "req-validation"
    body = res.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["request_id"] == "req-validation"
    assert "detail" in body


def test_validation_error_uses_generated_request_id_when_missing() -> None:
    client = TestClient(app)
    res = client.post("/api/chat", json={"messages": []})

    assert res.status_code == 422
    rid = res.headers.get(REQUEST_ID_HEADER)
    assert rid
    assert res.json()["request_id"] == rid
