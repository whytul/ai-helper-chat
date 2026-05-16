# D11 — SSE 스트리밍 디자인 결정

작성: 2026-05-15
상태: W17 runtime fix 1차 완료 후 진입 (phase7_milestone_results.md §5.2 결정)
관련: memory D101~D109, `src/ai_helper_ai/services/{ask_service,agent}/*` + `routers/{ask,agent}.py`

## 1. 배경 / 본질 — W17 fix 후도 응답 시간 22~87s

phase7_milestone_results.md §3.3 발견:
- W17 fix (timeout env + max_tokens) 후도 응답 시간 22~87s
- 사용자 체감 부담 ↑ — UI 가 30~90s 응답 기다리면 UX 차단

D11 본질 — **응답 총 시간은 변화 X (LLM 호출 시간 그대로), 사용자 체감 시간 ↓ (TTFB 0.5s)**. SSE 가 응답 일부 먼저 보내 사용자가 wait 안 함.

### D11 (이전 결정) — 시점 = "W7 진입 또는 prototype 실측정 후"

phase7_milestone_results.md §5.2 = "W17 fix 후 + 운영 진입 직전 = **지금**". D11 결정 시점 도달.

## 2. D101 Scope — (b) ask + agent 만

**결정: SSE 적합한 1차 endpoint 만. spec/dev 는 Phase 2.**

### 분기 분석

| Endpoint | SSE 적합성 | 1차 |
|---|---|---|
| **/api/ask** (D9) | ⭐⭐⭐ token-level streaming, 실시간 대화 | ✅ |
| **/api/agent** (W7) | ⭐⭐⭐ token + tool_call event | ✅ |
| /api/spec/* | ⭐ progress event 가치 (token streaming X) | Phase 2 |
| /api/dev/* | ⭐ 동일 | Phase 2 |

### spec/dev 의 진짜 fix path = W17 parallel LLM (이미 완료)

spec/dev 의 본질 = 단일 markdown 응답. SSE 의 가치는 token streaming 인데 spec 는 token streaming 자연 X. 단 progress event ("controller 1/2 처리 중") 가능 — Phase 2 부채.

spec/dev 의 응답 시간 단축 = **W17 parallel LLM 화** (이미 완료, multi-call endpoint fallback 100%→0%). SSE 는 그 위 보조.

## 3. D102 Event 형식 — citations-first + error/ping

**결정: metadata → citations → token → done. + error event (partial response) + ping event (keepalive).**

### Event 형식 명세

```
event: metadata
data: {"endpoint": "ask", "model": "gemma4:e4b", "request_id": "..."}

event: citations
data: {"citations": [{"chunk_id": "...", "score": 0.85, ...}], "chunks_in_context": [...]}

event: token
data: {"text": "안녕"}

event: token
data: {"text": "하세요"}

...

event: ping
data: {"timestamp": 1715774400}

...

event: done
data: {"generation_metadata": {"llm_calls": 1, "llm_fallback_used": false, "elapsed_ms": 12345}}
```

### error event (LLM/네트워크 실패 시)

```
event: error
data: {"code": "llm_timeout", "message": "...", "partial_response": "<그동안 받은 token>"}
```

token streaming 중간에 LLM 실패 시 → `event: error` + 그동안 받은 partial response 같이 전달. client 가 partial 표시 + retry 결정 가능.

### ping event (keepalive)

SSE 연결은 idle 시 reverse proxy / load balancer 가 끊을 수 있음:
- 30초 idle 시 nginx default timeout
- LLM cold start 30~60s 시 첫 token 전 idle 30s 초과 가능

→ **10~15초마다 ping event** 보내서 connection alive 유지. client 는 무시.

sse-starlette (D109) 가 `ping=10` 인자 시 자동 처리.

## 4. D103 Endpoint 분리 vs `?stream=true`

**결정: `?stream=true` query param. 단일 path, client 분기 단순.**

### 패턴

```python
@router.post(
    "/api/ask",
    description="""
    Returns AskResponse (JSON) by default.
    With ?stream=true, returns SSE stream (text/event-stream).
    """,
)
async def ask(
    request: AskRequest,
    stream: bool = Query(False),
):
    if stream:
        return EventSourceResponse(stream_generator(request))
    return await ask_service.ask(request)
```

### 분기 비교 (자료 짚음)

| | (i) `?stream=true` | (ii) `/api/ask/stream` 분리 |
|---|---|---|
| Path 수 | 1 (단일) | 2 |
| Client 분기 | query param | path 선택 |
| OpenAPI docs | 약간 모호 (response_model 2 형식) | 명확 |
| W14/W15 일관성 | ✅ (endpoint 통일) | ❌ |

**(i) 채택** — W14/W15 패턴 일관. docs 모호함은 endpoint description 한 줄로 해소.

## 5. D104 LLM streaming — OpenAI client `stream=True`

**결정: Ollama 의 OpenAI 호환 API 가 stream=True 지원.**

### 흐름

```python
async def stream_ask_tokens(request, citations):
    yield Event("metadata", {...})
    yield Event("citations", citations)

    client = get_client()
    response = await client.chat.completions.create(
        model=settings.llm_model,
        messages=[...],
        stream=True,  # OpenAI streaming mode
        timeout=settings.llm_timeout_s,
    )
    async for chunk in response:
        token = chunk.choices[0].delta.content or ""
        if token:
            yield Event("token", {"text": token})

    yield Event("done", {"generation_metadata": meta})
```

### Ollama chunk 단위 검증 (구현 시)

Ollama 의 streaming chunk 가 정확히 1 token 인지, multi-token 인지 확인:
- 1 token 단위 = OpenAI 패턴
- multi-token = 단어/문장 단위 (Ollama 별 동작 가능)

UI 측 단어 단위 표시면 multi-token OK. 확인 후 design 문서 갱신 (Phase 2 부채 또는 즉시).

### TTFB 환경 의존성

이전 측정에서 사용자 PC 환경 한계 발견:
- 정상 환경: TTFB 0.5s, TTFT 1~2s, throughput 30~50 tokens/sec
- 사용자 PC: TTFB 5~10s (cold start), TTFT 10~30s, throughput 5~10 tokens/sec

→ 절대 metric 환경 의존 — phase7_milestone_results.md § 0 패턴 그대로.

### abort handling (Phase 2 부채)

client 가 중간에 connection 끊으면:
- LLM 호출 중단 (Ollama abort API) 또는 그대로 진행 후 결과 버림
- 운영 비용 측면 — abort 안 하면 자원 낭비

```python
try:
    async for token in llm_stream(...):
        yield token
except asyncio.CancelledError:
    await abort_llm_request()  # Phase 2
    raise
```

1차 미커버 (Phase 2 부채), design 문서에 명시.

## 6. D105 Metric — TTFB / TTFC / TTFT / throughput / drop

**결정: SSE 특화 metric 6개.**

| Metric | 측정 |
|---|---|
| **TTFB** (Time To First Byte) | metadata event 도착까지 |
| **TTFC** (Time To First Citation) | citations event 도착까지 — **사용자 체감 핵심** |
| **TTFT** (Time To First Token) | 첫 token event 도착까지 |
| **Token throughput** | tokens/sec (streaming 안정성) |
| **Total elapsed** | done event 까지 (기존 metric) |
| **Streaming completion rate** | 정상 done 도달 비율 (error 비율 반비례) |
| **Connection drop rate** | client/server disconnect 빈도 |

### 측정 구현 (test 인프라)

```python
async def measure_sse(url, payload):
    timings = {}
    async with httpx.AsyncClient() as client:
        start = time.perf_counter()
        async with client.stream("POST", url, json=payload, timeout=300) as resp:
            async for line in resp.aiter_lines():
                now = time.perf_counter() - start
                if line.startswith("event: metadata") and "ttfb" not in timings:
                    timings["ttfb"] = now
                if line.startswith("event: citations") and "ttfc" not in timings:
                    timings["ttfc"] = now
                if line.startswith("event: token") and "ttft" not in timings:
                    timings["ttft"] = now
    return timings
```

phase7_milestone 의 measure_runtime.py 의 measure_call 패턴 답습.

## 7. D106 공통 event 셋

**결정: 공통 (ask + agent) + agent only 분기.**

### 공통 (ask + agent)

| Event | 의미 | 발생 시점 |
|---|---|---|
| `metadata` | 요청 메타 (endpoint, model, request_id) | 시작 1회 |
| `citations` | RAG 검색 결과 + chunks_in_context | search 완료 직후 |
| `token` | LLM 출력 token | LLM streaming 중 |
| `done` | 정상 종료 + generation_metadata | 마지막 1회 |
| `error` | 실패 + partial_response | 실패 시 |
| `ping` | keepalive | 10~15s 주기 |

### Agent only (W7 tool loop)

| Event | 의미 |
|---|---|
| `iteration_change` | iteration 시작 (max_iterations=5 안의 1, 2, ...) |
| `tool_call` | LLM 이 tool 호출 결정 (search_code / get_call_chain) |
| `tool_result` | tool 응답 (truncated summary) |

### Agent event 흐름 예시

```
event: metadata → event: iteration_change (iter=1) → event: tool_call (search_code)
→ event: tool_result → event: iteration_change (iter=2) → event: tool_call (get_call_chain)
→ event: tool_result → event: citations → event: token (×N) → event: done
```

## 8. D107 Service layer — search 동기 + LLM streaming

**결정: (옵션 A) search 동기 + LLM streaming 만.**

근거: search 결과가 LLM input — search 먼저 완료 후 LLM 시작 자연. citations event 가 token event 보다 먼저 가는 흐름과 일관.

```python
async def stream_ask(request):
    # 1. search 동기 (1~2초)
    citations = await search_service.search(...)
    yield Event("metadata", {...})
    yield Event("citations", citations)

    # 2. LLM streaming
    async for token in llm_stream(...):
        yield Event("token", {"text": token})

    yield Event("done", {...})
```

## 9. D108 W17 의존성 — 직교

**결정: ask/agent 는 1 LLM call → W17 parallel fix 영향 X. 동시 진행 OK.**

W17 fix 의 본질 = multi-call endpoint (W8/W9/W10) 의 parallel LLM. ask/agent 는 single LLM call (agent 의 tool loop 은 본질적 직렬). W17 변경과 직교.

## 10. D109 SSE 라이브러리 — sse-starlette

**결정: `sse-starlette` 도입. FastAPI ecosystem 표준 + keepalive 자동.**

### 비교

| | (i) sse-starlette | (ii) StreamingResponse + manual |
|---|---|---|
| Dependency | +1 (가벼움) | 0 |
| `EventSourceResponse` class | ✅ | 없음 (수동 format) |
| Keepalive (ping) 자동 | ✅ `ping=10` 인자 | 수동 |
| Event format / escape | ✅ | 수동 |
| FastAPI 표준 | ✅ | △ |

### 사용 예시

```python
from sse_starlette.sse import EventSourceResponse

async def stream_generator(request):
    yield {"event": "metadata", "data": json.dumps({...})}
    ...
    yield {"event": "done", "data": json.dumps({...})}

@router.post("/api/ask")
async def ask(request, stream: bool = Query(False)):
    if stream:
        return EventSourceResponse(stream_generator(request), ping=10)
    return await ask_service.ask(request)
```

## 11. 측정 환경 한계 (phase7_milestone_results.md § 0 참조)

D11 의 절대 metric (TTFB/TTFT 절대값) 은 환경 의존:
- **정상 환경**: TTFB 0.5s, TTFT 1~2s, throughput 30~50 tokens/sec
- **사용자 PC 환경**: TTFB 5~10s, TTFT 10~30s, throughput 5~10 tokens/sec

**SSE 의 가치는 "응답 시간 단축" 이 아니라 "체감 시간 단축"** — TTFB 가 응답 완료 시간보다 작으면 가치 입증.

| 환경 | 응답 완료 | TTFB (SSE) | 가치 비율 |
|---|---|---|---|
| 정상 | 30s | 0.5s | 60배 |
| 사용자 PC | 60s | 5s | 12배 |

운영 환경 재측정 시 절대값 비교 필요. **상대 효과 (TTFB << 응답 완료) 는 환경 무관 유효**.

## 12. 진행 체크리스트 (Task #34~#37) — scope 정정 (1차 ask 만)

**구현 진입 후 scope 조정** — agent SSE 의 agent_service refactor 분량 큼 → D11 1차 매듭 = ask SSE 만, agent SSE 별 매듭 (W14/W15 분할 정신 답습).

- [x] Task #34 — design (현재)
- [x] Task #35 — **ask SSE 만** (sse-starlette + ask_service.stream_ask + routers/ask.py ?stream=true). agent SSE 는 Phase 2 / 별 매듭
- [ ] Task #36 — ask SSE 측정 + test (TTFB/TTFC/TTFT)
- [ ] Task #37 — memory + commit + push

### Agent SSE 별 매듭 사유

- agent_service.run / agent/loop.py 의 tool loop 가 self-contained — generator 화 큰 refactor (~수백 줄)
- D106 agent only event (tool_call/tool_result/iteration_change) 박힘이 별 매듭에서 진행 자연
- ask SSE 의 D11 가치 입증 후 agent SSE 패턴 답습

---

## 14. Agent SSE (D11 2차 매듭) — 보강

### D110 구현 옵션

| | 옵션 | 가치 | 분량 |
|---|---|---|---|
| (A) post-hoc wrapper | `run()` 후 traces → event 변환 + answer split | SSE format 입증만, 실 streaming X | ↓ |
| **(B) 부분 streaming, 새 함수** | service.py 에 stream_agent — loop 직접 구현 + iteration 별 yield + final LLM stream=True | **본질 streaming + 분량 통제** | 중 |
| (C) loop.py 자체 generator 화 | 본질적 streaming, run() / stream_agent 한 코드 | 코드 중복 0 | ↑↑ |

**결정: (B)** — loop.py 변경 X (회귀 안전), 새 함수에서 직접 loop + event yield. Phase 2 부채: (C) refactor 통한 코드 중복 제거.

### D111 Agent event 흐름 detail

```
event: metadata
  data: {"endpoint":"agent","model":"gemma4:e4b","request_id":"...","max_iterations":5}

# Iteration 1 시작
event: iteration_change
  data: {"iteration":1}

# LLM call (tool 결정) — tool_calls 응답 받음. 첫 iteration 은 LLM 응답 자체를
# streaming 안 함 (tool 결정용, 짧은 응답). 또는 reasoning 만 streaming 가능 (D21).

event: tool_call
  data: {"iteration":1,"tool":"search_code","arguments":{"query":"..."},"reasoning_summary":"..."}

event: tool_result
  data: {"iteration":1,"tool":"search_code","result_size":3,"result_summary":"3 hits...","duration_ms":1234}

# Iteration 2 (LLM 이 또 tool 호출)
event: iteration_change
  data: {"iteration":2}

event: tool_call ...
event: tool_result ...

# 최종 LLM call (tool_calls 없음, 자연어 답변) — token streaming 활성
event: citations
  data: {"citations":[...],"chunks_in_context":[...]}

event: token (×N) — final answer token streaming
  data: {"text":"..."}

event: done
  data: {"generation_metadata":{"iterations":2,"stopped_reason":"completed","tool_calls":3,...}}
```

### D112 final LLM call 시점에 stream=True

agent loop 의 LLM call 두 종류:
- **Tool decision call** (iteration N): 짧은 응답 (tool_calls JSON), streaming 가치 ↓
- **Final answer call**: 자연어 응답, streaming 가치 ↑

1차 구현 — tool decision call 은 non-stream (단순), final answer call 만 stream=True. 단 final answer call 인지 미리 모름 (LLM 응답 받아야 결정).

해결: **모든 LLM call 을 stream=True**. tool_calls 응답 받으면 token event 안 yield (buffer 만), 자연어 응답 받으면 token event yield.

```python
# 모든 iteration: stream=True
async for chunk in stream:
    delta = chunk.choices[0].delta
    if delta.tool_calls:
        # tool_calls 누적 (buffer)
        ...
    elif delta.content:
        # 자연어 응답 — token event yield
        yield event("token", {"text": delta.content})
```

근데 OpenAI streaming 의 tool_calls 누적 처리 복잡 (delta.tool_calls 가 partial). 단순화: **non-stream**.

**1차 결정 — non-stream 모든 LLM call. token streaming X**. 단 iteration/tool event 는 실시간 yield (즉시 흘림). TTFB = 첫 LLM call 시작 시간 (기존 동기 응답 시간 일부) — ask SSE 보다 가치 ↓ but iteration event 자체 가치 ↑.

**Phase 2 부채**: tool_calls streaming 정밀화 (partial tool_calls 누적 + token event 분기).

### D113 Citations 추출

W7 의 _extract_citations_from_traces 가 현재 빈 list 반환 (W7 v2 부채). SSE 의 citations event 도 빈. 단 tool_calls trace 의 result_summary 에 hit 내용 박혀있어 클라가 직접 파싱 가능 (W7 service.py 의 TODO 와 같이).

→ SSE citations event = 빈 list (W7 service.py 일관). agent 의 진짜 citations 복원은 W7 v2 (SearchCodeTool 의 hit 캐싱).

## 13. 후속 진입

### UI 매듭 (W16 sub-feature)

D11 SSE = ai-service 만. UI client 는 별 매듭:
- React 또는 Thymeleaf — frontend project 신규
- SSE EventSource API 활용
- citations event 먼저 렌더 → token event 그대로 흘림
- agent 의 tool_call event = "현재 search 중..." UI

### Phase 2 부채

- **agent SSE 별 매듭** ⭐ — tool_call/tool_result/iteration_change event + LLM streaming. agent_service refactor 필요
- spec/dev progress event (W17 parallel fix 위 보조)
- abort handling (client disconnect 시 LLM 중단)
- D12 캐싱 (반복 query 패턴)
- D85/D87 보안 + UI 프레임워크 (W16 진입)
- Ollama chunk 단위 검증 (실제 token vs multi-token)

## 부록 A — 충돌 해소

### A.1 D103 — (i) `?stream=true` vs (ii) endpoint 분리

자료 권장 (i) 채택. docs 모호함 < W14/W15 패턴 일관성.

### A.2 D109 — (i) sse-starlette vs (ii) manual StreamingResponse

자료 짚음 + 내 추가 — (i) 채택. dependency 1개 추가 비용 < keepalive/format 수동 부담.

### A.3 D107 — search 동기 vs 병렬

(옵션 A) 동기 채택. search 결과가 LLM input 이라 어차피 대기 필요.

## 부록 B — Event 형식 sample (ask)

```
:Connected to /api/ask?stream=true

event: metadata
data: {"endpoint":"ask","model":"gemma4:e4b","request_id":"req-001","collection":"code_chunks"}

event: citations
data: {"citations":[{"chunk_id":"java_method:com.example.UserService.createUser(UserDto)","score":0.87,"text":"...","footnote":1}],"chunks_in_context":[1]}

event: token
data: {"text":"사용자 "}

event: token
data: {"text":"생성"}

event: token
data: {"text":" [1]"}

event: ping
data: {"timestamp":1715774400}

event: token
data: {"text":" 메서드는"}

...

event: done
data: {"generation_metadata":{"llm_calls":1,"llm_fallback_used":false,"context_token_count":1234,"elapsed_ms":12345}}
```

## 부록 C — Event 형식 sample (agent)

```
event: metadata
data: {"endpoint":"agent","model":"gemma4:e4b","request_id":"req-002","max_iterations":5}

event: iteration_change
data: {"iteration":1}

event: tool_call
data: {"tool":"search_code","arguments":{"query":"사용자 생성"}}

event: tool_result
data: {"tool":"search_code","result_size":3,"result_summary":"3 hits...","duration_ms":1234}

event: iteration_change
data: {"iteration":2}

event: tool_call
data: {"tool":"get_call_chain","arguments":{"function_id":"...","direction":"callees"}}

event: tool_result
data: {"tool":"get_call_chain","result_size":2,"duration_ms":234}

event: citations
data: {"citations":[...]}

event: token
data: {"text":"사용자 "}

...

event: done
data: {"generation_metadata":{"iterations":2,"stopped_reason":"completed","llm_calls":3,...}}
```
