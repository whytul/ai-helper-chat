"""W14 test_generation service 내부 함수 unit — backend·LLM 미호출.

검증 영역:
- `_find_source_for_class` / `_extract_method_signature` — 정규식 파싱
- `_identify_mocks` — W4 callees aggregation (resolved/self-call/JDK 제외)
- `_camel_case` / `_fq_to_type` / `_type_short` — fqId 변환
- `_extract_test_class_name` / `_extract_scenarios` / `_infer_scenario_kind` — test code 메타 추출
"""

from __future__ import annotations

from ai_helper_ai.services.dev import test_generation


# ===== _find_source_for_class / _extract_method_signature =====


_USER_SERVICE_SRC = """
package com.example.user;

public class UserService {
    public User createUser(UserDto dto) {
        return null;
    }

    public User findByEmail(String email) {
        return null;
    }
}
"""


def test_find_source_for_class_matches_package_and_name() -> None:
    sources = [_USER_SERVICE_SRC, "package com.foo; public class Other {}"]
    found = test_generation._find_source_for_class(sources, "com.example.user.UserService")
    assert found is not None
    assert "UserService" in found


def test_find_source_for_class_returns_none_when_missing() -> None:
    sources = ["package com.foo; public class Other {}"]
    assert (
        test_generation._find_source_for_class(sources, "com.example.user.UserService")
        is None
    )


def test_extract_method_signature_returns_first_match() -> None:
    sig = test_generation._extract_method_signature(_USER_SERVICE_SRC, "createUser")
    assert sig is not None
    assert "createUser" in sig
    assert "UserDto" in sig


def test_extract_method_signature_returns_none_when_missing() -> None:
    assert (
        test_generation._extract_method_signature(_USER_SERVICE_SRC, "nonExistentMethod")
        is None
    )


# ===== _identify_mocks =====


def test_identify_mocks_aggregates_unique_resolved_callees() -> None:
    edges = [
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
    mocks = test_generation._identify_mocks(
        edges, "com.example.user.UserService.createUser"
    )
    mock_types = {m.type_fq_id for m in mocks}
    assert mock_types == {
        "com.example.user.UserValidator",
        "com.example.user.UserRepository",
        "com.example.notification.EmailService",
    }


def test_identify_mocks_dedups_same_type() -> None:
    """같은 type 의 여러 method 호출 → 1 mock."""
    edges = [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserRepository.save",
            "resolved": True,
            "kind": "method",
        },
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserRepository.findById",
            "resolved": True,
            "kind": "method",
        },
    ]
    mocks = test_generation._identify_mocks(
        edges, "com.example.user.UserService.createUser"
    )
    assert len(mocks) == 1
    assert mocks[0].type_fq_id == "com.example.user.UserRepository"


def test_identify_mocks_skips_unresolved() -> None:
    edges = [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "?.UserRepository.save",
            "resolved": False,
            "kind": "method",
        }
    ]
    assert (
        test_generation._identify_mocks(edges, "com.example.user.UserService.createUser")
        == []
    )


def test_identify_mocks_skips_self_call() -> None:
    """target type 자신의 다른 메서드 호출은 mock 안 만듦."""
    edges = [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "com.example.user.UserService.findByEmail",
            "resolved": True,
            "kind": "method",
        }
    ]
    assert (
        test_generation._identify_mocks(edges, "com.example.user.UserService.createUser")
        == []
    )


def test_identify_mocks_skips_jdk() -> None:
    """JDK (java./javax.) 호출은 mock 안 만듦."""
    edges = [
        {
            "callerFqId": "com.example.user.UserService.createUser",
            "calleeFqId": "java.lang.String.length",
            "resolved": True,
            "kind": "method",
        }
    ]
    assert (
        test_generation._identify_mocks(edges, "com.example.user.UserService.createUser")
        == []
    )


# ===== _camel_case / _fq_to_type / _type_short =====


def test_camel_case_lowers_first_letter() -> None:
    assert test_generation._camel_case("UserRepository") == "userRepository"
    assert test_generation._camel_case("EmailService") == "emailService"


def test_camel_case_handles_empty() -> None:
    assert test_generation._camel_case("") == ""


def test_fq_to_type_strips_last_segment() -> None:
    assert (
        test_generation._fq_to_type("com.example.user.UserService.createUser")
        == "com.example.user.UserService"
    )


def test_type_short_returns_last_segment() -> None:
    assert test_generation._type_short("com.example.user.UserService") == "UserService"


# ===== _extract_test_class_name / _extract_scenarios / _infer_scenario_kind =====


_SAMPLE_TEST_CODE = """
package com.example.user;

import org.junit.jupiter.api.Test;

public class UserServiceTest {

    @Test
    void createUser_happyPath_savesAndSendsEmail() {}

    @Test
    void createUser_nullInput_throwsException() {}

    @Test
    public void createUser_emptyEmail_throwsException() {}
}
"""


def test_extract_test_class_name_returns_public_class() -> None:
    name = test_generation._extract_test_class_name(_SAMPLE_TEST_CODE)
    assert name == "UserServiceTest"


def test_extract_test_class_name_fallback_when_missing() -> None:
    name = test_generation._extract_test_class_name("// no class")
    assert name == "UnknownTest"


def test_extract_scenarios_finds_all_test_methods() -> None:
    scenarios = test_generation._extract_scenarios(_SAMPLE_TEST_CODE)
    names = {s.name for s in scenarios}
    assert names == {
        "createUser_happyPath_savesAndSendsEmail",
        "createUser_nullInput_throwsException",
        "createUser_emptyEmail_throwsException",
    }


def test_infer_scenario_kind_detects_keywords() -> None:
    assert test_generation._infer_scenario_kind("test_happyPath_works") == "happy"
    assert test_generation._infer_scenario_kind("test_nullInput_throws") == "null"
    assert test_generation._infer_scenario_kind("test_emptyList_returnsZero") == "empty"
    assert test_generation._infer_scenario_kind("test_boundaryMax_works") == "boundary"
    assert test_generation._infer_scenario_kind("test_invalidArg_throwsException") == "exception"


def test_infer_scenario_kind_default_happy() -> None:
    """알 수 없는 키워드 → 'happy' fallback."""
    assert test_generation._infer_scenario_kind("test_doesSomething") == "happy"


def test_extract_scenarios_kinds_inferred_correctly() -> None:
    scenarios = test_generation._extract_scenarios(_SAMPLE_TEST_CODE)
    by_name = {s.name: s.kind for s in scenarios}
    assert by_name["createUser_happyPath_savesAndSendsEmail"] == "happy"
    assert by_name["createUser_nullInput_throwsException"] == "null"
    # "emptyEmail" 안에 'empty' 키워드 — 'null' 키워드보다 우선 매칭 (코드의 if 순서대로)
    # 단 method 이름이 `_throwsException` 으로 끝나면 'exception' 키워드도 매칭됨.
    # 실제 동작: lower="createuser_emptyemail_throwsexception". "null" 안 들어있음 → "empty" 매칭.
    assert by_name["createUser_emptyEmail_throwsException"] == "empty"
