from fastapi.testclient import TestClient

from ai_helper_ai.main import app


def test_health() -> None:
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "llm_base_url" in body
    assert "llm_model" in body
