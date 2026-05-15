# W7 — Agentic RAG 디자인 결정

작성: 2026-05-12
상태: 사전 디자인 + D17 가용성 검증 완료, 구현 진입 직전
관련: memory D13~D21, `src/ai_helper_ai/{routers,services,schemas}/agent*`, `services/agent/`

## 배경

가이드 W7 — "createUser의 영향 분석 → LLM 이 자동으로 여러 도구 호출하여 분석".
W6-2 검색 + W4 call graph 가 갖춰진 시점. **multi-turn tool chaining** 으로 영향 범위 추적.

D9 `/api/ask` 와 분리(D15) — A/B baseline 보존.

## 1. Agent 프레임워크 — D13

### 결정: OpenAI-compatible tool calling protocol 직접 구현

- LangGraph/LangChain 같은 framework 미도입.
- chat_service 의 openai 호환 client (Ollama gemma4:e4b backend) 가 그대로 tool_calls 응답 → 단순 `while finish_reason == "tool_calls":` loop.
- ~100~200줄 안에 끝남. 로직이 코드에 다 보임 — 디버깅·평가 친화적.
- LangGraph 는 W14/W15 멀티 agent·복잡 workflow 진입 시 평가 (Spring AI 미도입 D7-A 과 동일 정신: 추상화 부담 미리 박지 않음).

### 의미 명시

`services/agent/loop.py` docstring 에 박을 표현:

> OpenAI-compatible tool calling protocol 을 직접 구현하는 loop.
> openai 라이브러리 + Ollama gemma4:e4b 조합으로 작동하며,
> 같은 protocol 지원하는 다른 backend (OpenAI API, vLLM 등) 로도 그대로 동작.

## 2. Tool 세트 — D14

### 결정: 2개 도구 (search_code + get_call_chain)

| Tool | Wiring | 설명 |
|---|---|---|
| `search_code` | `services/search_service.search()` wrap | W6-2 검색 (rerank opt-in). concept/behavior 로 코드 찾기. |
| `get_call_chain` | backend HTTP `GET /api/analyze/callers\|callees/{fqId}` | W4 call graph 활용. 특정 함수의 호출 관계 추적. |

### Chaining 설계 (자연 연결)

W6-2 청크 자연 키와 W4 call graph fqId 의 prefix 차이:

| 어디 | 형식 | 예 |
|---|---|---|
| W6-2 청크 id | `java_method:{fqn}.{name}({paramTypes})` | `java_method:com.example.UserService.createUser(UserDto)` |
| W4 call graph fqId | `{fqn}.{name}({paramTypes})` (prefix 없음) | `com.example.UserService.createUser(UserDto)` |

→ **tool 레이어가 prefix 변환**: search_code 응답에 `function_id` 별도 필드 노출(청크 id 의 `java_method:` prefix 떼고). LLM 이 그대로 get_call_chain 인자로 전달 가능 — *자연 chaining* (D17 (2)(4b) 검증에서 확인됨).

### Tool 시그니처 — Description 명료성이 W7 성패

D17 검증에서 LLM 은 description 의 "사용 시점" 명시를 잘 따랐다. 두 tool 의 차이 명시:

```python
search_code:
  description = (
    "Search the codebase by semantic meaning. "
    "Use when you need to find code related to a concept, feature, or behavior. "
    "Returns top relevant code chunks with function_id (for chaining to get_call_chain)."
  )

get_call_chain:
  description = (
    "Trace where a specific function is called from (callers) and what it calls (callees). "
    "Use AFTER search_code to follow the impact path. "
    "REQUIRES function_id from search_code result."
  )
```

`direction` enum: `"callers" | "callees" | "both"` — `both` 면 두 endpoint 호출 후 합침.

### Per-tool result 크기 가드 (D19 (a))

- 큰 검색 결과(예: 50 hit + 본문) 가 reranker / get_call_chain edge 수십~수백 개 누적 → 컨텍스트 폭발.
- tool 레이어가 각 결과를 **1500 토큰 안으로 자름**: hit 본문은 처음 N자, edges 는 처음 M개 + "(N more truncated)" 표시. bge-m3 tokenizer 로 측정.

## 3. Endpoint / Service / Response — D15 / D16

### 결정: POST /api/agent 신규

- D9 `/api/ask` 단순 RAG 와 분리 → A/B baseline 보존(D15).
- service 레이어 책임 분리:
  - `search_service` — 공유.
  - `ask_service` — D9 전용.
  - `agent_service` — W7 전용, 내부에서 search_service 직접/tool 경유 호출.

### `AgentRequest`

| 필드 | 타입 | 기본 | 의미 |
|---|---|---|---|
| `collection` | str | — | 검색 대상 컬렉션 |
| `query` | str | — | 사용자 질의 |
| `max_iterations` | int | 5 (`ge=1, le=15`) | D18 — 무한 loop 가드 |
| `include_reasoning` | bool | False | D21 — gemma4 reasoning 필드 노출 여부 |
| `filter` | list[FilterCondition] | [] | search_code tool 의 검색 필터 (D9·search 일관) |

### `AgentResponse`

D9 `AskResponse` 의 6개 메타 + 3개 추가:

```python
class AgentResponse(BaseModel):
    # D9 일관
    answer: str
    citations: list[Citation] = []
    chunks_in_context: list[str] = []
    context_token_count: int = 0
    truncated: bool = False
    hallucinated_citations: list[int] = []
    # W7 신규
    tool_calls: list[ToolCallTrace] = []
    iterations: int = 0
    stopped_reason: AgentStoppedReason = AgentStoppedReason.completed
```

### `AgentStoppedReason` enum (D16, 운영 디버깅 결정적)

| 값 | 의미 | 발동 조건 |
|---|---|---|
| `completed` | LLM 이 tool 호출 없이 최종 답변 | 정상 — 다수여야 건강 |
| `max_iterations` | 가드 발동 | iteration 횟수 ≥ `max_iterations`. 비율 높으면 tool description 부족 또는 default 너무 작음 |
| `tool_error` | tool 내부 실패 (Qdrant timeout, backend 5xx 등) | D20 (b) — no retry, 즉시 종료 |
| `token_budget` | 누적 컨텍스트 한계 도달 | D19 (b) — `AGENT_CONTEXT_TOKEN_BUDGET` 초과 |
| `invalid_tool_call` | LLM 이 존재하지 않는 tool 호출 / required arg 누락, retry 1회 후 실패 | D20 (a) — 비율 높으면 모델 교체 신호 |
| `llm_error` | LLM 호출 자체 실패 | upstream error |

운영 측정: 각 reason 분포 → 시스템 건강 한눈에.

### `ToolCallTrace` 구조

```python
class ToolCallTrace(BaseModel):
    iteration: int                    # 몇 번째 iteration
    tool_name: str
    arguments: dict                   # LLM 이 만든 입력
    result_summary: str               # 결과 요약 (응답에 박음, 첫 N자)
    result_size: int                  # hit 수 / edge 수
    duration_ms: int
    error: str | None = None
    reasoning_summary: str | None = None  # D21 옵션 시
```

**핵심: result_summary vs result_full 분리**. 전체 결과는 별도 로그(`logger.debug`)·trace 시스템. 응답에는 요약만 — 응답 size 폭발 방지.

## 4. 안전 가드

### D18 — max_iterations

- default 5: "createUser 영향 분석" 시나리오 → search 1~2 + call_chain 2~3 + 최종 1 = 4~6 turns.
- `le=15`: 운영 비용 폭발 가드 (W6-2 `MAX_RERANK_CANDIDATES` 패턴 일관).

### D19 — Context budget (두 레이어)

| 레이어 | 한도 | 위치 |
|---|---|---|
| per-tool result | 1500 토큰 잘림 | tool 레이어 (D14 §) |
| total agent context | `AGENT_CONTEXT_TOKEN_BUDGET` env (default 16000) | agent loop — 초과 시 `token_budget` stopped |

v2 후속(미도입): 오래된 tool result 요약 압축 (sliding window with summarization).

### D20 — Retry 정책

| 오류 종류 | 정책 | 최종 stopped |
|---|---|---|
| LLM invalid arguments | error feedback 메시지로 retry 1회 | 그래도 실패 → `invalid_tool_call` |
| Tool 내부 fail (Qdrant timeout, backend 5xx) | no retry, 원인 분석 위해 즉시 종료 | `tool_error` |
| Network blip (ECONNREFUSED 등 transient) | tool 레이어 안에서 retry 2~3회 | retry 다 실패하면 `tool_error` |

D17 (4a)(4b) 검증에서 LLM 이 error feedback 받아 정확히 정정·복구 확인됨.

## 5. D21 — reasoning 필드 처리

gemma4 의 native `reasoning` 필드(D17 (1)/(3) 검증에서 확인 — LLM 의 사고 과정 노출. token 비용↑).

- AgentRequest 의 `include_reasoning: bool = False` default OFF — 운영 응답 size 보호.
- True 시 `ToolCallTrace.reasoning_summary` 에 첫 200자만. 풀 reasoning 은 `logger.debug`.

## 6. D17 — 가용성 검증 결과 (2026-05-12)

curl 4단계 모두 통과 — 시나리오 분기 없음, 추천안(D13-B/D14-A) 그대로 진행:

| Check | 결과 | 의미 |
|---|---|---|
| (1) 기본 tool_calls | ✅ `finish_reason: tool_calls`, JSON 정상 | Ollama OpenAI 호환 API + gemma4:e4b 기본 작동 |
| (2) Multi-turn chaining | ✅ search_code → get_call_chain function_id 정확 전달 | D14 chaining 설계 작동 |
| (3) 한국어 query | ✅ 정상 (LLM 이 영어 reasoning 으로 변환) | 운영 부채 — 한국어 청크 매칭 약화 측정 필요 |
| (4a) tool 이름 오타 | ✅ error feedback 후 정확 재시도 | D20 retry 1회 패턴 작동 |
| (4b) required arg 누락 | ✅ "올바른 사용 순서로 정정"(chaining 힌트 잘 따름) | tool description 의 chaining 명시 가치 검증 |

## 7. 운영 부채 (W7 후속 측정)

### 한국어 query → 영어 reasoning 변환

D17 (3) 에서 발견. LLM 이 한국어 user query 를 영어로 reasoning 하고 search_code 의 query argument 도 영어로 변환 (`주문 생성` → `generate order`). 우리 한국어 청크에 대한 검색 품질 영향 측정 필요:

- bge-m3 는 다국어이므로 양쪽 OK 가능성 ↑.
- 단 한국어 주석/식별자 청크가 영어 query 로 회수 약화될 수 있음.
- W7 prototype 완료 후 같은 한국어 query 에 대해 단순 RAG(D9) vs Agent(W7) 검색 hit 비교.

### Ollama num_ctx 운영 setup (D9 부채와 동일)

`AGENT_CONTEXT_TOKEN_BUDGET=16000` default 이 Ollama default `num_ctx` (보통 2048~4096) 보다 큼 → 운영 시 `OLLAMA_CONTEXT_LENGTH=16384` 또는 Modelfile `PARAMETER num_ctx 16384` 필수.

## 8. 테스트 커버리지 계획

### Unit (`test_agent_service.py`) — tool/chat 모킹

- happy path (search → call_chain → 답변, `completed`)
- `max_iterations` 가드 발동
- `invalid_tool_call`: LLM 잘못 호출 → retry 1회 → 또 실패 → 종료
- `tool_error`: tool 내부 raise → no retry, 즉시 종료
- `token_budget`: 누적 context 초과 시 종료
- `completed` without tool call: LLM 이 첫 turn 부터 답변
- `include_reasoning=True` 시 ToolCallTrace 에 reasoning_summary 박힘

### E2E (`test_agent.py`) — embedding + qdrant + Ollama

- 실 인덱싱 후 "createUser 영향 분석" 한국어 query → search_code + get_call_chain multi-turn → 최종 답변 + tool_calls trace 형식 sanity.
- `stopped_reason="completed"` 확인.
- backend HTTP 가용 시 e2e, 미가용 시 모킹 분기 검토 (W7 시점은 backend 띄울지 가정).

## 9. 후속 진입

- **D11 / D12 (오픈)** — W6-2 D9 와 동일. 스트리밍·캐싱은 운영 데이터 확보 후.
- W7 측정 결과(Δ vs D9)를 별도 `W7_agent_ab.md` 에 기록 (W6-2 패턴 일관) — D9 와 동일한 query 셋으로 Recall/MRR + 다단계 추론 케이스(영향 분석)의 정성 평가.
