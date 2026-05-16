# W17 — 운영 ready runtime fix 디자인 결정

작성: 2026-05-15
상태: Phase 7 milestone 측정 input 직접 응답
관련: memory D96~D100, `phase7_milestone_results.md §5.1` 부채 (a)~(e), branch `feat/w17-runtime-fix`

## 1. 배경 / 본질 — 측정 input 직접 응답

phase7_milestone_results.md §4 의 4개 finding:
1. **service `_LLM_TIMEOUT_S = 30.0` hardcoded** = 진짜 issue (LLM 능력 아님)
2. **multi-call endpoint 직렬 await 누적** = parallel asyncio.gather 부채
3. **Ollama cold start ~10s** = KEEP_ALIVE 운영 setup 부채
4. **e4b ↔ 26b 차이 0** = 운영 e4b 충분, 26b 검증 의미 X

**W17 fix path** (`phase7_milestone_results.md §5.1`):
- (a) timeout env 화 — service hardcoded → settings
- (b) parallel LLM (asyncio.gather) — multi-call endpoint
- (c) Ollama `OLLAMA_KEEP_ALIVE=24h` — 운영 setup
- (d) max_tokens 제한 — description ~300 tokens
- (e) Ollama `OLLAMA_NUM_PARALLEL=4` — (b) 의 전제, 운영 setup

W14/W15 분할 정신 답습 — 1 매듭 = 검증 가능한 코드 fix 위주, 운영 setup 은 별 영역.

## 2. D96 scope — (a) + (b) + (d) 한 매듭

**결정: 코드 fix 영역 3개 한 번. 운영 setup (c)/(e) Phase 2 부채. D11 SSE 별 매듭.**

### 분기 분석

| | 영역 | 검증 가능성 | 본 매듭 |
|---|---|---|---|
| (a) timeout env | service code | unit test 가능 | ✅ |
| (b) parallel LLM | service code | unit + 측정 재현 | ✅ |
| (c) KEEP_ALIVE | Ollama env | 측정 외 검증 어려움 | ❌ Phase 2 운영 setup 가이드 |
| (d) max_tokens | service code | unit + 측정 재현 | ✅ |
| (e) NUM_PARALLEL | Ollama env | (b) 의 전제 — 운영 setup | ❌ Phase 2 |
| D11 SSE | service + router | 큰 매듭 | ❌ 별 매듭 (W16 의 UI 와 묶음) |

## 3. D97 timeout env 화

**결정: 7 service 의 `_LLM_TIMEOUT_S = 120.0` hardcoded 제거 → `settings.llm_timeout_s` 사용.**

### 변경 영역

```python
# Before (7 service)
_LLM_TIMEOUT_S = 120.0
...
timeout=_LLM_TIMEOUT_S,

# After
from ai_helper_ai.config import settings
...
timeout=settings.llm_timeout_s,
```

### config.py

`llm_timeout_s` 이미 박힘 (default 60.0). default 120 으로 변경:

```python
llm_timeout_s: float = Field(default=120.0)  # W17 fix — 측정 결과 60 부족
```

env override: `LLM_TIMEOUT_S=180` 등.

### test_generation 의 이전 60s 도 default 120 사용

test_generation 만 60.0 였음 (W14 commit). env 화 시 settings default 적용.

## 4. D98 parallel LLM (asyncio.gather)

**결정: W8/W9/W10 의 controller/entity 별 LLM call 병렬화. W11/W14/W15 single 또는 agent loop 직렬 유지.**

### 적용 범위

| Endpoint | LLM call 패턴 | parallel 적용 |
|---|---|---|
| W8 api_spec | controller 별 직렬 await | ✅ asyncio.gather |
| W9 erd_spec | entity 별 직렬 await | ✅ |
| W10 table_spec | entity 별 직렬 await | ✅ |
| W11 crud_matrix | entity 별 agent_service.run | ❌ agent loop 직렬 본질, Phase 2 |
| W12 sequence_spec | entry 별 single LLM (entry list 안 직렬) | ⚠️ 가능, 1차 보류 |
| W13 component_spec | single LLM (모든 component 한꺼번에) | ❌ N/A |
| W14 test_generation | single (target 1개) + retry 1회 | ❌ N/A |
| W15 impact_analysis | single LLM (caller list 한꺼번에) | ❌ N/A |

### 변경 패턴

```python
# Before (W8/W9/W10)
results = []
for entity in entities:
    desc = await _call_llm(entity)
    results.append(desc)

# After
results = await asyncio.gather(*[_call_llm(entity) for entity in entities])
```

### Ollama NUM_PARALLEL 의존성 명시

코드 parallel 자체는 작동. 단 Ollama 가 `NUM_PARALLEL=1` (default 의존) 시 직렬 처리 → 효과 0. 운영 setup `OLLAMA_NUM_PARALLEL=4` 필요 (Phase 2 (e)).

design 문서 + commit message 에 명시.

## 5. D99 max_tokens 제한

**결정: description endpoint (api/erd/table/component/impact) 의 LLM call 에 `max_tokens=300` 시작값. test_generation 은 unlimited (Java code 큼).**

### 적용

```python
resp = await client.chat.completions.create(
    model=settings.llm_model,
    messages=[...],
    temperature=0,
    timeout=settings.llm_timeout_s,
    max_tokens=300,  # W17 fix — description 50자=~25 tokens, 안전선 300
)
```

### 시작값 근거

- description 50자 ≈ 25 tokens (한국어 기준)
- JSON wrapper + multiple field = ~100~200 tokens
- 안전선 300 (현재 unlimited 시 평균 500+ tokens)

### Endpoint 별 적정값 (Phase 2 측정 후 조정)

| Endpoint | max_tokens 시작값 | 사유 |
|---|---|---|
| W8 api description | 300 | controller 별 description 1개 |
| W9 entity + relationship description | 300 | per entity |
| W10 column description | 500 | column N개 |
| W13 component description | 1000 | 모든 component 한꺼번에 |
| W15 risk_level + rationale | 500 | caller list |
| W14 test_generation | unlimited | Java test code 큼 |

## 6. D100 회귀 + 측정 재현

**결정: unit 215/215 PASS 유지 + 가능 시 측정 재현 (background 자원 그대로 활용).**

### 회귀 검증

```bash
pytest -m "not embedding and not qdrant and not eval and not phase7_milestone" -q
# 215 expected (Phase 5 W11 base 111 + W12 22 + W13 35 + W14 25 + W15 22)
```

### 측정 재현 (옵션)

background 자원 (backend 8081 / ai-service / Qdrant / Ollama / Postgres) 그대로 활용. ai-service 재가동 (timeout env + parallel + max_tokens 적용). 같은 4 endpoint 재측정.

**예상 효과**:

| Endpoint | 측정 1차 (e4b@30s) | 측정 3차 (e4b@120s) | 예상 W17 fix 후 |
|---|---|---|---|
| W8 (2 controller, parallel) | 30s fallback | 120s fallback | ~30~60s ✅ (max_tokens + parallel) |
| W9 (5 entity, parallel) | 30s fallback | 120s fallback | ~30~60s ✅ |
| W10 (5 entity, parallel) | 30s fallback | 120s fallback | ~30~60s ✅ |
| W13 (1 LLM) | fallback | 42s ✅ | ~10~30s ✅ (max_tokens) |

Ollama NUM_PARALLEL=1 (default) 면 parallel fix 효과 0 — 운영 setup 부채 명시.

## 7. 진행 체크리스트 (Task #30~#33)

- [x] Task #30 design (현재)
- [ ] Task #31 — config.py default + 7 service file timeout/max_tokens + 3 service parallel
- [ ] Task #32 — 회귀 + 측정 재현
- [ ] Task #33 — memory + commit + push

## 8. 후속 진입

### W16 가이드 sub-feature (별 매듭)

- Spring Security 풀세트 (`SECURITY_TODO.md` 6 영역) — backend
- 산출물 버전 관리 — backend + ai-service
- UI 프레임워크 — frontend project

### D11 SSE 스트리밍 (별 매듭)

- W17 fix 후도 응답 시간 30~60s+ — UI UX 차단
- SSE event-based — citations-first event 패턴 (D11 박힘)
- W16 UI 와 묶음 진행 권장

### Phase 2 부채

- Ollama `OLLAMA_KEEP_ALIVE=24h` 운영 setup 가이드
- Ollama `OLLAMA_NUM_PARALLEL=4` 운영 setup 가이드
- W11 crud_matrix 의 agent loop parallel — multi-target 시
- max_tokens 측정 후 endpoint 별 정밀 조정
- Compile 검증 도구 (W14 Phase 2 부채와 묶음)

## 부록 A — 측정 재현 시나리오

**전제**:
- ai-helper backend 8081 (gradle bootRun, 가동 중)
- ai-service 8000 (BACKEND_BASE_URL=http://localhost:8081, 재가동 필요 — fix code 적용)
- Qdrant 6333/6334 (가동 중)
- Ollama 11434 (gemma4:e4b, 가동 중)

**ai-service 재가동 시 env**:
- (옵션) `LLM_TIMEOUT_S=180` — 더 큰 timeout
- (옵션) backend env 그대로

**측정 동일 endpoint** (W8/W9/W10/W13):
- 응답 시간 비교 (1차 30s vs 3차 120s vs W17 fix 후)
- llm_fallback_used 비교
- markdown_chars 비교 (description 박힘 정도)

결과 → `phase7_milestone_results.md` § 의 새 sub-section "W17 fix 후 재측정" 추가 또는 별 file `w17_runtime_fix_results.md`.

## 부록 B — Ollama parallel 검증 명령

```bash
# Ollama serve 의 NUM_PARALLEL 설정 확인 (env 미명시 시 default)
ps -E -p $(pgrep -f 'ollama serve') | tr ' ' '\n' | grep -E 'OLLAMA_NUM_PARALLEL|NUM_PARALLEL'

# 또는 동시 호출 시 응답 시간 측정 — parallel 작동 검증
time curl -X POST http://localhost:11434/v1/chat/completions \
  -d '{"model":"gemma4:e4b","messages":[{"role":"user","content":"hi"}]}' &
time curl -X POST http://localhost:11434/v1/chat/completions \
  -d '{"model":"gemma4:e4b","messages":[{"role":"user","content":"bye"}]}' &
wait
# 두 호출 동시 실행 시간 ~ 단일 호출 시간 = parallel 작동
# 두 호출 시간 합 ≈ 단일 × 2 = 직렬 처리 (NUM_PARALLEL=1)
```

NUM_PARALLEL=1 시 코드 fix 효과 0 — 측정 결과로 입증 + 운영 setup 부채 명시.
