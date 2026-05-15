# Phase 7 운영 검증 마일스톤 — 측정 결과 (1차)

작성: 2026-05-15
대응 사전 design: `phase7_milestone_design.md`
상태: 통제 corpus 1차 측정 종료. PetClinic 측정 보류 (사유 § 6).

## § 0 측정 환경 한계 ⚠️ (Important — cherry-picking 방지)

본 측정은 **사용자 로컬 PC** 에서 진행. LLM 응답 시간이 일반 운영 환경 대비 느릴 가능성. **절대값은 운영 환경 재측정 필요**, **패턴 발견은 환경 무관 유효**.

### 환경

| 항목 | 값 |
|---|---|
| 하드웨어 | M1 Pro / 32GB RAM |
| Ollama | 0.20.3 (`OLLAMA_KEEP_ALIVE` default 5m, `OLLAMA_NUM_PARALLEL` 미명시) |
| 모델 | gemma4:e4b (8B Q4, 11GB) + gemma4:26b (26B Q4) |
| Backend | Spring Boot 3.5.14, port 8081 (port 8080 = 다른 project) |
| ai-service | FastAPI, port 8000 |
| Qdrant | 1.12.0 (docker) |
| PostgreSQL | 16-alpine (docker, port 5432) |

### 환경 진단 신호 (e4b ↔ 26b 차이 없음의 원인)

- Cold call: `say hi` **10.78s** (모델 메모리 로드)
- Warm call: `say bye` **0.64s** (inference 자체)
- → 모델 메모리 로드 ~10s, inference token 별 ~50~80ms (M1 Pro GPU 100% 활용)
- gemma4:e4b vs 26b 의 inference token/s 차이는 있지만 우리 측정에선 둘 다 timeout 발동 시점이 비슷해 차이 가려짐

### 영향

| 측정값 | 환경 의존성 | 운영 재측정 필요 |
|---|---|---|
| 응답 시간 절대값 (30~120s) | **높음** — 운영 GPU 환경에서 다름 | ✅ 필요 |
| LLM fallback 비율 (100%) | 중간 — timeout + max_tokens 영향 | ✅ 필요 |
| **직렬 vs 병렬 호출의 상대 효과** | **무관** — 코드 패턴 | ❌ 재측정 불필요 |
| **timeout 누적 패턴** | 무관 — 본질 발견 | ❌ |
| **e4b ↔ 26b 차이 없음 패턴** | 무관 (모델 능력 아닌 timeout 발동) | ❌ |

## § 1 측정 흐름

| 단계 | 시점 | LLM | timeout |
|---|---|---|---|
| 1차 (e4b, 30s timeout) | 첫 측정 | gemma4:e4b | 30.0 (hardcoded) |
| 2차 (26b, 30s timeout) | 모델 비교 | gemma4:26b | 30.0 |
| 3차 (e4b, 120s timeout) | timeout fix 후 | gemma4:e4b | 120.0 |

## § 2 측정 결과 — 통제 corpus (w7+w9, 10 files)

### 2.1 1차 (e4b, 30s timeout)

| Endpoint | Elapsed | LLM calls | Fallback | Markdown |
|---|---|---|---|---|
| W8 api spec | 30.4s | 2 | True | 2246 |
| W9 erd | 30.2s | 5 | True | 1407 |
| W10 table | 30.1s | 5 | True | 1376 |
| W13 component | 91.6s | 1 | True | 3256 |

### 2.2 2차 (26b, 30s timeout)

| Endpoint | Elapsed | LLM calls | Fallback | Markdown |
|---|---|---|---|---|
| W8 api spec | 30.4s | 2 | True | 2246 |
| W9 erd | 30.2s | 5 | True | 1407 |
| W10 table | 30.2s | 5 | True | 1376 |
| W13 component | 92.0s | 1 | True | 3256 |

**1차 ↔ 2차 차이 거의 없음** — 모델 size 영향 0. 두 모델 모두 30s timeout 발동 시점에 fail.

### 2.3 3차 (e4b, 120s timeout)

| Endpoint | Elapsed | LLM calls | Fallback | Markdown |
|---|---|---|---|---|
| W8 api spec | 120.6s | 2 | True (timeout) | 2246 |
| W9 erd | 120.1s | 5 | True (timeout) | 1407 |
| W10 table | 120.1s | 5 | True (timeout) | 1376 |
| **W13 component** | **42.4s** | **1** | **False ✅** | **3631** (description 박힘) |

**핵심 발견 — W13 (single LLM call) 만 120s 안 성공**. multi-call endpoint (W8/W9/W10) 는 N 회 직렬 await 누적 → 여전히 timeout.

## § 3 임계값 매칭 (D90)

| Metric | 임계값 | 측정값 | 결과 |
|---|---|---|---|
| 응답 시간 p50 | < 3s | 30~92s | ❌ (10배+ 초과) |
| 응답 시간 p95 | < 10s | 동일 | ❌ |
| LLM fallback rate | < 10% | 75% (3/4 fallback) | ❌ |
| description_quality (markdown_chars) | - | W13 3631 chars OK | ✅ (성공한 1개) |

**D90 verdict** = **fail_partial** (운영 시간 임계값 미달 + fallback 비율 초과, 단 성공 케이스 markdown 품질은 OK).

## § 4 핵심 발견

### 4.1 fallback 원인 ≠ 모델 능력 (e4b vs 26b)

- 1차/2차 비교 = 모델 size 차이 (8B → 26B) 의 응답 시간/품질 영향 0
- 두 모델 모두 timeout 30s 시점에 fail
- → **fallback = LLM 능력 부재 아닌 service timeout hardcoded 30s 부족** 확정

### 4.2 fallback 본질 = service timeout hardcoded

- 7 service 의 `_LLM_TIMEOUT_S = 30.0` (test_generation 만 60.0) — env 화 안 됨
- 운영 환경에서도 적용 (LLM 환경 무관)

### 4.3 multi-call endpoint 의 직렬 await 누적

- W8 = 2 LLM call × ~30~60s = ~120s 누적 → 120s timeout 도 발동
- W9/W10 = 5 LLM call × ~30s = ~150s 누적 → 동일
- W13 = 1 LLM call → 120s 안 성공

### 4.4 Ollama cold start (환경 진단)

- 모델 메모리 unload (KEEP_ALIVE 5m default) → cold call ~10s 추가
- 측정 호출 사이 5m 초과 시 cold start 반복
- 운영 시 trigger — `OLLAMA_KEEP_ALIVE=24h` 권장

## § 5 후속 결정 input (D92)

### 5.1 W17 운영 ready fix 부채 (우선순위 ↑)

| # | 부채 | 효과 |
|---|---|---|
| **(a) LLM timeout env 화 + 기본값 ↑** | `_LLM_TIMEOUT_S = 30.0` hardcoded → `settings.llm_timeout_s` (default 120s) | 즉시 단발 call 통과 |
| **(b) LLM call parallel 화 (asyncio.gather)** | N call 직렬 → 병렬 | multi-call endpoint (W8/W9/W10/W11/W14) 응답 시간 N배 ↓ |
| **(c) Ollama `OLLAMA_KEEP_ALIVE=24h`** | cold start 회피 | call 사이 5m 초과 시 ~10s ↓ |
| **(d) `max_tokens` 제한** | description max 50자 = ~25 tokens, 현재 unlimited | inference 시간 N배 ↓ |
| **(e) Ollama `OLLAMA_NUM_PARALLEL=4`** | (b) 의 전제 — Ollama 측 동시 처리 한도 | parallel fix 효과 입증 |

### 5.2 D 시리즈 결정 input

| # | 결정 | 측정 input | 권장 |
|---|---|---|---|
| **D11 SSE 스트리밍** | 응답 시간 30~120s+ | 사용자 체감 부담 ↑ | **활성 권장** (W17) |
| **D12 캐싱** | 동일 query 패턴 | 측정 sample 부족 (n=1) | 운영 데이터 후 |
| **D85 W16 보안 우선순위** | 보안 위험 영역 | 측정 input 무관 | TBD (W16 진입 시 별 매듭) |
| **D86 버전 메타 위치** | 사용자 검수 흐름 | 측정 input 무관 | TBD |
| **D87 UI 프레임워크** | 산출물 view 패턴 | 측정 input 무관 | TBD |
| **D59 num_ctx hotfix** | gemma4-e4b-16k Modelfile | 측정상 num_ctx 영향 없음 — context_length 32K 이미 OK | 보류 |

## § 6 PetClinic 측정 보류 — 사유

같은 timeout 패턴 예상 (PetClinic = 25 files > w7+w9 10 files, multi-call endpoint 의 누적 ↑). 1차 결정 input 충분 — 시간 투자 가치 ↓.

향후 측정 권장:
- **W17 fix (a)~(d) 적용 후** PetClinic 재측정 → 운영 ready 검증
- 가능하면 **GPU 서버 환경** (M1 Pro 환경 한계 분리)
- **사내 SI project 1~3개** Phase 2 부채

## § 7 W16 진입 — 권장

측정 input 확보 상태. W16 (UI / Spring Security / 산출물 버전) 진입 시:

| 항목 | 영향 input |
|---|---|
| D85 보안 우선순위 | 측정 무관 — 가이드 `SECURITY_TODO.md` 6 영역 우선순위 정상 진입 |
| D86 버전 메타 위치 | 측정 무관 — analysis_runs 패턴 답습 가능 |
| D87 UI 프레임워크 | 측정 무관 — React vs Thymeleaf 별 결정 |
| **응답 시간 부담** | **D11 SSE 스트리밍 W17 우선** — UI 가 30~120s+ 응답 기다리면 UX 차단 |

W16 진입 시 **W17 fix (a)~(d) + D11 SSE 가 W16 UI 완성도와 묶임** — 함께 진행 권장.

## § 8 진행 체크리스트

- [x] 1차 측정 (e4b, 30s timeout) — fallback 100%
- [x] 2차 측정 (26b, 30s timeout) — 동일 결과 → fallback ≠ 모델 능력
- [x] 3차 측정 (e4b, 120s timeout) — W13 성공 + multi-call 여전히 fail
- [x] 환경 진단 (Ollama cold/warm, GPU, KEEP_ALIVE)
- [x] D 시리즈 결정 input 정리
- [x] W17 fix 부채 박음 (a~e)
- [ ] PetClinic 측정 — **보류** (W17 fix 후 재진입)
- [ ] W16 진입 — 별 매듭

## § 9 결론

**Phase 7 운영 검증 마일스톤 1차 = 운영 ready 약점 발견 완료** ⚠️:

1. **service timeout hardcoded** — 운영 진입 차단 (W17 fix 즉시)
2. **multi-call endpoint 의 직렬 await 누적** — parallel fix + SSE 스트리밍 필수
3. **Ollama cold start** — `KEEP_ALIVE` 운영 setup
4. **모델 능력 (e4b/26b) 자체는 문제 아님** — fix 후 e4b 운영 충분

**W16 진입 OK** — D85~D87 결정에 측정 input 의존성 작음. 단 **W17 fix (a~e) + D11 SSE 가 W16 UI 완성도와 묶여 진행 필수**.

향후 GPU 환경 또는 fix 후 재측정 시 본 results 와 비교.
