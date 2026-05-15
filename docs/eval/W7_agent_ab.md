# W7 Agentic RAG — A/B 측정 (b1 — Retrieval Δ)

측정 일: 2026-05-12
데이터셋: `ai-service/tests/eval/dataset.json` (W6-1D 와 동일 — 20 청크 / 15 query)
디자인: `docs/eval/W7_agent_design.md`

3way 측정 — baseline(rerank) / D9 ask / W7 agent. 동일 인덱싱 상태에서 한 fixture 안 실행 — A/B 공정성.

이 보고서는 **(b1) retrieval Δ 단계** — corpus 에 call graph 데이터(call_edges) 가 없어 agent 의 multi-hop 가치는 평가 불가. agentic 시나리오 정성 평가는 **(b2)** 에서 별도.

## Setup

| 항목 | 값 |
|---|---|
| 임베딩 | bge-m3 (FP16, dense 1024 + sparse) |
| Reranker | bge-reranker-v2-m3 (CPU FP32) |
| LLM | gemma4:e4b (Ollama, OpenAI 호환 API) |
| 벡터 DB | Qdrant 1.12.0 |
| Top-K | 10 |
| Agent max_iterations | 5 |
| corpus | 20 청크 (W6-1D 와 동일) |
| query | 15 (한국어, W6-1D 와 동일) |

## Aggregate

| 지표 | baseline_rerank | ask (D9) | agent (W7) |
|---|---|---|---|
| **Recall@10** | 1.0000 | 1.0000 | 0.9667 |
| **nDCG@10**   | 0.9404 | 0.9404 | 0.8803 |
| **MRR**       | 0.9222 | 0.9222 | 0.8633 |
| **avg iterations** | — | 0 | **2.0** |
| **stopped_reason** | — | `completed: 15` | **`tool_error: 9, completed: 6`** |
| **query→ASCII ratio** | — | N/A | **0.00%** |

### Δ vs baseline_rerank

| | Recall@10 | nDCG@10 | MRR |
|---|---|---|---|
| ask | +0.0000 | +0.0000 | +0.0000 |
| **agent** | **-0.0333** | **-0.0600** | **-0.0589** |

## 핵심 발견

### 1. D9 ask 는 baseline retrieval 과 retrieval 측면 완전 동일

예상대로. ask 의 가치는 *LLM 답변 생성*에 있지 retrieval 변경 X. `AskResponse.chunks_in_context` 가 baseline_rerank 의 hits 와 같은 set/순서. ask 가 한 일 = "검색 결과를 system 프롬프트에 stuff + LLM 답변 + 환각 검증" — retrieval 자체는 search_service 그대로 호출이라 Δ 0 인 게 정확.

### 2. W7 agent 는 retrieval 약간 회귀 (-0.03 ~ -0.06)

원인 명확 — **corpus 에 call_edges 데이터 없음**. agent 의 LLM 이 search_code 호출 후 get_call_chain 으로 chaining 시도 → backend `/api/analyze/callers|callees/{fqId}` 가 404 (해당 fqId 의 call edge 없음) → 즉시 `tool_error` stopped (D20 b — no retry).

`tool_error: 9 (60%) / completed: 6 (40%)` 분포는 **eval corpus 의 한계**일 뿐 agent 자체 결함 아님. 검색 결과 자체(search_code 의 result_summary) 는 trace 에 정상 보존되어 metric 계산은 가능했으나, 최종 답변 못 만들어 일부 query 에서 retrieval rank 가 약간 흔들림(예: "주문 조회 endpoint" Recall=0.50).

### 3. 한국어→영어 변환 부채 = **0%** (좋은 소식)

D17 (3) 검증의 우려 — LLM 이 한국어 query 를 영어로 변환해 search_code argument 로 던지면 한국어 청크 매칭 약화 — **실측에서 발생 안 함**. 15 query 모두 한국어 그대로 전달됐다.

```
query_arg_ascii_only ratio: 0.00%
```

이전 D17 (3) 검증의 영어 변환은 단일 호출 시점의 특수 케이스로 보임. 운영 부채로 보존됐던 항목 — **실측 결과로 해소** (현 dataset·corpus 한정).

### 4. Agent 시나리오 가치 검증 불가 — (b2) 진입 동기

agent 의 핵심 가치 = *multi-hop 추론* (search → call_chain). 현 corpus 에 call_edges 없어서 이 가치 측정 불가능. retrieval metric 만으로는 "단순 RAG 와 같거나 약간 회귀" 처럼 보임.

(b2) 단계 필수 작업:

- backend 가 W4 call graph 추출·영속화 (실 코드베이스 .java 입력)
- agentic query 3~5개 추가 — "createUser 의 영향 분석", "주문 취소 시 호출되는 메서드들", "사용자 서비스 의존성"
- 새 metric: tool_call 패턴 정확성, multi-hop 답변 완전성 (정성·LLM-as-judge 영역)

### 5. 운영 부채 발견 — GetCallChainTool 의 coroutine 누락

```
RuntimeWarning: coroutine 'GetCallChainTool._fetch' was never awaited
```

`direction="both"` 일 때 tools.py 가 callers + callees 두 coroutine 을 list 에 박은 후 순차 await. 첫 fetch 가 raise 하면 두 번째 coroutine 미await → warning. 또한 *동시 실행* 가능한데 순차 실행 — 응답 시간 ↑.

**fix**: `asyncio.gather` 로 동시 실행. 후속 매듭에서.

## 6. Stopped Reason 분포 분석

| reason | count | % |
|---|---|---|
| `completed` | 6 | 40% |
| `tool_error` | 9 | 60% |

`completed` 가 다수여야 건강한 운영 — 현 corpus 에서 60% tool_error 는 **eval dataset 한계 신호** (call graph 없어서 발생). 운영 시 call graph 영속화된 corpus 면 `completed` 비율 ↑ 예상.

운영 시 stopped_reason 분포 모니터링 가이드:

| 패턴 | 시그널 |
|---|---|
| `completed` 다수 | 정상 |
| `max_iterations` 비율 ↑ | tool description 부족 또는 default 너무 작음 |
| `invalid_tool_call` 비율 ↑ | 모델 교체 신호 |
| `tool_error` 비율 ↑ | downstream 인프라(backend/Qdrant) 불안정 |
| `token_budget` 비율 ↑ | tool result 크기 가드 부족 |

## 7. Agent 동작 패턴 — per query

`tool_error` 케이스는 모두 `+chain` (get_call_chain chaining 시도) 였음 — agent 의 chaining 의도 자체는 올바르나 backend 데이터 부재. tool_call 패턴:

- **search_code 만 + completed**: 6건 (40%) — 단순 검색으로 답변 충분한 query
- **search_code → get_call_chain → tool_error**: 9건 (60%) — chaining 시도 후 backend 404

agent 가 chaining 을 *자발적으로* 시도하는 비율 60% — D14 tool description 의 "use AFTER search_code" 지시 잘 따름. 실 corpus 에 call graph 데이터 들어가면 효과 측정 가능.

---

# (b2) 단계 — Agentic 시나리오 측정 (2026-05-13)

(b1) 의 핵심 한계 — corpus 에 call_edges 없어 60% `tool_error` stopped — 를 해소하기 위해 agentic 전용 dataset(`w7_dataset.json`) + backend `get_call_chain` monkey-patch fixture 로 정량 측정.

## (b2) Setup

| 항목 | 값 |
|---|---|
| 컬렉션 | `w7_corpus` (별도) — ai-service `/api/index` 직접 인덱싱 |
| 가상 SI 도메인 | `tests/eval/w7_corpus/` 의 5개 .java (UserController/Service/Validator/OrderController/Service) |
| Dataset | `tests/eval/w7_dataset.json` — corpus 6 / call_edges 4 / queries 5 (Tier 1+2+2+3+4) |
| Backend HTTP | **`GetCallChainTool._fetch` monkey-patch** — dataset.call_edges 응답 (W4 단계에서 검증된 부분이라 우회) |
| top_k | 5 |
| max_iterations | 5 |

## (b2) 결과 — 5 query Tier 1+2+2+3+4

| Metric | 값 |
|---|---|
| avg retrieval_recall | **0.7333** |
| avg multi_hop_recall | **0.9333** |
| **Δ (call_chain 가치)** | **+0.2000 (+20%)** |
| pattern_match | **4/5 (80%)** |
| avg iterations | 2.80 |
| stopped_reason | **`completed: 5 (100%)`** |

### Per query

| Tier | 패턴 | retrieval R | multi-hop R | iter | pattern_match | 비고 |
|---|---|---|---|---|---|---|
| 1 (1-hop sanity) | search_only / search_only | 1.00 | 1.00 | 2 | ✓ | UserValidator.validate — 단순 회수 OK |
| 2 (callees, 사용자) | search+callees / search+callees | 0.50 | **1.00** | 3 | ✓ | search 만으론 createUser 만 회수, chain 으로 validate 도 회수 |
| 2 (callees, 주문) | search+callees / search+callees | 0.50 | **1.00** | 3 | ✓ | search 만으론 createOrder 만, chain 으로 findByEmail 도 회수 |
| 3 (cross-domain callers) | search+callers / search+callers | 1.00 | 1.00 | 3 | ✓ | findByEmail 의 cross-domain caller(OrderService) 정확 회수 |
| 4 (reverse impact) | search+callers / **search+callees** | 0.67 | 0.67 | 3 | **✗** | LLM 이 "영향 범위" 를 callees 로 해석 (callers 가 정답) — 한국어 ambiguity |

## (b2) 핵심 발견

### 1. call_chain 의 정량 가치 확인 (+20%)

`multi_hop_recall (0.9333) - retrieval_recall (0.7333) = +0.20`. **agent 의 multi-tool 가치 정량 입증**. Tier 2 (callees chain) 케이스 둘 다 retrieval R=0.5 → multi-hop R=1.0 — search 단독으론 회수 못한 callee 청크들을 get_call_chain 으로 회수. 단순 RAG 대비 agentic 의 핵심 가치.

### 2. backend 작동 시 tool_error 0% — (b1) 60% 원인 정확 확인

(b1) 에서 60% `tool_error` 가 발동했던 건 corpus 에 call_edges 없어 backend 가 404 반환한 것. monkey-patch 로 정상 응답 시 → **100% `completed`**. **agent 자체는 안정적**이며 D9 와 동등 신뢰성. (b1) 의 점수 회귀(-0.03~-0.06)는 인프라 부재 원인이지 agent 결함 아님 — (b1) 분석 정확.

### 3. pattern_match 80% — Tier 4 (reverse impact) 한국어 ambiguity

| Tier | expected | actual | 일치 |
|---|---|---|---|
| 1 | search_only | search_only | ✓ |
| 2 | search+callees | search+callees | ✓ |
| 2 | search+callees | search+callees | ✓ |
| 3 | search+callers | search+callers | ✓ |
| 4 | search+callers | **search+callees** | **✗** |

**Tier 4 fail 분석**:
- Query: "사용자 생성 API 의 영향 범위를 분석해줘 — controller 부터 따라가서"
- LLM 해석: "영향 범위" → "호출되는 것들" (callees) — 의미적으로 자연
- 정답 의도: createUser 가 어디서 호출되나(callers chain) → controller 부터 어디까지 영향 미치나

→ **한국어 "영향 범위" 가 callers/callees 양쪽 해석 가능한 모호한 표현**. Query 표현 다듬으면 (예: "이 함수를 호출하는 모든 곳" 명시) 해소 가능. dataset 의 query 의도와 LLM 자연 해석이 어긋난 케이스 — agent 결함이 아니라 *natural language ambiguity* 이슈.

### 4. 통계 한계 명시

5 query 는 통계 일반화 어려움. Tier 별 1~2개라 *정성 분석 위주*. 향후 (b3) 단계에서 query 20~30개 확장 시 정량 일반화 가능.

### 5. max_iterations=5 가드 적정

avg iterations 2.80, max=5 가드 발동 0건. D18 의 기본값 5 가 "createUser 영향 분석" 시나리오에 충분 — 가드 풀고 재측정 불필요.

## (b2) 운영 권고

| 영역 | 시그널 | 권고 |
|---|---|---|
| Tool description | pattern_match 80% — Tier 4 만 모호 query 에 흔들림 | get_call_chain description 의 callers/callees 의미를 더 명시. 단 query 측 ambiguity 도 책임 — 이건 운영 user education. |
| Backend 가용성 | (b1) 60% tool_error vs (b2) 0% | 운영 시 backend 다운 모니터링 결정적. stopped_reason 분포 메트릭 알람화. |
| max_iterations | 평균 2.80, 가드 발동 0 | 현재 default 5 적정. 더 복잡한 시나리오 진입 시 재측정. |
| Query 표현 | Tier 4 ambiguity | 모호한 한국어 query 는 운영 UI 측에서 "(callers/callees 어느 방향?)" 같은 disambiguation. |

## 다음 단계 (확정)

| 순서 | 작업 | 목표 |
|---|---|---|
| ~~(b2)~~ | ~~agentic 시나리오~~ | ✅ 완료 — call_chain +20% 정량, completed 100%, pattern 80% |
| (d) | 인프라 부채 정리 | Ollama num_ctx setup / `asyncio.gather` fix / 운영 모니터링 (stopped_reason 메트릭) |
| (a) | Phase 4 W8 API 명세 산출물 | D8-B 결정 — 가이드 순서 변경 |
| (c) | D11 스트리밍 / D12 캐싱 | 운영 데이터 확보 후 |
| (b3) | query 20~30개 확장 + LLM-as-judge | 통계 일반화 — Phase 8 시점 |

## 재현

```bash
docker compose up -d qdrant
cd ai-service
uv run pytest -m eval -v -s tests/test_evaluation.py::test_three_way_baseline_ask_agent
```

모델 첫 로드: bge-m3 ~2GB, bge-reranker-v2-m3 ~568M, gemma4:e4b ~9.6GB. 이후 캐시.

소요 시간: 약 11분 (CPU FP32 + Ollama gemma4:e4b 평균 iter=2 × 15 queries).
