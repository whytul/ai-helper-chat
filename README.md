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

## 품질 가드 (로컬에서 실행)

망분리 환경에서도 동일하게 동작. 머지 전 `make check`만 통과하면 됨.

```bash
# 전체 가드
make check

# 부분만
make check-backend       # Java: ./gradlew check (test + spotless)
make check-ai-service    # Python: ruff lint + format + pytest
make check-secrets       # gitleaks

# 자동 포맷 정리
make fmt
```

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
