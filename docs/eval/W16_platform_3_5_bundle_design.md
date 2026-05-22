# W16 § 3.5 — 묶음 출력 1차 design

작성: 2026-05-23
상태: D136~D143 박음 (8 axis). 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.5 reservation → 1차 design (본 문서). § 3.2 Export design (D119~D123) / § 3.4 메타 design (D124~D127) / § 3.3 양식 template design (D128~D135) 위에 박힘.

본 문서 = platform 골격 § 3.5 의 sub-feature 1차 design. 4번째 매듭 (7 sub-section 중 4/7). 남은 매듭: § 3.6 검수 UX / § 3.7 D86 버전 관리 / § 3.1 8 endpoint view UI 통합.

---

## § 0 Self-check (rule)

1. **본질 axis** — 묶음 출력. 8 endpoint 한번에 export — 산출물 platform 의 사용자 가치 핵심 (*"한번에 모든 산출물"*). 142s 직렬 → SSE progressive 의 사용자 체감 차이가 매듭 본질. 가이드 § 2.1 *"산출물 생성·출력"* 직결.
2. **미커버 axis** — 변환 자체 (§ 3.2 박힘), 양식 (§ 3.3 박힘), 메타 (§ 3.4 박힘), 검수 UX 본격 시각화 (§ 3.6 다음), 버전 관리 archive·diff (§ 3.7 다음), endpoint view UI (§ 3.1 다음). 본 매듭은 `confidence_summary` 를 event 에 박아 § 3.6 input.
3. **사용자 가치 단계** — *대규모 호출 사용자 체감* — 단발성 142s blocking → 1 endpoint 완료마다 다운로드 가능. 부분 실패도 끝까지 진행해 7/8 받아도 가치 ↑.
4. **기술 데모 매듭 아님** — 본질 매듭. 묶음은 platform 본질 (가이드 § 2.1 "MinIO/S3 산출물 파일" → 다수 산출물 동시 산출 자연). 1차 = 개별 다운로드만 (3-way 의 .zip / 통합 .docx 는 Phase 2 부채).

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.5 에 reservation 박혔던 2 axis (async pattern / 통합 .docx 책임) 가 매듭 진입 후 **8 axis 로 확장**:

| reservation (골격) | 1차 design (본 매듭) |
|---|---|
| async pattern (직렬 vs gather vs SSE progressive) | D137 — SSE progressive 박음 |
| 통합 .docx 책임 위치 | **1차 미해당** — D136 (1차 = 개별만) 에서 통합 .docx Phase 2 로 빠짐 |
| (reservation 없음) | D136 — 1차 묶음 종류 (개별만) |
| (reservation 없음) | D138 — format 선택 모델 (endpoint × format 매트릭스 picker) |
| (reservation 없음) | D139 — endpoint scope (사용자 서브셋) |
| (reservation 없음) | D140 — 부분 실패 처리 (best-effort) |
| (reservation 없음) | D141 — SSE event 형식 (6 event + sub-decision a~f) |
| (reservation 없음) | D142 — 다운로드 URL (presigned filesystem + TTL 1h) |
| (reservation 없음) | D143 — § 3.7 책임 경계 (1차 휘발성, archive = § 3.7 본격) |

§ 3.3 (8 axis 박음 — D128~D135) 패턴 답습. reservation 초과는 정상 — 매듭 진입 후 본질 발견.

### 1.2 묶음의 본질

W16 UI MVP 사용자 측정값: TTFT ~17.8s (Ask SSE). 8 endpoint 직렬 호출 시 누적 = **142s** — 사용자 blocking 부담 큼. 본 매듭이 *대규모 호출 사용자 체감* 매듭.

선택지 비교:

| 옵션 | 누적 시간 | 사용자 체감 | 구현 복잡도 |
|---|---|---|---|
| 직렬 (현 PoC) | 142s | 142s blocking, 진행률 X | 단순 |
| `asyncio.gather` | ~30s (GPU 동시성 따라) | 30s blocking, 진행률 X | 중간 |
| SSE progressive | 142s 끝까지지만 1 endpoint 완료마다 알림 + 다운로드 | 17.8s 부터 부분 가치 | 중간 (D11 ask/agent 자산 답습) |

박힌 결정 = **SSE progressive (D137)**. 누적 시간 단축이 본질이 아니라 *사용자 부담 분산* 이 본질. `asyncio.gather` 30s 는 GPU 동시성 가정인데 W17 측정 (단일 Ollama 인스턴스) 에선 보장 X (대기 큐). SSE progressive 는 직렬·gather 어느 쪽으로도 backend 분기 가능 (event 인터페이스만 같음) — 미래 확장 자연.

### 1.3 1차 = 개별 다운로드만

골격에 박힌 3-way (개별 / .zip / 통합 .docx) 중 **1차 = 개별만**. 이유:

- **개별** = 사용자가 1 endpoint 완료마다 즉시 다운로드 가능 (SSE progressive 자연). 산출물 검수 흐름과 정합 (검수자가 endpoint 별로 검수).
- **.zip** = 8 endpoint 다 끝나야 zip 생성 가능 — SSE progressive 본질 약화. 운영 시 사용자가 "끝까지 기다려 zip" 가치 검증 후 추가.
- **통합 .docx** = python-docx Section append 패턴 (§ 3.3 base.docx Mixin 답습 가능). 다만 8 산출물 통합 .docx 의 ToC·페이지·표지 구조 별 매듭 필요 — 1차 미박음.

1차 = 개별만 박혔으니 골격 reservation 의 "통합 .docx 책임 위치" axis 는 본 매듭에서 빠짐 → Phase 2 부채 (§ 12).

### 1.4 8 axis 컨펌 (2026-05-23)

| axis | 결정 | D# |
|---|---|---|
| 1 — 묶음 종류 (1차 scope) | 개별만 (.zip / 통합 .docx Phase 2) | D136 |
| 2 — async pattern | SSE progressive (1 endpoint 완료마다 알림) | D137 |
| 3 — format 선택 모델 | (B) endpoint 별 format 매트릭스 picker | D138 |
| 4 — endpoint scope | (B) 사용자 서브셋 checkbox (default 전체) | D139 |
| 5 — 부분 실패 처리 | (B) best-effort (skip + 끝까지) | D140 |
| 6 — SSE event 형식 | event 6 종 (metadata/started/completed/failed/all_completed/error) + sub-decision (a=b, b=a, c=a, d=b, e=a, f=b) | D141 |
| 7 — 다운로드 URL 형식 | (B) presigned filesystem URL + TTL 1h | D142 |
| 8 — § 3.7 책임 경계 | 1차 § 3.5 = 변환·전송·휘발만, archive·재현·diff = § 3.7 본격 | D143 |

---

## § 2 D136 — 1차 묶음 종류 (개별만)

**박힘**: 3-way (개별 / .zip / 통합 .docx) 중 **개별만 1차**, 나머지 Phase 2.

| 옵션 | 1차 채택 | 이유 |
|---|---|---|
| 개별 | ✅ | SSE progressive 자연. 사용자가 endpoint 완료 즉시 다운로드. |
| .zip 묶음 | ❌ Phase 2 | 끝까지 기다려야 zip 생성 — SSE progressive 본질 약화. 운영 시 zip 다운로드 가치 검증 후 추가. |
| 통합 .docx | ❌ Phase 2 | python-docx Section append + 통합 ToC·표지 별 매듭 필요. § 3.3 base.docx Mixin 자산 재사용 가능 — 1차 분량 ↑ 회피. |

**1차 사용자 흐름**:

1. UI 묶음 페이지 진입 → endpoint × format 매트릭스 picker 표시
2. 사용자 endpoint 서브셋 (3~8개) + format 선택 → "묶음 실행" 버튼
3. SSE stream 시작 → 카드 placeholder 표시 (선택한 endpoint 개수)
4. 1 endpoint 완료마다 카드 갱신 + 다운로드 링크 활성
5. 부분 실패 (axis 5 B) 시 빨간 카드 + 에러 메시지
6. 전체 종료 후 요약 (성공/실패 count + 총 시간)

---

## § 3 D137 — async pattern (SSE progressive)

**박힘**: SSE progressive. backend/ai-service 내부 호출은 **직렬 (1차)** + 미래 `asyncio.gather` 분기 가능 (event 인터페이스 안정).

### 3.1 직렬 vs gather 비교

| | 직렬 | `asyncio.gather` |
|---|---|---|
| 총 시간 | 142s (1 endpoint × 17.8s × 8) | ~30s (GPU 동시성 따라) |
| GPU 부담 | 1 회 1 모델 호출 | 동시 8 호출 → 대기 큐 (Ollama default `num_parallel=1`) |
| SSE event 순서 | 시작 순서 그대로 (index 의미) | 완료 순서 (index 의미 흐림) |
| 1차 채택 | ✅ | ❌ Phase 2 |

**1차 직렬 박힌 이유**:
- Ollama default `num_parallel=1` → gather 해도 실질 직렬 (운영 setup E 부채 — `OLLAMA_NUM_PARALLEL` env 박은 후 gather 의미)
- SSE event 의 `index` 가 사용자 *진행 위치* 표현 — 시작 순서 = 사용자 picker 순서 자연
- 부분 실패 (axis 5 B) 처리 단순화 (try/except 1 endpoint 단위)

미래 분기 (Phase 2): `asyncio.gather(*[run_one(ep) for ep in endpoints])` + completion 순서로 event 발행. event schema 동일 — UI 변경 0.

### 3.2 SSE 라이브러리 (재사용)

D11 ask/agent SSE 매듭에서 박힌 자산 답습:
- ai-service: `sse-starlette.EventSourceResponse(ping=10)` (heartbeat 자동, axis 6-f = (b) 박힘)
- UI: `@microsoft/fetch-event-source` (W16 UI MVP 의 askStream 패턴)

### 3.3 timeout · cancellation

- 1 endpoint timeout: ai-service `_LLM_TIMEOUT_S=120` (W17 fix 박힘) 적용. 초과 시 `endpoint_failed` event + 다음 endpoint 계속.
- 사용자 abort: UI `AbortController` → SSE connection close. backend side `request.is_disconnected()` 체크 매 endpoint 종료 후 — 중단 시 진행 중 endpoint 1개만 결과 폐기 후 stream 종료. cleanup (`endpoint_completed` 의 file 삭제) 은 axis 7 의 TTL 1h cron 이 흡수.

---

## § 4 D138 — format 선택 모델 ((B) endpoint × format 매트릭스 picker)

**박힘**: (B) endpoint 별 format 매트릭스 picker.

### 4.1 옵션 비교

| 옵션 | UI | LLM 호출 횟수 | 변환 횟수 | 사용자 가치 |
|---|---|---|---|---|
| (A) 단일 format | 묶음 시작 시 1 format 라디오 | N | N | 단순. 검수자가 endpoint 별 적합 format 다름 (매트릭스 → .xlsx, ERD → .docx) — 1 format 강제 시 손해. |
| (B) endpoint 별 format | endpoint × format 매트릭스 picker | N | N | 검수자 친화. UX 복잡 (1차 picker 학습 비용). |
| (C) 4 format 동시 | endpoint 선택만, format 전체 | N | 4N | 사용자 선택 부담 0. 파일 폭발 (8 × 4 = 32 파일). |

### 4.2 picker UX spec (1차)

```
┌─────────────────────────────────────────────────────┐
│  endpoint × format 선택                              │
├──────────────┬──────┬───────┬───────┬───────────────┤
│              │ .md  │ .docx │ .xlsx │ .ppt          │
├──────────────┼──────┼───────┼───────┼───────────────┤
│ ☑ API 명세    │  ○   │  ●    │  ○    │  ○            │
│ ☑ ERD        │  ○   │  ●    │  ○    │  ○            │
│ ☑ 테이블      │  ○   │  ○    │  ●    │  ○            │
│ ☐ CRUD 매트릭스│      │       │       │               │
│ ☑ 시퀀스      │  ○   │  ●    │  ○    │  ○            │
│ ☐ 컴포넌트    │      │       │       │               │
│ ☐ 단위 테스트  │      │       │       │               │
│ ☐ 영향 분석   │      │       │       │               │
└──────────────┴──────┴───────┴───────┴───────────────┘
       [ 묶음 실행 ]  ← 선택된 endpoint 4개, 4 파일 생성
```

- endpoint checkbox = axis 4 (D139)
- format 라디오 (1 endpoint 당 1 format)
- default = 전체 endpoint 선택 + 각 endpoint 의 *기본 format* (NIA 가이드 기준 .docx)

**기본 format 매핑 (NIA 가이드 § 3.3 D128 답습)**:
- API 명세 → .docx (NIA D8 ↔ W9 매핑 일관, .docx 1차)
- ERD → .docx (NIA D8)
- 테이블 정의서 → .xlsx (검수자 친화 — 컬럼 표 본질)
- CRUD 매트릭스 → .xlsx (매트릭스 본질)
- 시퀀스 → .docx (다이어그램 본질)
- 컴포넌트 → .docx (다이어그램 본질)
- 단위 테스트 → .md (코드 본질, IDE 친화)
- 영향 분석 → .md (개발자 친화)

Phase 2: 사용자 *project 별 default format* localStorage 저장 (§ 3.4 axis 2 패턴 답습).

---

## § 5 D139 — endpoint scope ((B) 사용자 서브셋)

**박힘**: (B) endpoint checkbox picker, default = 전체 선택.

### 5.1 옵션 비교

| 옵션 | 사용자 입력 | 사용자 가치 |
|---|---|---|
| (A) 풀세트 강제 | 없음, 8개 다 실행 | 단순. SI 산출물 패키지 본질 (NIA 가이드 25 필수 ↔ 본 프로젝트 8 endpoint 매핑 정신). 142s blocking 끝까지. |
| (B) 사용자 서브셋 | endpoint checkbox (3~8개 선택) | 검수 단계별 (분석 단계 = ERD+테이블, 설계 단계 = 시퀀스+컴포넌트). 시간 절감. |

### 5.2 운영 시나리오 (1차 사용자 흐름)

**시나리오 A — 분석 단계 검수**: ERD + 테이블 정의서 2개 선택 → ~36s → 검수자가 DB 구조만 빠르게 확인
**시나리오 B — 설계 단계 검수**: API 명세 + 시퀀스 + 컴포넌트 3개 → ~54s → 설계자가 흐름·구조 확인
**시나리오 C — 전체 산출물 패키지**: 8개 전체 → ~142s → 최종 산출물 묶음 (배포 직전)

각 시나리오에서 picker default 시간 단축이 본질 가치.

Phase 2 부채: "기본 묶음 preset" (분석/설계/개발 단계별 사전 정의 묶음 — 1 click 선택).

---

## § 6 D140 — 부분 실패 처리 ((B) best-effort)

**박힘**: (B) best-effort. 1 endpoint 실패 → skip + 다음 endpoint 계속 + 끝에 실패 list 보고.

### 6.1 옵션 비교

| 옵션 | 동작 | 사용자 가치 |
|---|---|---|
| (A) fail fast | 1 실패 → abort, error event, 나머지 중단 | 정합성. 묶음 = atomic 가정. 검수자에겐 7/8 받는 게 낫지만 atomic 기대 시 적합. |
| (B) best-effort | 1 실패 → skip + 다음 계속, 끝에 실패 list 보고 | 운영 친화. 7/8 받는 게 0/8 보다 가치 ↑. 묶음 = bag of artifacts 본질. |
| (C) retry + report | 1 실패 → retry 1회, 그래도 실패하면 (B) | 보강. 일시 오류 (Ollama timeout) 회복. LLM 재호출 비용 ↑. |

### 6.2 best-effort 박힌 이유

- W17 timeout fix 후에도 max_tokens fallback 잔존 → 부분 실패 빈도 0 아님 (운영 측정 필요)
- 묶음 = 산출물 *bag* (각 endpoint 가 독립) — atomic 본질 아님
- 가이드 정신 = 산출물 platform = 검수자 친화 → 부분 결과도 가치

retry (C) 는 Phase 2 부채 — 1차 LLM 재호출 비용 ↑ 회피, 운영 실측 후 max_tokens 가 game changer 효과 (W17 fix 결과) 봐서 결정.

### 6.3 endpoint_failed event 본질

```
event: endpoint_failed
data: {"endpoint_id":"sequence","error_code":"LLM_TIMEOUT",
       "error_summary":"Ollama 응답 120s 초과"}
```

- `error_code` enum: `LLM_TIMEOUT` / `LLM_INVALID_JSON` / `BACKEND_5XX` / `BACKEND_PARSE_ERROR` / `VALIDATE_FAIL` / `UNKNOWN`
- `error_summary` = 사용자 노출 가능한 한 줄 (max 100자) — stack trace 미노출 (보안)
- 풀 detail = backend log (X-Request-Id correlation)

### 6.4 endpoint 별 try/except 패턴

```python
async def stream_bundle(req):
    yield metadata_event(...)
    for idx, ep in enumerate(req.endpoints, start=1):
        yield endpoint_started_event(ep, idx, total)
        try:
            result = await run_one_endpoint(ep)  # 17.8s avg
            file_url = await save_to_filesystem(result, ttl=3600)
            yield endpoint_completed_event(ep, file_url, ...)
        except (asyncio.TimeoutError, ValidationError, HTTPError) as e:
            yield endpoint_failed_event(ep, classify_error(e), str(e)[:100])
        # continue to next endpoint regardless
    yield all_completed_event(...)
```

치명적 (axis 6 박힌 `error` event) 는 운영 abort 만 — DB 다운, ai-service 다운 등. 1 endpoint failure 와 분리.

---

## § 7 D141 — SSE event 형식 (event 6 종 + sub-decision)

**박힘**: event 6 종 + sub-decision (a=b, b=a, c=a, d=b, e=a, f=b).

### 7.1 event 6 종 스키마

| event | payload | trigger |
|---|---|---|
| `metadata` | `{run_id, total_count, endpoints: [{id, format}, ...]}` | stream 시작 직후 1회 |
| `endpoint_started` | `{endpoint_id, index, total}` | endpoint N 호출 직전 |
| `endpoint_completed` | `{endpoint_id, file_url, duration_ms, confidence_summary, llm_fallback_used}` | endpoint N 성공 종료 |
| `endpoint_failed` | `{endpoint_id, error_code, error_summary}` | endpoint N 실패 (best-effort skip) |
| `all_completed` | `{success_count, failed_count, total_duration_ms}` | 8 endpoint 다 처리 끝 |
| `error` | `{error_code, error_summary}` | 치명적 abort (DB·ai-service 다운) |

### 7.2 sub-decision 박힘

| 분기 | 박힘 | 이유 |
|---|---|---|
| **a. LLM token event** | (b) 미포함 | 묶음은 file 단위. token event 박으면 8 endpoint × 수백 token = 수천 event 폭발. D11 ask/agent 가 token 본질. Phase 2 부채. |
| **b. 진행률 표현** | (a) count only (`1/3 완료`) | ETA 는 운영 historical 평균 필요 — 1차 measurement 부족. Phase 2 부채. |
| **c. endpoint_started 포함** | (a) 박음 | SSE progressive 본질 = "지금 뭐 진행 중" 사용자 체감. UI spinner placeholder. |
| **d. endpoint 내부 progress** | (b) 미박음 | endpoint 내부 step 노출은 ai-service 내부 결합도 ↑. Phase 2 (spec/dev SSE progress event 부채) 와 묶임. |
| **e. confidence_summary in event** | (a) 박음 | § 3.4 axis 1 = footer 메타 = confidence + fallback rate 박힘. UI 도 *즉시* 검수 우선순위 신호 — § 3.6 검수 UX input. |
| **f. heartbeat** | (b) 미박음 | `sse-starlette EventSourceResponse(ping=10)` 자동 (D11 박힘). 추가 layer 불필요. |

### 7.3 sample stream (시나리오: ERD/테이블/시퀀스 3개 서브셋, 시퀀스 실패)

```
event: metadata
data: {"run_id":"abc123","total_count":3,"endpoints":[
  {"id":"erd","format":"docx"},
  {"id":"table","format":"xlsx"},
  {"id":"sequence","format":"docx"}
]}

event: endpoint_started
data: {"endpoint_id":"erd","index":1,"total":3}

event: endpoint_completed
data: {"endpoint_id":"erd","file_url":"/api/export/files/abc123/erd.docx",
       "duration_ms":17800,
       "confidence_summary":{"high":4,"medium":1,"low":0},
       "llm_fallback_used":false}

event: endpoint_started
data: {"endpoint_id":"table","index":2,"total":3}

event: endpoint_completed
data: {"endpoint_id":"table","file_url":"/api/export/files/abc123/table.xlsx",
       "duration_ms":15200,
       "confidence_summary":{"high":5,"medium":0,"low":0},
       "llm_fallback_used":false}

event: endpoint_started
data: {"endpoint_id":"sequence","index":3,"total":3}

event: endpoint_failed
data: {"endpoint_id":"sequence","error_code":"LLM_TIMEOUT",
       "error_summary":"Ollama 응답 120s 초과"}

event: all_completed
data: {"success_count":2,"failed_count":1,"total_duration_ms":48400}
```

UI 흐름:
- `metadata` 받으면 카드 3개 placeholder 표시
- `endpoint_started` 받으면 해당 카드에 spinner
- `endpoint_completed` 받으면 spinner → 다운로드 버튼 + confidence chip (HIGH 4, MED 1, LOW 0)
- `endpoint_failed` 받으면 빨간 카드 + 에러 메시지
- `all_completed` 받으면 상단 요약 표시

### 7.4 `confidence_summary` 본질

§ 3.4 axis 1 박힌 footer 메타 = 검수 신호. event 에 박은 이유:
- UI 가 카드 단위에서 *즉시* 검수 우선순위 노출 — 사용자 다운로드 후 안 보고도 검수 순서 결정 가능
- § 3.6 검수 UX 매듭에서 chip 시각화 → 본 event 가 데이터 input

`confidence_summary` 산출 방식 (1차):
- W5 HIGH/MEDIUM/LOW (정형 SQL confidence) — W10/W11 의 D45 휴리스틱 그대로
- W11 D45 confidence 휴리스틱 — search/call_chain/iter/label 4 신호 가중
- W15 risk_level enum — high/medium/low count
- 각 endpoint 의 markdown 응답에서 `confidence_metadata` 필드 추출해 합산

미커버: W14 parse_valid_rate, W12 mermaid_syntax_valid → Phase 2 (다양한 신호 통합 시점).

---

## § 8 D142 — 다운로드 URL ((B) presigned filesystem + TTL 1h)

**박힘**: (B) presigned filesystem URL + TTL 1h.

### 8.1 옵션 비교

| 옵션 | 동작 | 비용 |
|---|---|---|
| (A) inline base64 | event 에 base64 file content 박음 | base64 폭발 (.docx 50KB → 67KB base64). 메모리 ↑. SSE event 크기 제한. |
| (B) presigned filesystem URL | event 에 `/api/export/files/{run_id}/{endpoint}.{ext}` 박음 + GET endpoint | filesystem 저장 (휘발성 — TTL 1h). § 3.7 archive 와 책임 경계 1차 깨끗. |
| (C) signed token URL | (B) + 토큰 검증 layer | 보안 ↑. 1차 W16 Security (D85) 미박음 — 토큰 발급 layer 분리 무리. Phase 2. |

### 8.2 filesystem 구조 (1차)

```
ai-service/
└── exports_tmp/           ← TTL 1h, cleanup cron
    └── {run_id}/          ← UUID4, axis 7 의 stream 시작 시 발급
        ├── erd.docx
        ├── table.xlsx
        └── sequence.docx
```

- `run_id` = UUID4 (예: `f47ac10b-58cc-4372-a567-0e02b2c3d479`) — endpoint guess 불가
- 파일명 = `{endpoint_id}.{ext}` — 1 endpoint 당 1 파일 (axis 3 = 1 format)
- 경로는 ai-service 내부 (FastAPI `StaticFiles` mount 미사용 — GET endpoint 로 한번 더 check)

### 8.3 GET endpoint 신설

`GET /api/export/files/{run_id}/{filename}` — ai-service 신규.

```python
@router.get("/export/files/{run_id}/{filename}")
async def download_export(run_id: str, filename: str):
    path = EXPORTS_TMP / run_id / filename
    if not path.exists():
        raise HTTPException(404, "file expired or not found")
    return FileResponse(path, media_type="application/octet-stream",
                        filename=filename)
```

- TTL check = mtime + 3600s < now → 404 + cleanup cron
- run_id traversal 방어 = `Path` resolve 후 `EXPORTS_TMP` startswith check
- filename traversal 방어 = `filename` 에 `/` 또는 `..` 포함 시 400

### 8.4 cleanup cron

ai-service 내부 `asyncio.create_task` 로 startup 시 backround loop:

```python
async def cleanup_expired_exports():
    while True:
        await asyncio.sleep(600)  # 10min
        cutoff = time.time() - 3600
        for run_dir in EXPORTS_TMP.iterdir():
            if run_dir.stat().st_mtime < cutoff:
                shutil.rmtree(run_dir, ignore_errors=True)
```

- 운영 진입 시 외부 cron (systemd timer) 으로 분리 가능 — 1차 in-process 충분
- 사용자 abort 시 진행 중 endpoint 1개 결과는 다음 cleanup tick 에서 흡수

---

## § 9 D143 — § 3.7 책임 경계

**박힘**: 1차 § 3.5 = 변환·전송·휘발만, archive·재현·diff = § 3.7 D86 본격.

### 9.1 § 3.4 패턴 답습

§ 3.4 axis 3 박힌 패턴 = "메타 영속화 = Export request body 일회성 + DB 미박음, § 3.7 D86 매듭과 책임 분리". § 3.5 도 동일 패턴 답습:

| § | 1차 책임 | § 3.7 본격 책임 |
|---|---|---|
| § 3.2 Export | 변환 (md/docx/xlsx/ppt) | — |
| § 3.3 양식 | template load + append | — |
| § 3.4 메타 | request body input + footer/표지 표시 | DB 영속화 |
| § 3.5 묶음 | 8 endpoint 호출 + SSE event + 휘발 다운로드 (1h) | 묶음 archive + 재현 |

### 9.2 § 3.7 reservation 입력

본 매듭에서 § 3.7 매듭으로 넘기는 reservation:

- `run_id` (UUID4) → § 3.7 의 `artifact.run_id` 자연 (1차 휘발 → archive 전환 시 path 재사용 `artifacts/{project_id}/{endpoint}/{version}/{run_id}.{ext}`)
- `confidence_summary` event → § 3.7 의 `artifact_evaluations` 입력 (가이드 § 6 line 702~712)
- `endpoints[]` + format → § 3.7 의 versioning 단위 (1 run = 1 version, 묶음 1회 = 1 archive set)
- TTL 1h 만료 후 cleanup → § 3.7 archive 박힘 (사용자가 "이 묶음 영구 보존" 토글) 시 cleanup 회피

### 9.3 1차 미박은 영역 (§ 3.7 본격)

- archive 위치 abstraction (filesystem 1차 / S3·MinIO 인터페이스)
- 버전 명명 규칙 (semver / timestamp / incremental)
- diff 가시화 위치
- input source files + config snapshot (재현)
- `artifacts` 테이블 DB 영속화

---

## § 10 schema spec

### 10.1 request

```python
class BundleEndpointSelection(BaseModel):
    id: Literal["api_spec", "erd", "table", "crud_matrix",
                "sequence", "component", "test_gen", "impact"]
    format: Literal["md", "docx", "xlsx", "ppt"]

class BundleExportRequest(BaseModel):
    project_id: str  # § 3.4 메타 일관
    endpoints: list[BundleEndpointSelection]  # axis 4 서브셋 — min_items=1
    metadata: ExportMetadataInput  # § 3.4 박힘 (project_name/author/reviewer + ...)
    # 각 endpoint 별 request body 는 별도 매핑 (run_one_endpoint 내부에서 빌드)
    source_input: BundleSourceInput  # java_sources/entry_points 등 endpoint 공통 입력
```

### 10.2 SSE event payload

```python
class BundleMetadataEvent(BaseModel):
    run_id: str
    total_count: int
    endpoints: list[BundleEndpointSelection]

class EndpointStartedEvent(BaseModel):
    endpoint_id: str
    index: int  # 1-based
    total: int

class ConfidenceSummary(BaseModel):
    high: int
    medium: int
    low: int

class EndpointCompletedEvent(BaseModel):
    endpoint_id: str
    file_url: str  # /api/export/files/{run_id}/{endpoint}.{ext}
    duration_ms: int
    confidence_summary: ConfidenceSummary
    llm_fallback_used: bool

class EndpointFailedEvent(BaseModel):
    endpoint_id: str
    error_code: Literal["LLM_TIMEOUT", "LLM_INVALID_JSON",
                        "BACKEND_5XX", "BACKEND_PARSE_ERROR",
                        "VALIDATE_FAIL", "UNKNOWN"]
    error_summary: str  # max 100자

class AllCompletedEvent(BaseModel):
    success_count: int
    failed_count: int
    total_duration_ms: int

class FatalErrorEvent(BaseModel):
    error_code: str
    error_summary: str
```

### 10.3 endpoint URL

| URL | method | 책임 |
|---|---|---|
| `POST /api/export/bundle?stream=true` | POST | SSE stream — 묶음 실행 |
| `GET /api/export/files/{run_id}/{filename}` | GET | 휘발성 파일 다운로드 (TTL 1h) |

`POST /api/export/bundle` 의 `?stream=false` (비-stream 옵션) 은 **1차 미박음** — SSE progressive 가 본질 가치, sync 묶음은 142s blocking 으로 가치 X. Phase 2 도 미박을 가능성 ↑.

---

## § 11 구현 분량 예상

| 모듈 | 신규/수정 | 분량 |
|---|---|---|
| `routers/export.py` — `/api/export/bundle` SSE + `/api/export/files/{run_id}/{filename}` | 신규 ~80 줄 | 80 |
| `services/bundle_service.py` — `stream_bundle` generator + endpoint dispatcher | 신규 ~150 줄 | 150 |
| `services/bundle_endpoints/` — 8 endpoint dispatcher (W8~W15 각각 1 wrapper) | 신규 ~120 줄 (8 × ~15) | 120 |
| `services/file_storage.py` — `exports_tmp/` 저장 + cleanup cron | 신규 ~60 줄 | 60 |
| `schemas/bundle.py` — request + event 6 종 | 신규 ~80 줄 | 80 |
| `utils/confidence_summary.py` — 8 endpoint 별 confidence_metadata 추출 + 합산 | 신규 ~50 줄 | 50 |
| 단위 테스트 | 신규 ~200 줄 (event 흐름 / best-effort / TTL / picker scope) | 200 |
| e2e 테스트 | 신규 ~80 줄 (1 endpoint 묶음 + 부분 실패 시나리오) | 80 |
| UI 측 — bundle picker + SSE consumer + 카드 표시 | 신규 ~250 줄 (`BundlePanel.tsx` + `useBundleStream.ts` + matrix picker) | 250 |
| **합계** | | **~1070 줄** |

§ 3.2 (~750~900 줄) 다음 큰 분량. 단 § 3.5 = 기존 자산 wrap 본질 (W8~W15 endpoint 재호출 + § 3.2 Export wrap) — 코드 복잡도는 분량만큼 안 큼. SSE 흐름 부분이 본질.

---

## § 12 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| .zip 묶음 다운로드 (8 endpoint 다 끝나면 zip 생성) | axis 1 D136 | ⭐⭐ (운영 시 zip 가치 검증 후) |
| 통합 .docx (8 산출물 1 파일 통합 — python-docx Section append + § 3.3 base.docx Mixin 답습) | axis 1 D136 | ⭐⭐ (운영 시 통합 산출물 가치 검증 후 — 별 매듭 분량 큼) |
| `asyncio.gather` 분기 + Ollama `OLLAMA_NUM_PARALLEL` env | axis 2 D137 | ⭐⭐ (W17 운영 setup E 부채 와 묶임) |
| project 별 default format localStorage 저장 | axis 3 D138 | ⭐ (§ 3.4 axis 2 패턴 답습) |
| 기본 묶음 preset (분석/설계/개발 단계별 사전 정의 묶음 — 1 click 선택) | axis 4 D139 | ⭐⭐ (사용자 가치 ↑) |
| retry + report (axis 5 (C) — LLM timeout 1회 재시도) | axis 5 D140 | ⭐ (운영 실측 후 max_tokens 효과 봐서 결정) |
| LLM token event forwarding (D11 ask/agent 의 token event 묶음 안에서도 노출) | axis 6 D141 a | ⭐ (event 폭발 — 운영 가치 검증 후) |
| ETA 표현 (운영 historical 평균 기반) | axis 6 D141 b | ⭐ (1차 측정 후) |
| endpoint 내부 step 노출 (예: `endpoint_progress {endpoint_id, step:"llm_call"}`) | axis 6 D141 d | ⭐ (spec/dev SSE progress event 부채 § 5 와 묶임) |
| W14 parse_valid_rate + W12 mermaid_syntax_valid → confidence_summary 통합 | axis 6 D141 e | ⭐⭐ (검수 신호 다양화) |
| signed token URL (axis 7 (C)) + W16 Security 토큰화 | axis 7 D142 | ⭐⭐ (운영 진입 직전, D85 묶임) |
| 외부 cron cleanup (systemd timer) 분리 | axis 7 D142 | ⭐ (운영 진입 시) |

---

## § 13 평가 metric

| metric | 의미 | 측정 |
|---|---|---|
| 묶음 첫 endpoint TTFB | `metadata` event 까지 시간 | SSE stream 측정 (UI 측 `EventSource.onopen`) |
| 1 endpoint avg duration | `endpoint_completed.duration_ms` 평균 | 8 endpoint 별 historical 평균 (ETA 입력) |
| 묶음 총 duration | `all_completed.total_duration_ms` | 1차 ≈ 142s 예상, 운영 측정 후 비교 |
| 부분 실패율 | `failed_count / total_count` | best-effort 실효 측정 — 5% 이상이면 axis 5 (C) retry 검토 |
| 파일 다운로드 율 | `file_url` 발급 vs GET endpoint 실제 호출 | UX 측정 — 사용자가 검수 가치 어떻게 보는지 |
| TTL 만료 후 cleanup | `exports_tmp/` 디렉토리 size 시간별 trend | cleanup cron 정상 동작 검증 |
| 사용자 abort 율 | SSE close 시점 / `all_completed` 대비 | UX 부담 측정 — 50% 이상이면 axis 4 (B) preset 부채 우선순위 ↑ |

---

## § 14 외부 자산 / 참조

- **D11 ask/agent SSE 자산** — `sse-starlette.EventSourceResponse(ping=10)` + `@microsoft/fetch-event-source` (W16 UI MVP 의 askStream 패턴)
- **§ 3.2 Export design** (`b437808`) — `ExportRequest` / `?format=` query 패턴
- **§ 3.4 메타 design** (`2cbfcbf`) — `ExportMetadataInput` + footer confidence 박힘 (event payload 의 `confidence_summary` 원천)
- **§ 3.3 양식 template design** (`W16_platform_3_3_template_design.md`) — 기본 format 매핑 (NIA 가이드 D8/D9/D3/D11 기준 .docx 1차)
- **W17 fix** (`feat/w17-runtime-fix`) — `_LLM_TIMEOUT_S=120` 적용 (axis 5 best-effort timeout 기준)

---

## § 15 다음 매듭

본 매듭 종료 후 platform 골격 § 3 의 7 sub-section 중 **4/7 완료** (§ 3.2 / § 3.3 / § 3.4 / § 3.5). 남은 매듭:

| 매듭 | 의존 input | 우선순위 |
|---|---|---|
| § 3.6 검수 UX | § 3.4 + § 3.5 event 박힌 confidence_summary → UI 시각화 매듭 | ⭐⭐⭐ 다음 |
| § 3.7 D86 버전 관리 | § 3.5 의 `run_id` + filesystem 자산 → archive 매듭 | ⭐⭐ |
| § 3.1 8 endpoint view UI 통합 | § 3.2~§ 3.7 모든 매듭 박힌 후 UI 페이지 통합 | ⭐ (마지막) |

§ 3.6 가 다음 자연: § 3.5 event 의 `confidence_summary` 가 input — chip 시각화 / 정형 vs LLM 보강 구분 marker (sentinel 주석) 매듭.
