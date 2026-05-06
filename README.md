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
