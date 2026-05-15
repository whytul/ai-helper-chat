"""W14 단위 테스트 자동 생성 schema (docs/eval/W14_test_generation_design.md).

D68 정형 + LLM 하이브리드:
- 정형 (환각 0) — target method signature (W3), Mockito @Mock setup (W4 callees)
- LLM (환각 영역) — test body, assertion, scenario, fixture data

D70 (d) — backend `/api/analyze/file` parse 재사용으로 syntax 검증. compile 검증은
Phase 7 직전 운영 검증 마일스톤.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ScenarioKind = Literal["happy", "null", "empty", "boundary", "exception"]


class MockDependency(BaseModel):
    """Mockito `@Mock` 으로 자동 setup 할 의존성. W4 call_edges 의 callees aggregation 결과.

    fq_id 의 type 부분 (예: `com.example.user.UserRepository`) — Java import 와 `@Mock` 선언용.
    """

    type_fq_id: str  # 예: "com.example.user.UserRepository"
    type_short: str  # 예: "UserRepository"
    field_name: str  # 예: "userRepository" (camelCase, @Mock 필드명)


class TestScenario(BaseModel):
    """LLM 이 발견한 test scenario. W14 의 핵심 LLM 보강 영역."""

    name: str  # 예: "createUser_happyPath_savesAndSendsEmail"
    kind: ScenarioKind
    description: str = Field(default="", max_length=80)  # 짧은 설명 (LLM)


class GeneratedTest(BaseModel):
    """LLM 생성 test 산출물 — D70 parse 검증 후 박힘.

    full_source 는 컴파일 가능한 Java test 파일 전체 (package + imports + class).
    parse_valid=False 면 LLM 원본 보존 (사용자가 직접 수정 가능).
    """

    class_name: str  # 예: "UserServiceTest"
    target_class_fq_id: str  # 예: "com.example.user.UserService"
    target_method_name: str  # 예: "createUser"
    mocks: list[MockDependency]
    scenarios: list[TestScenario]
    full_source: str  # 전체 .java 소스 (parse 통과 시)
    parse_valid: bool
    parse_error: str | None = None  # parse fail 시 backend 응답 메시지


class TestGenerationRequest(BaseModel):
    """W14 입력 — target method fqId + 분석 컨텍스트 (java_sources).

    target_method_fq_id 형식: `pkg.Type.method` (W4 fqId 와 동일). overload 다중 시
    1차는 첫 매칭만 처리 (Phase 2 부채).
    """

    target_method_fq_id: str
    java_sources: list[str] = Field(min_length=1)


class GenerationMetadata(BaseModel):
    llm_calls: int = 0
    backend_calls: int = 0
    parse_retry_count: int = 0  # parse fail 시 retry 횟수 (max 1)
    parse_valid: bool = False
    mocks_identified: int = 0
    scenarios_generated: int = 0
    llm_fallback_used: bool = False  # LLM 호출 자체 실패 시


class TestGenerationResponse(BaseModel):
    generated_test: GeneratedTest
    generation_metadata: GenerationMetadata
