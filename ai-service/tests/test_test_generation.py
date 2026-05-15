"""W14 /api/dev/test-gen e2e — backend + LLM 모두 monkey-patch (W11/W12/W13 패턴 일관).

backend `/api/analyze/call-graph` 응답 (multi-file resolve 결과) + `/api/analyze/file`
parse 검증 (D70 d) 둘 다 fake. LLM 호출도 monkey-patch — Java test source string 흉내.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ai_helper_ai.main import app
from ai_helper_ai.services.dev import test_generation

_W7_JAVA_DIR = Path(__file__).parent / "eval" / "w7_corpus"


# UserService.createUser 가 호출하는 dependencies (W12 corpus 보강 가정 — fake).
_FAKE_EDGES = [
    {
        "callerFqId": "com.example.user.UserService.createUser",
        "calleeFqId": "com.example.user.UserValidator.validate",
        "resolved": True,
        "kind": "method",
    },
    {
        "callerFqId": "com.example.user.UserService.createUser",
        "calleeFqId": "com.example.user.UserRepository.save",
        "resolved": True,
        "kind": "method",
    },
    {
        "callerFqId": "com.example.user.UserService.createUser",
        "calleeFqId": "com.example.notification.EmailService.sendWelcome",
        "resolved": True,
        "kind": "method",
    },
]

# 정상 parse 가능한 fake test code — LLM 응답 흉내.
_FAKE_VALID_TEST_CODE = """
package com.example.user;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.example.notification.EmailService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
public class UserServiceTest {

    @Mock UserValidator userValidator;
    @Mock UserRepository userRepository;
    @Mock EmailService emailService;

    @InjectMocks UserService userService;

    @Test
    void createUser_happyPath_savesAndSendsEmail() {
        assertThat(true).isTrue();
    }

    @Test
    void createUser_invalidEmail_throwsException() {
        assertThat(true).isTrue();
    }
}
"""

# parse 실패 케이스 — brace mismatch.
_FAKE_INVALID_TEST_CODE = """
package com.example.user;

public class BrokenTest {
    @Test
    void broken() {
        // missing closing brace
"""


class _FakeResponse:
    def __init__(self, payload: Any, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            import httpx

            raise httpx.HTTPStatusError(
                "parse error",
                request=None,
                response=self,  # type: ignore[arg-type]
            )

    def json(self) -> Any:
        return self._payload


class _FakeAsyncClient:
    """call-graph + parse 검증 둘 다 fake. _parse_invalid 플래그로 parse 실패 시뮬레이션."""

    parse_invalid_count = 0  # 클래스 변수 — fixture 가 재설정

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> _FakeAsyncClient:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        return None

    async def post(self, path: str, json: Any = None) -> _FakeResponse:
        if path == "/api/analyze/call-graph":
            return _FakeResponse({"runId": 1, "edges": _FAKE_EDGES})
        if path == "/api/analyze/file":
            # parse 검증 — invalid_count > 0 이면 첫 호출 fail.
            if _FakeAsyncClient.parse_invalid_count > 0:
                _FakeAsyncClient.parse_invalid_count -= 1
                return _FakeResponse({"detail": "parse_error: brace mismatch"}, status_code=400)
            return _FakeResponse({"packageName": "com.example.user", "imports": [], "types": []})
        raise AssertionError(f"unexpected path: {path}")


@pytest.fixture(autouse=True)
def _patch_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeAsyncClient.parse_invalid_count = 0  # reset
    monkeypatch.setattr(test_generation.httpx, "AsyncClient", _FakeAsyncClient)


@pytest.fixture
def _patch_llm(monkeypatch: pytest.MonkeyPatch):
    """LLM call → fake valid test code."""

    async def fake(target_fq_id, target_signature, target_source, mocks, feedback=None):
        return _FAKE_VALID_TEST_CODE, False

    monkeypatch.setattr(test_generation, "_call_llm_test_generation", fake)


def _load_sources() -> list[str]:
    return [
        (_W7_JAVA_DIR / "UserController.java").read_text(),
        (_W7_JAVA_DIR / "UserService.java").read_text(),
        (_W7_JAVA_DIR / "UserValidator.java").read_text(),
    ]


# ===== e2e =====


def test_test_gen_endpoint_returns_valid_test(_patch_llm: None) -> None:
    """UserService.createUser → mocks 3개 + valid parse + scenarios 추출."""
    client = TestClient(app)
    resp = client.post(
        "/api/dev/test-gen",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()

    test = body["generated_test"]
    assert test["class_name"] == "UserServiceTest"
    assert test["target_class_fq_id"] == "com.example.user.UserService"
    assert test["target_method_name"] == "createUser"
    assert test["parse_valid"] is True

    # mock set — W14 dataset 정답 매칭
    mock_types = {m["type_fq_id"] for m in test["mocks"]}
    assert mock_types == {
        "com.example.user.UserValidator",
        "com.example.user.UserRepository",
        "com.example.notification.EmailService",
    }

    # scenarios 추출 (정규식)
    assert len(test["scenarios"]) == 2
    scenario_names = {s["name"] for s in test["scenarios"]}
    assert "createUser_happyPath_savesAndSendsEmail" in scenario_names
    assert "createUser_invalidEmail_throwsException" in scenario_names

    # 메타
    meta = body["generation_metadata"]
    assert meta["backend_calls"] >= 2  # call-graph + parse 검증
    assert meta["llm_calls"] == 1
    assert meta["parse_valid"] is True
    assert meta["mocks_identified"] == 3
    assert meta["scenarios_generated"] == 2


def test_test_gen_retries_on_parse_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    """D70 — 첫 LLM 응답이 parse fail → retry 1회 → 두 번째 응답 통과."""
    # 첫 parse 호출 fail
    _FakeAsyncClient.parse_invalid_count = 1

    call_count = {"n": 0}

    async def fake_llm(target_fq_id, target_signature, target_source, mocks, feedback=None):
        call_count["n"] += 1
        # 첫 호출 = invalid, 두 번째 호출 = valid
        if call_count["n"] == 1:
            return _FAKE_INVALID_TEST_CODE, False
        return _FAKE_VALID_TEST_CODE, False

    monkeypatch.setattr(test_generation, "_call_llm_test_generation", fake_llm)

    client = TestClient(app)
    resp = client.post(
        "/api/dev/test-gen",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()

    assert call_count["n"] == 2  # retry 실행됨
    assert body["generation_metadata"]["parse_retry_count"] == 1
    assert body["generated_test"]["parse_valid"] is True


def test_test_gen_marks_invalid_when_retry_also_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """retry 도 fail 하면 parse_valid=False + 원본 응답 보존 (사용자 수정 가능)."""
    _FakeAsyncClient.parse_invalid_count = 2  # retry 도 fail

    async def fake_llm(target_fq_id, target_signature, target_source, mocks, feedback=None):
        return _FAKE_INVALID_TEST_CODE, False

    monkeypatch.setattr(test_generation, "_call_llm_test_generation", fake_llm)

    client = TestClient(app)
    resp = client.post(
        "/api/dev/test-gen",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()

    assert body["generated_test"]["parse_valid"] is False
    assert body["generated_test"]["parse_error"] is not None
    # 원본 응답 보존
    assert "BrokenTest" in body["generated_test"]["full_source"]


def test_test_gen_handles_llm_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLM 호출 실패 시 llm_fallback_used=True + 빈 source."""

    async def fake_fail(target_fq_id, target_signature, target_source, mocks, feedback=None):
        return "", True

    monkeypatch.setattr(test_generation, "_call_llm_test_generation", fake_fail)

    client = TestClient(app)
    resp = client.post(
        "/api/dev/test-gen",
        json={
            "target_method_fq_id": "com.example.user.UserService.createUser",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()
    assert body["generation_metadata"]["llm_fallback_used"] is True
    assert body["generated_test"]["full_source"] == ""


def test_test_gen_no_dependency_target(monkeypatch: pytest.MonkeyPatch) -> None:
    """UserValidator.validate (dependency 0) → mocks 빈 list (pure unit test)."""

    # call-graph 응답을 빈 edges 로 monkey-patch.
    class _NoDepClient:
        def __init__(self, *a, **kw):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return None

        async def post(self, path, json=None):
            if path == "/api/analyze/call-graph":
                return _FakeResponse({"runId": 1, "edges": []})
            if path == "/api/analyze/file":
                return _FakeResponse(
                    {"packageName": "com.example.user", "imports": [], "types": []}
                )  # noqa: E501
            raise AssertionError(path)

    monkeypatch.setattr(test_generation.httpx, "AsyncClient", _NoDepClient)

    async def fake_llm(target_fq_id, target_signature, target_source, mocks, feedback=None):
        assert mocks == []  # no dependencies
        return _FAKE_VALID_TEST_CODE.replace(
            "class UserServiceTest", "class UserValidatorTest"
        ), False

    monkeypatch.setattr(test_generation, "_call_llm_test_generation", fake_llm)

    client = TestClient(app)
    resp = client.post(
        "/api/dev/test-gen",
        json={
            "target_method_fq_id": "com.example.user.UserValidator.validate",
            "java_sources": _load_sources(),
        },
    )
    body = resp.json()
    assert body["generated_test"]["mocks"] == []
    assert body["generation_metadata"]["mocks_identified"] == 0


def test_w14_dataset_loads(_patch_llm: None) -> None:
    """w14_dataset.json sanity — 3 case 가 각자 expected_mocks 와 매칭."""
    ds_path = Path(__file__).parent / "eval" / "w14_dataset.json"
    with ds_path.open() as f:
        ds = json.load(f)

    assert len(ds["cases"]) == 3
    tier_2 = ds["cases"][1]
    assert tier_2["target_method_fq_id"] == "com.example.user.UserService.createUser"
    assert set(tier_2["expected_mocks"]) == {
        "com.example.user.UserValidator",
        "com.example.user.UserRepository",
        "com.example.notification.EmailService",
    }
