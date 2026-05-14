# ai-helper-ai

LLM 게이트웨이 (FastAPI). 프로젝트 전반 문서는 [루트 README](../README.md), 보안 항목은 [SECURITY_TODO.md](../SECURITY_TODO.md) 참고.

## 실행

```bash
uv sync
uv run uvicorn ai_helper_ai.main:app --port 8000
```

## 가드

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

또는 루트에서 `make check-ai-service`.

## Ollama 운영 setup — `num_ctx` 컨텍스트 윈도우

D9 `/api/ask` (budget 8K) 와 W7 `/api/agent` (budget 16K) 는 LLM 컨텍스트에 청크/tool 결과를 stuff 합니다. **Ollama OpenAI 호환 API(`/v1/chat/completions`) 는 `num_ctx` 옵션 미지원** — Modelfile 또는 env 로 모델 로드 컨텍스트를 미리 띄워야 stuff 한 컨텍스트가 잘리지 않습니다.

Ollama default `num_ctx` 는 보통 2048~4096 → 본 서비스의 budget(8K/16K) 보다 작아 *LLM 측에서 컨텍스트 앞쪽 잘림* → system 프롬프트 손상·답변 품질 ↓ 위험.

### 옵션 A — env (운영 권장)

Ollama 서버 시작 시 `OLLAMA_CONTEXT_LENGTH` 환경변수:

```bash
OLLAMA_CONTEXT_LENGTH=16384 ollama serve
```

또는 systemd unit / docker-compose env 에 박음.

### 옵션 B — Modelfile

커스텀 모델 등록 (영구):

```
FROM gemma4:e4b
PARAMETER num_ctx 16384
```

```bash
ollama create gemma4-e4b-16k -f Modelfile
# 이후 LLM_MODEL=gemma4-e4b-16k 로 사용
```

### 검증

```bash
curl -sS http://localhost:11434/api/show -d '{"name":"<모델명>"}' | jq '.parameters'
```

`num_ctx` 가 위 설정값으로 박혔는지 확인. parameters 에 안 보이면 default 사용 중.

## 운영 모니터링 — Agent 로그 키

W7 `/api/agent` 종료 시 `agent.completed` structured log 박힘. 운영 진입 시 로그 수집기(Loki/Elastic)·메트릭(Prometheus) 으로 다음 키 집계 권장:

| 키 | 의미 | 운영 시그널 |
|---|---|---|
| `agent_stopped_reason` | completed / max_iterations / tool_error / token_budget / invalid_tool_call / llm_error | `completed` 다수여야 건강. `tool_error` 비율 ↑ = backend 불안정 |
| `agent_iterations` | tool 호출 → 응답 사이클 횟수 | 평균 모니터링 — 너무 높으면 description 보강 또는 max 조정 |
| `agent_tool_call_count` | tool 호출 총 횟수 | iterations 와 함께 |
| `agent_tools_used` | 호출된 tool 이름 set | search_only / chain 활용 분포 |
| `agent_hallucinated_count` | 답변의 [N] 인용 중 환각 수 | ↑ = 모델 교체 신호 |

OpenTelemetry 메트릭 전환은 W17 (운영화) 단계. 현재는 logger 키 표준화만.
