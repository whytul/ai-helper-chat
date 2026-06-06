# ai-helper-chat

> ⚠️ **NOT PRODUCTION READY** — 인증·인가가 구현되어 있지 않습니다. 외부 노출 전 [`SECURITY_TODO.md`](./SECURITY_TODO.md)의 모든 항목을 처리하세요.

문서 기반 RAG 챗봇. 마크다운 문서 corpus 를 인덱싱하고, 하이브리드 검색 + (선택) 리랭킹으로 근거(citation)와 함께 답하는 챗봇이다.

`whytul/ai-helper` (SI 산출물 자동 생성 플랫폼) 에서 fork. RAG·Agent·임베딩·리랭커·SSE 인프라를 답습하고 산출물 platform 자산은 걷어냈다. fork 설계 근거는 [`docs/design/W_chatbot_fork_design.md`](./docs/design/W_chatbot_fork_design.md).

## 구성

- `ai-service/` — FastAPI (Python 3.12, uv). LLM 게이트웨이 / RAG·Agent / 임베딩·리랭킹
- `ai-helper-ui/` — React + Vite + Tailwind. SSE 스트리밍 답변 + citation 카드
- 벡터 DB: Qdrant (hybrid: dense bge-m3 + sparse)
- 모델: 임베딩 `BAAI/bge-m3`, 리랭커 `BAAI/bge-reranker-v2-m3`, LLM 은 현재 Ollama (`gemma4:e4b`), 추후 vLLM

## 개발 실행

```bash
# 0) 벡터 DB
docker compose up -d qdrant            # 포트 6333(REST)/6334(gRPC), 볼륨 ai-helper-qdrant-data

# 1) AI service (포트 8000)
cd ai-service && uv run uvicorn ai_helper_ai.main:app --port 8000

# 2) UI (포트 5173)
cd ai-helper-ui && npm install && npm run dev
```

### 문서 인덱싱 → 질의

```bash
# 마크다운 문서 인덱싱 (docs 컬렉션)
curl -X POST http://localhost:8000/api/index \
  -H "Content-Type: application/json" \
  -d '{"collection":"docs","items":[{"id":"doc:guide.md#1","text":"# 제목\n본문..."}]}'

# RAG 질의 (citation 동봉)
curl -X POST http://localhost:8000/api/ask \
  -H "Content-Type: application/json" \
  -H "X-User-Id: alice" \
  -d '{"collection":"docs","query":"설치 방법은?","rerank":false}'
```

## API (ai-service)

| 엔드포인트 | 용도 |
|---|---|
| `GET /health` | 헬스체크 |
| `POST /api/chat` | LLM 게이트웨이 (OpenAI 호환 프록시) |
| `POST /api/embed` | bge-m3 임베딩 |
| `POST /api/index` | 문서 인덱싱 (Markdown H1/H2/H3 청킹) |
| `POST /api/search` | 하이브리드 검색 (dense+sparse fusion, 선택 rerank) |
| `POST /api/ask` | RAG — 근거(citation) 동봉 답변, 선택 rerank |
| `POST /api/agent` | Agent loop — `search_doc` tool 사용 |

## 품질 가드 (로컬에서 실행)

망분리 환경에서도 동일하게 동작. 머지 전 `make check`만 통과하면 됨.

```bash
make check               # 전체 가드
make check-ai-service    # ruff lint + format + pytest
make check-secrets       # gitleaks
make fmt                 # 자동 포맷 정리
```

ai-service 테스트 레인: `uv run pytest` 가 단위 테스트. qdrant/embedding 등 외부 자원이 필요한 테스트는 마커로 분리되어 기본 실행에서 deselect 된다.

**LLM 품질 검증은 별도 영역** — 현재 가드가 다루는 건 코드 정확성까지.

**필요한 도구**
- [uv](https://docs.astral.sh/uv/) (Python)
- Node 20+ (UI)
- [gitleaks](https://github.com/gitleaks/gitleaks) (`brew install gitleaks` 또는 단일 바이너리)

**선택: pre-commit 훅** — 커밋 전 빠른 가드 자동 실행
```bash
pip install pre-commit && pre-commit install
```

## OpenTelemetry

로컬: 콘솔 익스포터 항상 ON, 외부 의존성 0.
OTLP 엔드포인트로 보내려면 `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318` 설정.
완전 비활성: `OTEL_SDK_DISABLED=true`.

## 환경 변수

| 변수 | 기본값 | 설명 |
|---|---|---|
| `LLM_BASE_URL` | `http://localhost:11434/v1` | LLM 엔드포인트 (OpenAI 호환) |
| `LLM_MODEL` | `gemma4:e4b` | 모델명 |
| `LLM_API_KEY` | `ollama` | API 키 (Ollama 는 더미 OK) |
| `LLM_TIMEOUT_S` | `120` | LLM 호출 타임아웃(초) |
| `APP_HOST` | `0.0.0.0` | 바인드 호스트 |
| `APP_PORT` | `8000` | 바인드 포트 |
| `QDRANT_HOST` | `localhost` | Qdrant 호스트 |
| `QDRANT_PORT` | `6333` | Qdrant REST 포트 |
| `QDRANT_GRPC_PORT` | `6334` | Qdrant gRPC 포트 |
| `QDRANT_USE_GRPC` | `true` | gRPC 사용 (upsert/search 빠름) |
| `QDRANT_API_KEY` | (unset) | 운영 시 token, dev 는 unset |
| `QDRANT_AUTO_ENSURE` | `true` | startup 시 컬렉션 spec ensure |
| `BGE_RERANKER_MODEL_PATH` | `BAAI/bge-reranker-v2-m3` | 리랭커 모델 경로/ID |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | (unset) | 셋 시 OTLP 활성 |
| `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` | (unset) | 트레이스 전용 OTLP 엔드포인트 |
| `OTEL_SDK_DISABLED` | `false` | `true` 시 OTel 완전 비활성 |

## 아키텍처

```
[브라우저]  ai-helper-ui (React/Vite, 포트 5173)
    │  POST /api/ask  (SSE 스트리밍, X-User-Id / X-Request-Id)
    ▼
[ai-service :8000]                ← FastAPI, Python 3.12 (uv)
    │  RAG·Agent / contextvars / OTel SDK / httpx
    │  ├─ Qdrant (hybrid: dense bge-m3 + sparse)  :6333/6334
    │  ├─ bge-reranker-v2-m3 (선택)
    │  └─ POST /v1/chat/completions
    ▼
[Ollama   :11434]                 ← gemma4:e4b (운영 시 vLLM 으로 교체)
```
