# W8 — API 명세서 산출물 디자인 결정

작성: 2026-05-14
상태: 사전 디자인 + backend 응답 형식 확인 완료, 구현 진입 직전
관련: memory D22~D28, `src/ai_helper_ai/{routers,services,schemas}/spec*`, backend `/api/analyze/controllers`

## 배경

D8-B 결정으로 가이드 원래 순서(ERD → API → 테이블) 에서 **API 명세서 먼저(W8)** 로 swap. 이유: Controller 청크(W6-1C-2 완료) 만으로 산출 가능 — 입력 단일·LLM 1턴 가능, 빠른 가치 검증·이해관계자 데모 친화.

W7 의 단순 RAG vs Agent 추상화와 다름 — W8 은 **결정성 우선 산출물**. W5 의 "정형 우선, LLM fallback" 패턴 그대로 가져옴.

## 1. 출력 형식 — D22

### 결정: Markdown 표 + 정형 데이터 동시 노출

응답 schema:

```python
class SpecApiResponse(BaseModel):
    markdown: str                          # 사람용 산출물
    controllers: list[ControllerSpec]      # 정형 (미래 OpenAPI 변환·도구 활용 여지)
    generation_metadata: GenerationMetadata  # 추적성 (W7 패턴)
```

**왜 둘 다?** 클라이언트가:
- `markdown` 으로 사람이 보기
- `controllers` 정형으로 다른 도구 변환 가능 (OpenAPI 생성기·자동 클라이언트 코드 등)
- LLM 으로 markdown 직접 생성시키면 OpenAPI 마이그레이션 비용 ↑ — *중간에 Pydantic 정형 단계 박음*.

### `GenerationMetadata` — 추적성

W7 `stopped_reason` 패턴 일관:

```python
class GenerationMetadata(BaseModel):
    backend_calls: int                     # 호출 횟수
    llm_calls: int                         # LLM 호출 횟수 (controller 별 1회 가정)
    llm_fallback_used: bool                # 한 번이라도 fallback 됐나
    per_controller_fallback: dict[str, str]  # {controller_fqn: reason} — 어느 controller 가 왜 fallback
```

`reason` 표준 값: `"timeout"` / `"json_parse_error"` / `"inconsistent_with_struct"` / `"llm_error"`. 운영 로그 키 일관.

## 2. 입력 추출 방식 — D23

### 결정: backend `/api/analyze/controllers` 직접 호출

backend 응답 형식 (`AnalysisDtos.java` 확인):

```java
ControllerApiAnalysis(typeFqn, endpoints[])
EndpointAnalysis(fqId, httpMethod, path, parameters[], requestBody, responseType, consumes[], produces[])
EndpointParameter(name, type, in, required)
EndpointBody(type, required)
```

이게 *source of truth*. ai-service 측 `ControllerSpec` 은 이 응답을 1:1 매핑 + LLM 보강 필드 추가.

### Contract test — 응답 형식 drift 차단

backend 가 응답 형식 미세 변경 시 W8 깨짐. Pydantic 으로 응답 validate 하는 contract test 박음 — 형식 drift 즉시 감지.

## 3. 산출물 단위 + LLM 호출 단위 — D24

### 결정: 통합 명세서 1개 + LLM 호출은 controller 별

**산출물**: 한 markdown 에 모든 controller. Ctrl+F 검색 가능, anchor 목차 네비게이션.

**LLM 호출 분리**: controller 별 1회. 이유:
- (a) 전체 한 번에: 컨텍스트 폭발 + 긴 출력 환각 ↑ ❌
- (b) **controller 별**: 비용·환각 균형, 한 controller 의 endpoints 는 보통 같은 도메인이라 컨텍스트 활용 좋음 ✅
- (c) endpoint 별: N × endpoints — 비용 폭발

### Markdown 목차/anchor

```markdown
# API Specification

## Table of Contents
- [UserController](#usercontroller)
  - [POST /users — createUser](#post-users--createuser)
- [OrderController](#ordercontroller)
  - [POST /orders — createOrder](#post-orders--createorder)

## UserController
...
```

GitHub/IDE markdown anchor 자동 동작 — 큰 명세서도 탐색 가능. anchor 형식 sanity test 박음.

## 4. LLM 보강 스코프 — D25 (가장 짚을 점 많은 결정)

### Fallback rule

```python
def enhance_with_llm(controller: ControllerSpec) -> tuple[ControllerSpec, str | None]:
    try:
        enhanced = call_llm(controller, timeout=30)
        if not validate_llm_output(enhanced, controller):
            return controller, "inconsistent_with_struct"
        return enhanced, None
    except TimeoutError:
        return controller, "timeout"
    except json.JSONDecodeError:
        return controller, "json_parse_error"
    except Exception as e:
        logger.exception("LLM enhancement failed for %s", controller.name)
        return controller, "llm_error"
```

**핵심 원칙**: 정형 = absolute truth. LLM 이 모순값 만들면 *LLM 부분 통째 버림* (부분 합성 X).

### `validate_llm_output` — 정형 vs LLM 모순 검출

검사 항목 (LLM 이 정형 값 건드릴 가능성):
- `httpMethod` — 정형과 일치?
- `path` — 정형과 일치?
- `parameters[].name/type` — set 동일?
- `responseType` — 일치?

모순 1건이라도 발견 시 → `inconsistent_with_struct` fallback, 정형만 사용.

### LLM 보강 스코프 — 명시적 화이트리스트

```python
LLM_ENHANCEMENT_FIELDS = {
    "description",      # endpoint 한 줄 요약 (메서드명·path 에서 추론 가능, 환각 낮음)
    "param_purpose",    # 각 param 의 용도 (param 이름에서 추론 가능)
}
# 제외 (환각 위험 ↑):
# - use_case           : 코드에 없는 정보
# - response_example   : 응답 JSON 만들어내기
# - error_cases        : 코드 검증 없이 못 만듦
# - business_context   : 비즈니스 정책은 코드 외 source
```

운영 데이터 확보 후 (Phase 2) 단계적 확장. 1차 가치 검증은 안전한 보강만.

## 5. 진행 체크리스트 (구현 중 잊기 쉬운 디테일)

- [ ] `generation_metadata` 4개 필드(llm_calls/backend_calls/llm_fallback_used/per_controller_fallback) 응답 노출 — W7 stopped_reason 패턴 일관
- [ ] `validate_llm_output` — 정형 vs LLM 모순 시 정형 truth, LLM 보강 부분 통째 무시
- [ ] LLM 호출 단위 = controller 별 1회 (전체 X, endpoint 별 X)
- [ ] LLM 보강 스코프 = `description` + `param_purpose` 만 (use_case/response_example/error_cases 미포함)
- [ ] Markdown anchor — `## ControllerName` GitHub 자동 anchor 활용, 목차 링크 동작 확인
- [ ] Fallback 발생 시 log + 응답 메타 둘 다 — 운영 모니터링 가시성
- [ ] W7 corpus 다양성 한계 — design 문서에 "endpoint POST 만, 다양성 부족, 후속 dataset 확장 필요" 명시 (이 문서 §6)
- [ ] D26 운영 source 저장소 — W17 결정 명시 (SpecApiRequest.java_sources 가 1차 검증용, 운영 path 는 미정)

## 6. 평가 corpus 한계 — D28

1차 검증은 **W7 corpus 재사용** (`tests/eval/w7_corpus/` 의 UserController.java / OrderController.java).

**한계**:
- W7 .java 의 endpoint 는 `POST /users` (createUser) / `POST /orders` (createOrder) 두 개 — **POST 만, 다양성 부족**.
- GET/PUT/DELETE / `@PathVariable` / `@RequestParam` 다양성 / `consumes/produces` / 인증·권한 등 운영 시나리오 미커버.

**후속 (W8 Phase 2 또는 b3)**:
- W8 전용 dataset (`tests/eval/w8_corpus/`) — CRUD 풀세트 controller 1~2개 + 인증·권한 controller + 비표준 RPC 스타일.
- 측정 metric: 정형 정확성 (httpMethod/path/params) 100%, LLM 보강 fallback 비율, anchor 동작.

## 7. 운영 source 저장소 — D26 후속

`SpecApiRequest(java_sources: list[str])` 가 1차 가치 검증용 — 클라가 raw source 보냄.

운영 시: 사용자가 매번 source 안 보내고 *backend 가 인덱싱한 프로젝트의 controllers 자동 발견* 해야 자연스러움. 즉 backend 가:
- .java 파일 저장소 보유 (또는 git remote sync)
- `/api/analyze/controllers?project=X` 같은 endpoint
- ai-service `SpecApiRequest(project_id: str)` 또는 `SpecApiRequest(corpus_name: str)`

→ W17 운영화 시점 결정 (현재 backend 저장소 없음 — git 통합·인덱싱 시점 결정 필요).

## 8. 테스트 커버리지 계획

### Unit (`test_api_spec_service.py`) — backend/chat 모킹

- happy path — LLM 보강 적용, 모든 endpoint 에 description/param_purpose 채워짐
- LLM timeout → fallback, `per_controller_fallback["UserController"] == "timeout"`
- LLM JSON parse fail → `"json_parse_error"` fallback
- LLM 응답이 httpMethod 다른 값 → `"inconsistent_with_struct"` fallback, 정형만 반환
- backend HTTP fail → ValueError → router 가 400 변환
- markdown anchor 형식 sanity — `## UserController` 헤더 + 목차 anchor link

### Contract (`test_backend_controllers_contract.py`)

backend `/api/analyze/controllers` 응답 형식 검증 — Pydantic schema 로 parse. 실 backend 가용 시 e2e, 미가용 시 sample fixture.

### E2E (`test_api_spec.py`) — embedding 마커 X, Ollama 만 필요

W7 corpus 의 UserController.java / OrderController.java raw source 두 개를 SpecApiRequest 에 박아 호출. 응답 형식·markdown 헤더·controllers 정형 sanity. backend 미가용 시 monkey-patch (W7 b2 패턴 재사용).

## 9. 후속 진입

- **W9 ERD** — JPA `@Entity` + MyBatis SQL 의 INSERT/UPDATE/SELECT 테이블 + 관계.
- **W10 테이블 정의서** — ERD 와 묶임.
- **W8 Phase 2** — endpoint 다양성 dataset 확장 + 정형 정확성·fallback 비율 측정.
