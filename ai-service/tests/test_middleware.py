from fastapi.testclient import TestClient

from ai_helper_ai.context import (
    DEV_DEFAULT_USER,
    REQUEST_ID_HEADER,
    USER_ID_HEADER,
    request_id_var,
    user_id_var,
)
from ai_helper_ai.main import app


def test_request_id_echoed_when_provided() -> None:
    client = TestClient(app)
    res = client.get(
        "/health",
        headers={REQUEST_ID_HEADER: "req-abc", USER_ID_HEADER: "alice"},
    )
    assert res.status_code == 200
    assert res.headers[REQUEST_ID_HEADER] == "req-abc"


def test_request_id_generated_when_missing() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get(REQUEST_ID_HEADER)


def test_context_vars_reset_after_request() -> None:
    client = TestClient(app)
    client.get("/health", headers={USER_ID_HEADER: "alice"})

    # outside request scope, context vars should fall back to defaults
    assert user_id_var.get() == DEV_DEFAULT_USER
    assert request_id_var.get() == ""
