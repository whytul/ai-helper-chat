# W14 — 단위 테스트 자동 생성 디자인 결정

작성: 2026-05-15
상태: 사전 디자인, 구현 진입 직전
관련: memory D66~D74, `src/ai_helper_ai/{routers/dev,services/dev/test_generation,schemas/test_generation}` + W3/W4/W5 정형 truth + W6 RAG

## 1. 배경 / 본질 — Phase 5 vs Phase 6 차이

가이드 W14 = Phase 6 첫 주차. **코드 변경 보조** — Phase 5 의 분석/문서 산출물과 본질 다름.

### Phase 5 vs Phase 6

| | Phase 5 (W11~13) | Phase 6 (W14~15) |
|---|---|---|
| 본질 | 분석/문서 산출물 | **코드 변경 보조** |
| 출력 | Markdown / Mermaid | **Java code** (W14) / 코드 패치 (W15) |
| LLM 환각 영역 | description 보강 (좁음) | **코드 본문** (넓음) |
| 검증 | 정형 truth 매칭 | **parse/compile/실 PASS** |
| Phase 4 정신 적용 | description 화이트리스트 | body 화이트리스트 (어려움 — body 자체가 LLM 출력) |

### W14 = 가이드 3 sub-feature 중 1차 가치 검증

- **단위 테스트 자동 생성** ⭐ (1차 — D66 b)
- JavaDoc 자동 생성 (Phase 2)
- 코드 리뷰 보조 (Phase 2)

분할 정당성: 1차 가치 검증 = 단위 테스트 (compile/PASS 가능 → 검증 명확). JavaDoc/리뷰 = LLM 자연어 (검증 약함) → 운영 데이터 후 일괄 도입.

## 2. D66 스코프 — (b) 단위 테스트만

**결정: W14 1차 = 단위 테스트만. JavaDoc + 코드 리뷰 Phase 2.**

### 분기 분석

| | 분량 | 검증 가능성 | 가치 우선순위 |
|---|---|---|---|
| (a) 3 endpoint 통째 | ~1500줄 | 한쪽 강 / 한쪽 약 | 통일 가치 약함 |
| **(b) 단위 테스트만** | ~600줄 | 명확 (parse 검증) | Phase 6 핵심 |
| (c) JavaDoc 먼저 | ~400줄 | 약 (자연어) | 가치 우선순위 ↓ |

### 분할 근거

- 가이드 W14 의 3 sub-feature 가 같은 매듭 본질적 이유 없음
- 1차 가치 = 단위 테스트 (compile/PASS 검증 가능)
- JavaDoc/리뷰 = 운영 데이터 후 환각률 측정 의존
- W8~W13 매듭 평균 600~800줄, (b) 가 적정 분량

## 3. D67 첫 단계 — 단위 테스트 (D66 묶음)

**결정: D66 (b) 와 같은 결정 — W14 1차 매듭의 본질이 단위 테스트.**

JavaDoc/리뷰는 W14 패턴 정착 후 빠르게 답습 (다음 매듭). 또는 운영 검증 마일스톤 (Phase 7 직전) 일괄.

## 4. D68 매핑 방식 — 정형 + LLM 하이브리드

**결정: (a) 정형 truth (method signature + call_edges) + LLM (test body + assertion).**

### 정형 truth 영역 (환각 0)

- **Target method signature** — fqId / parameter types / return type / throws (W3 JavaSourceAnalysis)
- **Annotations** — `@Service`, `@RestController` 등 (W5)
- **Call dependencies** — method body 에서 호출하는 다른 메서드 (W4 call_edges) → **Mockito @Mock 자동 setup**
- **Test imports** — JUnit 5 / AssertJ / Mockito (정형, 고정)

### LLM 영역 (환각 위험 — validate 가드)

- **Test method body** — 시나리오별 입력값 + 호출 + assertion
- **Test scenario** — happy path / null input / empty / boundary / exception
- **Assertion logic** — 의미 있는 검증 (단순 `assertNotNull` 회피)

### Phase 4 화이트리스트 확장

| Phase 4 단계 | LLM 영역 |
|---|---|
| W8 description | controller 의미 |
| W9 relationship description | entity 관계 의미 |
| W10 column description | 컬럼 의미 |
| **W14 test body + assertion** | **test 시나리오 + 입력값 + 검증** |

W14 의 LLM 영역이 W8~W12 보다 큼 — D70 parse 검증으로 환각 차단 핵심.

## 5. D69 Endpoint 위치 — ai-service /api/dev/test-gen

**결정: ai-service `/api/dev/test-gen`. Phase 5 일관성 + LLM 호출 책임 ai-service.**

### Router 분리

`/api/spec/*` = Phase 4/5 분석/문서 산출물 group
`/api/dev/*` = Phase 6 코드 변경 보조 group (신규)

본질 다름 — 별 router. `routers/dev.py` 신규, `main.py` 의 `include_router` 추가.

### URL 패턴

```
POST /api/dev/test-gen   — 단위 테스트 자동 생성 (W14)
# 후속 (Phase 2 또는 다음 매듭):
POST /api/dev/javadoc    — JavaDoc 생성 (W14 Phase 2)
POST /api/dev/review     — 코드 리뷰 (W14 Phase 2)
POST /api/dev/refactor   — 자율 리팩토링 (W15)
POST /api/dev/impact     — 변경 영향 분석 (W15)
```

## 6. D70 검증 — (d) backend /api/analyze/file (W3 parse) 재사용 ⭐

**결정: backend 변경 0. 기존 W3 endpoint 재사용해 LLM 출력 syntax 검증.**

### 분기 분석

| | backend 변경 | 검증 깊이 | 환각 차단 | 보안 위험 | 채택 |
|---|---|---|---|---|---|
| (i) compile endpoint 신규 (자료 권장) | ❌ 필요 | compile | 강 | sandbox 필요 | ❌ |
| (ii) 미커버 | ✅ X | 없음 | 약 | ✅ X | ❌ |
| **(d) parse 재사용** | **✅ X** | **parse** | **중** | **✅ X** | **✅** |

### 흐름

```python
async def _validate_test_syntax(test_code: str) -> tuple[bool, str | None]:
    """LLM 생성 test source → backend /api/analyze/file parse → syntax 검증.

    backend JavaParser 가 ParseProblemException 던지면 (HTTP 400) syntax invalid.
    """
    async with httpx.AsyncClient(...) as client:
        try:
            resp = await client.post("/api/analyze/file", json={"source": test_code})
            resp.raise_for_status()
            return True, None
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 400:
                return False, "parse_error"
            raise
```

### 환각 차단 범위

- ✅ JUnit annotation 누락 (`@Test` 없는 method)
- ✅ Brace mismatch
- ✅ Import 누락 / 잘못된 import
- ✅ method signature 깨짐 (parameter type 잘못)
- ✅ 잘못된 syntax (semicolon 누락 등)

### Compile 검증 한계 (Phase 2 부채)

parse 통과해도 compile fail 가능:
- target 클래스 메서드 시그니처 변경 (LLM 이 old signature 사용)
- type 불일치 (예: `String` 받는 메서드에 `Integer` 전달)
- 의존성 import 잘못

→ **운영 검증 마일스톤** (Phase 7 직전) 에서 compile/실 PASS 측정 도구 도입.

### Retry / fallback 정책

parse fail 시:
1. **retry 1회** — LLM 에 syntax error 피드백 전달 + 재생성
2. retry 도 fail → fallback: `parse_invalid` 메타 + LLM 원본 응답 포함 (사용자 수정 가능)

## 7. D71 LLM 보강 스코프

**결정: test method body + assertion + test fixture data (input values).**

### 보강 항목

| 항목 | 정형/LLM | validate |
|---|---|---|
| `@Test` annotation | 정형 (고정) | required |
| method 이름 (`test_{scenario}`) | LLM | syntax |
| input parameters | LLM (fixture) | type 매칭 |
| target method 호출 | 정형 (target.signature + LLM input) | call resolved |
| assertion | LLM | `assertThat` / `assertEquals` 패턴 매칭 |
| exception 검증 | LLM (옵션) | `assertThrows` 패턴 |

### 시나리오 자동 발견

LLM 에게 scenario list 도 요청:
- happy path (정상 입력 + 정상 결과)
- null input
- empty / boundary (size=0, max, min)
- exception (잘못된 입력 → throws)

각 scenario 별 1 test method → 1 target method 당 평균 3~5 test method.

## 8. D72 Mocking — Mockito @Mock 자동 setup

**결정: W4 call_edges 의 callees → 의존성 식별 → Mockito `@Mock` setup 자동.**

### 흐름

```python
# target = UserService.createUser
# W4 call_edges callees of target:
#   - UserValidator.validate
#   - UserRepository.save
#   - EmailService.sendWelcome

# 정형 추출:
dependencies = ["UserValidator", "UserRepository", "EmailService"]

# 생성된 test 패턴:
@ExtendWith(MockitoExtension.class)
class UserServiceTest {
    @Mock UserValidator userValidator;
    @Mock UserRepository userRepository;
    @Mock EmailService emailService;
    @InjectMocks UserService userService;

    @Test
    void createUser_happyPath_savesAndSendsEmail() {
        // LLM 보강: when/thenReturn + assertions
        ...
    }
}
```

### 정형 활용도

- callee 의 type → `@Mock` 선언
- target method 의 parameters → `@InjectMocks` 또는 constructor injection
- 환각 위험 0 (W4 정형 truth)

### Phase 2 부채

- Spring Boot `@WebMvcTest` / `@DataJpaTest` slice test 자동 발견
- `@SpringBootTest` 통합 테스트 (단위 테스트 본질과 다름 — 후속)

## 9. D73 평가 metric

**결정: 1차 — parse_valid_rate + assertion_present_rate + mockito_setup_correctness.**

```python
class TestGenerationEvalMetrics:
    parse_valid_rate: float          # D70 parse 통과 비율
    assertion_present_rate: float    # @Test 안에 assertion 1개 이상
    mockito_setup_correctness: float # 정답 @Mock set 과 일치율
    scenarios_per_method: float      # 평균 test method 수
    llm_fallback_rate: float         # parse fail → retry → fail 비율
    # Phase 2:
    # compile_pass_rate (compile 검증 도구 도입 시)
    # assertion_semantic_correctness (정성 평가)
    # test_coverage (line/branch coverage 측정 시)
```

### Tier 분포 (w14_dataset.json)

- Tier 1: 단순 method (UserValidator.validate — input 검증만) — 2~3 scenario
- Tier 2: 분기 method (UserService.createUser — 다중 dependency) — 3~5 scenario
- Tier 3: cross-domain (OrderService.createOrder — User 의존) — 4~6 scenario

## 10. D74 Phase 2 부채 — JavaDoc + 코드 리뷰

**결정: W14 1차 미커버. 운영 검증 마일스톤 (Phase 7 직전) 일괄 또는 별 매듭.**

### JavaDoc 자동 생성 (Phase 2)

- 입력: target method fqId + signature
- 출력: `/** @param ... @return ... */` JavaDoc
- 환각 영역: 비즈니스 의미 추론 (low risk — 정형 데이터 위주)
- Endpoint: `POST /api/dev/javadoc`

### 코드 리뷰 보조 (Phase 2)

- 입력: source code (변경 diff 또는 전체 파일)
- 출력: 자연어 리뷰 리포트 (anti-pattern, 개선 제안)
- 환각 영역: 가장 큼 (검증 약함)
- Endpoint: `POST /api/dev/review`

### 후속 매듭 순서 옵션

- (1) 운영 검증 마일스톤 (Phase 7 직전) 일괄 — 검증 명확
- (2) JavaDoc 먼저 (환각 작음), 리뷰 운영 후
- (3) 모두 Phase 2 통합

→ 1차 운영 검증 후 결정.

## 11. 진행 체크리스트 (Task #13~#17 매핑)

### Task #13 — Design 문서 (현재, in_progress)

- [x] D66~D74 박음
- [x] § 1 Phase 5 vs Phase 6 본질 비교
- [x] 부록 A 충돌 해소 (D70)

### Task #14 — Corpus 점검

- [ ] w7+w9 target method 후보 식별 (createUser/findByEmail/createOrder)
- [ ] dependency identification 검증 (call_edges aggregation)
- [ ] corpus 보강 필요 시 추가 (현재 충분 예상)

### Task #15 — Schema + Service + Router

- [ ] `schemas/test_generation.py`:
  - [ ] `TargetMethod` (fqId, parameters, return_type, throws)
  - [ ] `MockDependency` (type, fqId)
  - [ ] `GeneratedTest` (class_name, test_methods, mocks, full_source)
  - [ ] `TestScenario` (name, kind: happy/null/empty/exception)
  - [ ] `TestGenerationRequest` (target_method_fq_id, java_sources)
  - [ ] `TestGenerationResponse` (generated_test, scenarios, metadata)
  - [ ] `GenerationMetadata` (llm_calls, backend_calls, parse_valid, retry_count, ...)
- [ ] `services/dev/test_generation.py`:
  - [ ] target method signature 추출 (backend /api/analyze/file)
  - [ ] dependency identification (backend /api/analyze/call-graph + /callees aggregation)
  - [ ] LLM test 생성 (target + dependencies + scenarios)
  - [ ] D70 parse 검증 (backend /api/analyze/file with generated test)
  - [ ] retry on parse fail
  - [ ] Mockito @Mock setup 자동 합성
  - [ ] validate_llm_output (JUnit annotation/assertion 패턴)
- [ ] `routers/dev.py` 신규 + /test-gen
- [ ] `main.py` include_router(dev.router)

### Task #16 — Dataset + 테스트

- [ ] `tests/eval/w14_dataset.json` — Tier 1/2/3 target method + expected mock set
- [ ] `tests/test_test_generation_service_unit.py` — 정형 추출 / Mockito setup / validate unit
- [ ] `tests/test_test_generation.py` — e2e backend+LLM monkey-patch

### Task #17 — Memory + Commit + Push

- [ ] D66~D74 박음, "다음 시작점" W15 자율 리팩토링
- [ ] Phase 6 W14 추가, 14/17 (~82%)
- [ ] 단일 commit + push `feat/w14-test-generation`

## 12. 후속 진입

- **W15 자율 리팩토링 / 변경 영향 분석 / 버그 수정** — Phase 6 마지막. Agentic 기능 본격 활용.
- **W14 Phase 2 부채**:
  - JavaDoc 자동 생성 (운영 검증 후)
  - 코드 리뷰 보조 (운영 검증 후)
  - Compile 검증 도구 도입 (Phase 7 직전)
  - `@SpringBootTest` slice/통합 테스트 자동 분류
  - Assertion semantic correctness 정성 평가
  - test_coverage 측정 (line/branch)

## 부록 A — 충돌 해소 기록

### A.1 D70 검증 — (i) compile endpoint 신규 vs (d) parse 재사용

- **자료 권장**: (i) backend compile endpoint 신규 — 100% compile/PASS 보장
- **내 짚음**: (d) backend /api/analyze/file parse 재사용 — backend 변경 0
- **충돌 해소**: (d) 채택
- **근거**:
  - **W14 본질 ≠ 100% compile 보장 자동 test** — "정확한 test 제안" 이 1차 가치. 사용자가 IDE 에서 검증
  - **compile 검증의 실 비용**: classpath/sandbox/보안/build 환경 setup. backend RCE surface 위험
  - **parse 검증으로 환각의 90% 차단** — JUnit annotation/brace/import/syntax. compile fail (type 불일치 등) 은 Phase 2 부채
  - **backend 변경 0** — W4 부채 PR 같은 별 매듭 회피
  - **W3 자산 재사용 자연** — Phase 4 의 "정형 truth + LLM 보강" 정신 일관 (backend = 정형 truth provider)

### A.2 W14 스코프 — (a) 3 endpoint 통째 vs (b) 단위 테스트만

- **자료 짚음 + 권장**: (b) 단위 테스트만, JavaDoc/리뷰 Phase 2
- **근거**:
  - 분량 ~600줄 (W8~W13 매듭 범위 안), (a) 통째는 ~1500줄
  - 3 sub-feature 의 검증 가능성 차이 큼 (compile-able vs 자연어)
  - 1차 가치 검증 = 단위 테스트 (가장 명확)
  - JavaDoc/리뷰 = 운영 데이터 후 환각률 측정 의존
- 결정 채택. Phase 2 부채로 명시.

### A.3 Branch 전략

- 결정: `feat/phase5-w11` 위 분기 (W12/W13 일관, 4번째 sibling branch)
- 근거:
  - W14 가 W3/W4/W5/W6 자산 의존 — phase5-w11 안에 모두 포함
  - W4 부채 #13 closed (backend multi-file resolve) 는 e2e 실측 시점에 의존
  - unit/구현은 backend monkey-patch (W12/W13 패턴)
  - feat/w13-component-design 위에서 분기 시 W13 변경이 W14 PR 에 같이 묶임 — review 충돌
  - 5번째 sibling branch (feat/w14-test-generation) — 깨끗

## 부록 B — 산출물 예시 (Tier 2 UserService.createUser)

```java
package com.example.user;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

import com.example.notification.EmailService;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class UserServiceTest {

    @Mock UserValidator userValidator;
    @Mock UserRepository userRepository;
    @Mock EmailService emailService;

    @InjectMocks UserService userService;

    @Test
    void createUser_happyPath_validatesAndSavesAndSendsEmail() {
        UserDto dto = new UserDto("test@example.com", "Alice");
        User saved = new User();
        when(userRepository.save(...)).thenReturn(saved);

        User result = userService.createUser(dto);

        verify(userValidator).validate(dto);
        verify(userRepository).save(...);
        verify(emailService).sendWelcome(...);
        assertThat(result).isEqualTo(saved);
    }

    @Test
    void createUser_invalidEmail_throwsValidatorException() {
        UserDto dto = new UserDto("", "Alice");
        // validator 가 throw 하도록 stub
        when(...).thenThrow(new IllegalArgumentException("email is required"));

        assertThatThrownBy(() -> userService.createUser(dto))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

### 검증 흐름

1. LLM 생성 → 위 Java source string
2. ai-service → backend `/api/analyze/file` POST
3. backend JavaParser parse → 성공 → 응답 200
4. ai-service → `parse_valid=True` 메타 박음
5. mockito_setup_correctness 계산: 정답 mock set (`{UserValidator, UserRepository, EmailService}`) vs 추출된 mock set

W14 = Phase 6 첫 매듭. 다음 W15 자율 리팩토링 (Agentic 본격 활용).
