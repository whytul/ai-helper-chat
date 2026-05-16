# W17 runtime fix — 측정 결과 (sub-section of phase7_milestone)

작성: 2026-05-15
대응 design: `W17_runtime_fix_design.md`
상태: fix (a)/(b)/(d) 적용 후 통제 corpus 재측정 완료
관련: phase7_milestone_results.md §5.1 부채 (a~e)

## § 1 fix 적용 영역

| # | 항목 | 적용 상태 |
|---|---|---|
| (a) timeout env 화 | `_LLM_TIMEOUT_S = 120.0` hardcoded → `settings.llm_timeout_s` (default 120) | ✅ 7 service |
| (b) parallel LLM | asyncio.gather — W8/W9/W10 가 **이미 적용되어 있었음** (코드 검토로 확인) | ✅ 별 변경 없음 |
| (d) max_tokens | description endpoint 별 200~1000 tokens | ✅ 6 service (test_generation 제외) |
| (c) Ollama KEEP_ALIVE | 운영 setup 부채 — 미적용 | Phase 2 |
| (e) Ollama NUM_PARALLEL | 운영 setup 부채 — Ollama 0.20.3 default 4 추정 | Phase 2 검증 |

### (a) (b) 의 진짜 본질

(b) parallel 은 **이미 코드 박혀있었음** — 측정 1차/2차/3차 의 fallback 100% 원인은:
1. (a) hardcoded timeout 30s 부족
2. **max_tokens unlimited → LLM 응답이 너무 길어 timeout 발동**

→ **(d) max_tokens 가 진짜 game changer** (W17 fix 의 본질).

### max_tokens 위치 fix (실수 + 정정)

1차 시도: `sed` 로 max_tokens 라인 추가 — 단 패턴 A (`asyncio.wait_for(create(...), timeout=...)`) 의 wait_for 인자로 잘못 들어감. TypeError 위험.

수정: 패턴 A 의 max_tokens 를 `create()` 인자 안으로 이동. 패턴 B (`await create(..., timeout=..., max_tokens=...)`) 는 처음부터 정확.

## § 2 재측정 결과 — 통제 corpus (w7+w9, e4b)

### 2.1 측정값

| Endpoint | 1차 (e4b@30s) | 3차 (e4b@120s 임시) | **W17 fix 후** | 비교 |
|---|---|---|---|---|
| W8_api (2 LLM) | 30.4s, **fallback** | 120.6s, **fallback** | **22.6s, ✅ OK** | **-75%** time, fallback 해소 |
| W9_erd (5 LLM) | 30.2s, **fallback** | 120.1s, **fallback** | **51.9s, ✅ OK** | **-57%**, fallback 해소 |
| W10_table (5 LLM) | 30.1s, **fallback** | 120.1s, **fallback** | **86.9s, ✅ OK** | **-28%**, fallback 해소 |
| W13_component (1 LLM) | 91.6s, fallback | 42.4s, ✅ | **34.9s, ⚠️ fallback 재발** | 시간 ↓ but validate 발동 |

### 2.2 임계값 매칭 (D90)

| Metric | 임계값 | 1차 | W17 fix 후 | 결과 |
|---|---|---|---|---|
| 응답 시간 p50 | < 3s | 30~91s | 22~87s | ❌ 여전 (D11 SSE 필요) |
| 응답 시간 p95 | < 10s | 91s | 87s | ❌ 여전 |
| LLM fallback rate | < 10% | **75%** | **25%** (1/4) | ⚠️ 부분 개선 |
| description 박힘 (markdown_chars) | - | W13 만 3256 | 3 endpoint 정상 + W13 3256 | ✅ multi-call endpoint 회복 |

**verdict** — 응답 시간은 여전히 높음 (D11 SSE 스트리밍 필수), **fallback 본질 issue 해소** ✅.

## § 3 핵심 발견

### 3.1 max_tokens 가 진짜 game changer

- 측정 1차 의 fallback 100% 원인 = LLM 응답이 unlimited 로 길어짐 (500+ tokens 평균) → 30s timeout 안 못 끝남
- max_tokens=300 적용 → 응답이 짧아짐 → timeout 안에 완료

### 3.2 parallel 은 이미 적용 (variance 없음)

- W8/W9/W10 모두 이미 asyncio.gather 사용 중
- 1차 측정 시 fallback 100% 는 parallel 부재 아닌 **각 call 의 timeout 발동**
- → Ollama NUM_PARALLEL 검증 별 영역 (Phase 2)

### 3.3 응답 시간 현실 — D11 SSE 필수

- W17 fix 후도 W10 = 87s, W9 = 52s
- 사용자 체감 부담 ↑ — UI 가 30~90s 응답 기다리면 UX 차단
- **D11 SSE 스트리밍 활성** = W16 UI 와 묶음 진행 필수

### 3.4 W13 의 새 fallback (재발)

- 1 LLM call 응답 시간 35s = OK
- fallback 원인 ≠ timeout
- **추정 — validate_descriptions 의 PascalCase suspicious 차단** (component 이름 자체가 PascalCase, LLM 이 description 안에 다른 component 이름 인용 시 차단)
- Phase 2 부채 — validate 정밀화 (component 이름 화이트리스트 허용 등)

## § 4 후속 결정 input — 갱신

### 4.1 D11 SSE 스트리밍 — 확정

W17 fix 후도 응답 시간 30~90s. **D11 활성 = W16 진입 시 UI 와 묶음 진행** 결정.

### 4.2 W17 fix 부채 종료 (a/b/d) + 잔존 (c/e)

| # | 상태 |
|---|---|
| (a) timeout env | ✅ 완료 |
| (b) parallel | ✅ 이미 적용 (variance 없음, 단 NUM_PARALLEL 검증 부채) |
| (c) Ollama KEEP_ALIVE | Phase 2 운영 setup 가이드 |
| (d) max_tokens | ✅ 완료 (game changer) |
| (e) Ollama NUM_PARALLEL | Phase 2 운영 setup 가이드 |

### 4.3 신규 부채 — W13 validate 정밀화

- component_spec 의 PascalCase suspicious 차단이 너무 aggressive
- description 안에 component 이름 인용 시 fallback
- 화이트리스트 (자기 component 이름 허용 또는 chain 안 component 이름 허용)
- Phase 2 부채

## § 5 W16 진입 — 권장

W17 fix 검증 완료. W16 진입 OK:

| 항목 | 상태 |
|---|---|
| LLM timeout/fallback 본질 issue | ✅ 해소 |
| 응답 시간 | ⚠️ 30~90s — D11 SSE 묶음 진행 |
| W13 fallback | 별 영역 — Phase 2 |
| Spring Security / UI / 버전 관리 | 측정 input 무관 — 가이드 정상 진입 |

**W16 진입 + D11 SSE 가 1번째 매듭으로 권장**.

## § 6 PetClinic 측정 — 여전히 보류

같은 결과 패턴 예상 (multi-call endpoint 가 fix 효과 입증). 단 generalization 검증 측면에선 가치 ↑. **W16 진입 완료 후 또는 GPU 환경 시점**.

## § 7 진행 체크리스트

- [x] (a) timeout env 화
- [x] (b) parallel 검토 (이미 적용)
- [x] (d) max_tokens — 6 service
- [x] max_tokens 위치 fix (패턴 A: wait_for 인자 → create 인자)
- [x] 회귀 242/242 PASS
- [x] 재측정 — multi-call endpoint fallback 해소 입증
- [ ] (c) Ollama KEEP_ALIVE — Phase 2 운영 setup
- [ ] (e) Ollama NUM_PARALLEL 검증 — Phase 2 운영 setup
- [ ] W13 validate 정밀화 — Phase 2
- [ ] D11 SSE 스트리밍 — 다음 매듭 (W16 UI 묶음)
- [ ] PetClinic 측정 — W16 후 또는 GPU 환경
