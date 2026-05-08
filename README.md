# ai-helper

> ⚠️ **NOT PRODUCTION READY** — 인증·인가가 구현되어 있지 않습니다. 외부 노출 전 [`SECURITY_TODO.md`](./SECURITY_TODO.md)의 모든 항목을 처리하세요.

SI 산출물 자동 생성 + 개발 보조 LLM 플랫폼. 자세한 설계는 `SI_LLM_구축_가이드_1.md` 참고.

## 구성

- `backend/` — Spring Boot (Java 21). 비즈니스 / 인증(예정) / 코드 분석 (JavaParser, 예정)
- `ai-service/` — FastAPI (Python 3.12, uv). LLM 게이트웨이 / RAG·Agent (예정)
- 모델 서빙: 현재 Ollama (`gemma4:e4b`), 추후 vLLM + Gemma 4 26B

## 개발 실행

```bash
# AI service (포트 8000)
cd ai-service && uv run uvicorn ai_helper_ai.main:app --port 8000

# Backend (포트 8080)
cd backend && ./gradlew bootRun

# 풀체인 호출
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -H "X-User-Id: alice" \
  -d '{"message":"안녕"}'
```

## DB (Postgres + Flyway)

backend 는 PostgreSQL 16 에 분석 결과를 영속화한다. 스키마는 Flyway 가 관리 — `backend/src/main/resources/db/migration/V*.sql`.

### 로컬 실행

```bash
docker compose up -d postgres        # 한 번만 (포트 5432, 볼륨 ai-helper-pgdata)
cd backend && ./gradlew bootRun       # Spring 부팅 시 Flyway 가 V1+ 자동 적용
```

### 테스트 datasource

현재 단계의 단위 테스트는 datasource 를 요구하지 않음 (분석 모듈은 in-memory). `@SpringBootTest` 기반 컨텍스트 로드 테스트는 의도적으로 **미도입** — JPA repository 테스트가 실제로 필요해지는 영속화 layer 단계에서 testcontainers 를 도입할 예정. 그때 망분리 (Docker 가능/금지) 시나리오 분기 가이드도 같이 박힘.

## 품질 가드 (로컬에서 실행)

망분리 환경에서도 동일하게 동작. 머지 전 `make check`만 통과하면 됨.

```bash
# 전체 가드
make check

# 부분만
make check-backend       # Java: ./gradlew check (test + integrationTest + spotless)
make check-ai-service    # Python: ruff lint + format + pytest
make check-secrets       # gitleaks

# 자동 포맷 정리
make fmt
```

### 테스트 레인 (backend)

backend 는 두 레인으로 분리. 분류 기준은 **외부 자원이 필요한가** 하나:

| 레인 | 위치 | 도구 | 무엇을 검증 |
|---|---|---|---|
| **단위** (`./gradlew :test`) | `backend/src/test/java/...` | JUnit + AssertJ + Mockito (`spring-boot-starter-test` 번들) | in-memory only — 분석 모듈(JavaSourceAnalyzer / CallGraphExtractor / MyBatisDynamicSqlFlattener / SqlAnalyzer 등). Spring 컨텍스트 / DB / HTTP 의존 0. |
| **통합** (`./gradlew :integrationTest`) | `backend/src/integrationTest/java/...` | + **MockWebServer** (HTTP 계약), + **Testcontainers** (#11 도입 시 — JPA repository / Flyway) | 외부 자원 띄움 — 현재: HTTP wiring(`HttpSqlInferenceFallbackTest`). 다음: JPA repository / Flyway 마이그레이션 정합성. |

**강제력**: `mockwebserver` / `testcontainers` 의존성은 `integrationTestImplementation`에만 들어감 → 단위 레인에서 import 시도하면 컴파일 에러. 정책이 디렉토리 구조로 박혀있어서 next time 무의식적 산발 차단.

`./gradlew check` 는 두 레인 + spotless 모두 호출. 빠른 피드백을 원하면 `./gradlew :test` (단위만, 외부 자원 0) 단독 실행.

**LLM 품질 검증은 별도 영역** — Phase 8 (DeepEval/RAGAS) 에서 다룸. 현재 두 레인에서 다루는 건 코드 정확성과 wiring 정합성까지.

**필요한 도구**
- Java 21, Gradle wrapper (`./gradlew`로 자동)
- [uv](https://docs.astral.sh/uv/) (Python)
- [gitleaks](https://github.com/gitleaks/gitleaks) (`brew install gitleaks` 또는 단일 바이너리)

**선택: pre-commit 훅** — 커밋 전 빠른 가드 자동 실행
```bash
pip install pre-commit && pre-commit install
```

**선택: GitHub Actions** — github.com 접근 가능한 환경 한정. `.github/workflows/`에 워크플로우 정의되어 있음. 망분리 환경에선 무시하고 사내 CI(Jenkins/GitLab 등)에서 `make check` 호출.

## OpenTelemetry

로컬: 콘솔 익스포터 항상 ON, 외부 의존성 0.
OTLP 엔드포인트로 보내려면:
- backend: `MANAGEMENT_OTLP_TRACING_ENDPOINT=http://collector:4318/v1/traces`
- ai-service: `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318`
완전 비활성: ai-service만 `OTEL_SDK_DISABLED=true` 지원.

## 환경 변수 정리

| 변수 | 사용처 | 기본값 | 설명 |
|---|---|---|---|
| `LLM_BASE_URL` | ai-service | `http://localhost:11434/v1` | LLM 엔드포인트 (OpenAI compat) |
| `LLM_MODEL` | ai-service | `gemma4:e4b` | 모델명 |
| `LLM_API_KEY` | ai-service | `ollama` | API 키 (Ollama는 더미 OK) |
| `LLM_TIMEOUT_S` | ai-service | `60` | LLM 호출 타임아웃(초) |
| `APP_HOST` | ai-service | `0.0.0.0` | 바인드 호스트 |
| `APP_PORT` | ai-service | `8000` | 바인드 포트 |
| `AI_SERVICE_BASE_URL` | backend | `http://localhost:8000` | ai-service 위치 |
| `AI_SERVICE_TIMEOUT_MS` | backend | `60000` | ai-service 호출 타임아웃(ms) |
| `AI_SERVICE_DEFAULT_MODEL` | backend | `gemma4:e4b` | 기본 모델명 |
| `SPRING_DATASOURCE_URL` | backend | `jdbc:postgresql://localhost:5432/aihelper` | DB JDBC URL |
| `SPRING_DATASOURCE_USERNAME` | backend | `aihelper` | DB user |
| `SPRING_DATASOURCE_PASSWORD` | backend | `aihelper` | DB password |
| `OTEL_TRACING_SAMPLING` | backend | `1.0` | 트레이스 샘플링 비율 |
| `MANAGEMENT_OTLP_TRACING_ENDPOINT` | backend | (unset) | 셋 시 OTLP 활성 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | ai-service | (unset) | 셋 시 OTLP 활성 |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | ai-service | (unset) | 트레이스 전용 OTLP 엔드포인트 |
| `OTEL_SDK_DISABLED` | ai-service | `false` | `true` 시 OTel 완전 비활성 |

## 아키텍처

```
[클라이언트]
    │  POST /api/chat (X-User-Id, X-Request-Id)
    ▼
[backend  :8080]                  ← Spring Boot 3.4.5, Java 21
    │  비즈니스 / 컨텍스트(MDC) / OTel 자동 계측 / RestClient
    │  POST /api/chat (+ traceparent)
    ▼
[ai-service :8000]                ← FastAPI 0.115+, Python 3.12 (uv)
    │  LLM 게이트웨이 / contextvars / OTel SDK / httpx
    │  POST /v1/chat/completions
    ▼
[Ollama   :11434]                 ← gemma4:e4b (운영 시 vLLM + 26B로 교체)
```
