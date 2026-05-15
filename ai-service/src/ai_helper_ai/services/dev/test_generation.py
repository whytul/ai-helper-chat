"""W14 단위 테스트 자동 생성 service (docs/eval/W14_test_generation_design.md).

flow:
1. backend `/api/analyze/call-graph` 호출 → edges 응답 (W4 부채 #13 closed 의존).
2. ai-service 측 정규식 파싱으로 target method signature 추출 (backend N+1 회피).
3. W4 call_edges 의 callees 중 caller=target → mock 대상 type 추출.
4. LLM call — Java test source 생성 (target + mocks + scenarios).
5. D70 — backend `/api/analyze/file` parse 재사용으로 syntax 검증.
6. retry 1회 (parse fail 시 syntax error 피드백 + 재생성).
7. test code 에서 scenario list 추출 (정규식 @Test method 추출).

D68 정형 truth (signature + W4 callees) + LLM (body/assertion/scenario/fixture).
D70 (d) parse 검증 — backend 변경 0.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from ai_helper_ai.config import settings
from ai_helper_ai.llm.client import get_client
from ai_helper_ai.schemas.test_generation import (
    GeneratedTest,
    GenerationMetadata,
    MockDependency,
    TestGenerationRequest,
    TestGenerationResponse,
    TestScenario,
)

logger = logging.getLogger(__name__)

_LLM_TIMEOUT_S = 60.0  # Java code 생성 — W11/W12 description 보다 큼
_RETRY_MAX = 1  # D70 parse fail 시 retry

# 정규식 — Java source 의 method signature / annotation 추출.
_PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
_TOP_LEVEL_TYPE_RE = re.compile(
    r"^\s*public\s+(?:abstract\s+|final\s+)?(class|interface|enum|record)\s+(\w+)",
    re.MULTILINE,
)
_TEST_METHOD_RE = re.compile(
    r"@Test[\s\S]*?(?:void|public\s+void)\s+(\w+)\s*\(", re.MULTILINE
)


# ===== Backend =====


async def _analyze_call_graph(sources: list[str]) -> list[dict[str, Any]]:
    """W4 multi-file resolve → edges 응답. W12/W13 패턴 일관."""
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s * 3,
    ) as client:
        resp = await client.post("/api/analyze/call-graph", json={"sources": sources})
        resp.raise_for_status()
        return resp.json().get("edges", [])


async def _validate_test_parse(test_code: str) -> tuple[bool, str | None]:
    """D70 (d) — backend `/api/analyze/file` parse 재사용. syntax 검증.

    ParseProblemException → backend 400 응답. 다른 5xx 는 raise (운영 fail-fast).
    """
    async with httpx.AsyncClient(
        base_url=settings.backend_base_url,
        timeout=settings.backend_timeout_s,
    ) as client:
        try:
            resp = await client.post("/api/analyze/file", json={"source": test_code})
            resp.raise_for_status()
            return True, None
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                # backend 의 PARSE_ERROR 메시지 (GlobalExceptionHandler).
                try:
                    detail = e.response.json().get("detail", "parse_error")
                except Exception:
                    detail = "parse_error"
                return False, str(detail)
            raise


# ===== Source 파싱 (ai-service 측, backend N+1 회피) =====


def _find_source_for_class(
    sources: list[str], type_fq_id: str
) -> str | None:
    """target class fq_id 의 source 검색. package + 클래스명 매칭."""
    target_pkg, target_cls = type_fq_id.rsplit(".", 1)
    for src in sources:
        pkg_m = _PACKAGE_RE.search(src)
        type_m = _TOP_LEVEL_TYPE_RE.search(src)
        if not pkg_m or not type_m:
            continue
        if pkg_m.group(1) == target_pkg and type_m.group(2) == target_cls:
            return src
    return None


def _extract_method_signature(source: str, method_name: str) -> str | None:
    """source 에서 method 선언 line (signature) 추출. 첫 매칭만 (overload 미커버 — Phase 2)."""
    # signature pattern: 접근 modifier + return type + method_name(...)
    sig_re = re.compile(
        rf"^\s*(public|private|protected)?\s*\S+\s+{re.escape(method_name)}\s*\([^)]*\)",
        re.MULTILINE,
    )
    m = sig_re.search(source)
    return m.group(0).strip() if m else None


# ===== Mock identification =====


def _camel_case(type_short: str) -> str:
    """UserRepository → userRepository (@Mock field name)."""
    if not type_short:
        return type_short
    return type_short[0].lower() + type_short[1:]


def _fq_to_type(fq_id: str) -> str:
    """method fqId → type fqId. `pkg.Type.method` → `pkg.Type`."""
    return fq_id.rsplit(".", 1)[0] if "." in fq_id else fq_id


def _type_short(type_fq: str) -> str:
    """`pkg.Type` → `Type`."""
    return type_fq.rsplit(".", 1)[-1] if "." in type_fq else type_fq


def _identify_mocks(
    edges: list[dict[str, Any]], target_fq_id: str
) -> list[MockDependency]:
    """target method 의 callees 중 type 별 unique mock 대상 추출.

    resolved 만 — unresolved (?.X.method) 는 mock 대상 식별 불가 (Phase 2 부채).
    같은 type 의 여러 method 호출 → 1 mock.
    """
    seen_types: set[str] = set()
    mocks: list[MockDependency] = []
    target_type = _fq_to_type(target_fq_id)

    for raw in edges:
        if raw.get("callerFqId") != target_fq_id:
            continue
        if not raw.get("resolved", False):
            continue
        callee_type = _fq_to_type(raw.get("calleeFqId", ""))
        # self-call 제외 (target type 자신의 다른 메서드)
        if callee_type == target_type:
            continue
        # JDK 등 외부 제외 — package 가 java/javax 시작
        if callee_type.startswith("java.") or callee_type.startswith("javax."):
            continue
        if callee_type in seen_types:
            continue
        seen_types.add(callee_type)
        type_short = _type_short(callee_type)
        mocks.append(
            MockDependency(
                type_fq_id=callee_type,
                type_short=type_short,
                field_name=_camel_case(type_short),
            )
        )
    return mocks


# ===== LLM test generation =====


def _build_test_generation_prompt(
    target_fq_id: str,
    target_signature: str | None,
    target_source: str | None,
    mocks: list[MockDependency],
    feedback: str | None = None,
) -> str:
    target_pkg, target_cls_method = target_fq_id.rsplit(".", 1)
    target_pkg, target_cls = target_pkg.rsplit(".", 1) if "." in target_pkg else ("", target_pkg)

    mock_lines = (
        "\n".join(
            f"  - @Mock {m.type_short} {m.field_name};  // import {m.type_fq_id}"
            for m in mocks
        )
        or "  (no mock dependencies — pure unit test)"
    )

    body = (
        "당신은 Java 단위 테스트 작성 어시스턴트입니다. JUnit 5 + AssertJ + Mockito 패턴.\n\n"
        f"Target method: {target_fq_id}\n"
        f"Target class: {target_cls}\n"
        f"Target package: {target_pkg}\n"
        + (f"Signature: {target_signature}\n" if target_signature else "")
        + (f"\nTarget source:\n```java\n{target_source}\n```\n" if target_source else "")
        + f"\nMock dependencies (정형 truth, @Mock 자동 setup):\n{mock_lines}\n\n"
        "다음 규칙을 따라 Java test 파일 전체 (package + imports + class) 를 출력하세요:\n"
        "1. JUnit 5 (org.junit.jupiter.api.Test) + AssertJ (org.assertj.core.api.Assertions) + Mockito\n"  # noqa: E501
        "2. @ExtendWith(MockitoExtension.class) 클래스 어노테이션\n"
        "3. 각 mock 은 @Mock 필드, target 은 @InjectMocks 필드\n"
        "4. test method 명: `{target_method}_{scenario}_{expectation}` 패턴 (예: createUser_happyPath_savesAndSendsEmail)\n"  # noqa: E501
        "5. 다음 시나리오 포함 (의미 있는 것만):\n"
        "   - happy path (정상 입력 → 정상 결과)\n"
        "   - null input (null 받으면 어떻게)\n"
        "   - empty / boundary (빈 값, 0, 최대값)\n"
        "   - exception (잘못된 입력 → throws)\n"
        "6. AssertJ assertThat / assertThatThrownBy 사용\n"
        "7. Mockito when/thenReturn / verify 사용\n"
        "8. 코드에 없는 비즈니스 컨텍스트 추측 X — 의존성 / 메서드명에서 자연스러운 의미만\n\n"
        "응답은 ```java ... ``` 코드 블록 안에 Java 파일 전체. 다른 텍스트 X.\n"
    )

    if feedback:
        body += (
            "\n## 이전 응답 syntax error 피드백\n"
            f"{feedback}\n"
            "위 에러를 고친 정확한 Java syntax 로 재생성하세요.\n"
        )
    return body


async def _call_llm_test_generation(
    target_fq_id: str,
    target_signature: str | None,
    target_source: str | None,
    mocks: list[MockDependency],
    feedback: str | None = None,
) -> tuple[str, bool]:
    """LLM 호출 → Java test source string.

    Returns: (source_code, llm_failed). 실패 시 ("", True).
    """
    prompt = _build_test_generation_prompt(
        target_fq_id, target_signature, target_source, mocks, feedback
    )
    try:
        client = get_client()
        resp = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": "당신은 Java 단위 테스트 작성 어시스턴트입니다."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            timeout=_LLM_TIMEOUT_S,
        )
    except Exception as e:
        logger.warning("test_generation: LLM call failed: %s", e)
        return "", True

    content = resp.choices[0].message.content or ""
    # ```java ... ``` 코드 블록 추출
    code_block = re.search(r"```(?:java)?\s*([\s\S]*?)```", content)
    if code_block:
        return code_block.group(1).strip(), False
    # fallback: 전체 content 가 source 인 경우 (코드 블록 마커 없음)
    return content.strip(), False


# ===== Test metadata 추출 =====


def _extract_test_class_name(test_code: str) -> str:
    """test source 에서 public class 이름 추출. fallback: "Unknown"."""
    m = _TOP_LEVEL_TYPE_RE.search(test_code)
    return m.group(2) if m else "UnknownTest"


def _extract_scenarios(test_code: str) -> list[TestScenario]:
    """@Test method 들의 이름 → TestScenario list. kind 는 method 명에서 추론."""
    scenarios: list[TestScenario] = []
    for m in _TEST_METHOD_RE.finditer(test_code):
        name = m.group(1)
        kind = _infer_scenario_kind(name)
        scenarios.append(TestScenario(name=name, kind=kind, description=""))
    return scenarios


def _infer_scenario_kind(method_name: str) -> str:
    """method 명 → ScenarioKind. fallback "happy"."""
    lower = method_name.lower()
    if "null" in lower:
        return "null"
    if "empty" in lower or "blank" in lower:
        return "empty"
    if "boundary" in lower or "max" in lower or "min" in lower or "zero" in lower:
        return "boundary"
    if "throw" in lower or "exception" in lower or "invalid" in lower or "fail" in lower:
        return "exception"
    return "happy"


# ===== Entry =====


async def generate_unit_test(req: TestGenerationRequest) -> TestGenerationResponse:
    """W14 entry — target method 단위 테스트 자동 생성.

    Raises:
        ValueError: backend 호출 실패 (5xx, timeout, parse 검증 외 fail) — router 가 400 매핑.
    """
    meta = GenerationMetadata()

    target_fq_id = req.target_method_fq_id
    target_type = _fq_to_type(target_fq_id)
    target_method = target_fq_id.rsplit(".", 1)[-1] if "." in target_fq_id else target_fq_id

    # 1. backend call-graph 분석 → edges 응답.
    try:
        edges = await _analyze_call_graph(req.java_sources)
    except (httpx.HTTPError, httpx.TimeoutException) as e:
        raise ValueError(f"backend call-graph failed: {e}") from e
    meta.backend_calls = 1

    # 2. target source 검색 → signature 추출 (ai-service 정규식).
    target_source = _find_source_for_class(req.java_sources, target_type)
    target_signature = (
        _extract_method_signature(target_source, target_method) if target_source else None
    )

    # 3. mock dependencies (W4 callees aggregation).
    mocks = _identify_mocks(edges, target_fq_id)
    meta.mocks_identified = len(mocks)

    # 4. LLM test 생성 + retry on parse fail (D70).
    test_code = ""
    parse_valid = False
    parse_error: str | None = None
    feedback: str | None = None
    for attempt in range(_RETRY_MAX + 1):
        test_code, llm_failed = await _call_llm_test_generation(
            target_fq_id, target_signature, target_source, mocks, feedback
        )
        meta.llm_calls += 1
        if llm_failed:
            meta.llm_fallback_used = True
            break

        # D70 parse 검증.
        try:
            parse_valid, parse_error = await _validate_test_parse(test_code)
            meta.backend_calls += 1
        except (httpx.HTTPError, httpx.TimeoutException) as e:
            raise ValueError(f"backend parse validation failed: {e}") from e

        if parse_valid:
            break
        # parse fail → retry with feedback (max 1).
        if attempt < _RETRY_MAX:
            meta.parse_retry_count += 1
            feedback = f"이전 응답 syntax error: {parse_error}"
            logger.info(
                "test_generation: parse fail attempt %d/%d, retrying with feedback",
                attempt + 1,
                _RETRY_MAX + 1,
            )

    meta.parse_valid = parse_valid

    # 5. scenarios 추출 (정규식).
    scenarios = _extract_scenarios(test_code)
    meta.scenarios_generated = len(scenarios)

    # 6. 응답 합성.
    test_class_name = _extract_test_class_name(test_code) if test_code else f"{_type_short(target_type)}Test"  # noqa: E501

    generated = GeneratedTest(
        class_name=test_class_name,
        target_class_fq_id=target_type,
        target_method_name=target_method,
        mocks=mocks,
        scenarios=scenarios,
        full_source=test_code,
        parse_valid=parse_valid,
        parse_error=parse_error if not parse_valid else None,
    )

    return TestGenerationResponse(generated_test=generated, generation_metadata=meta)
