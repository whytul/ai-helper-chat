# W16 — 산출물 platform 본격 설계 (골격)

작성: 2026-05-17
상태: 골격 (skeleton). § 3 sub-feature 1차 design 은 후속 매듭에서 채움.
관련: `phase4_retro.md` § 5/§ 6 (50% 완료 인지 + self-check rule), `W16_ui_mvp_design.md` (PoC 0차 = UI 기술 스택), `SI_LLM_구축_가이드_1.md` § 1.1 / § 2.1 / § 6 / § 마무리.

본 문서 = **별 design 문서**. W16 UI MVP 1+2차 (`W16_ui_mvp_design.md`) 는 PoC 0차 (기술 스택 입증). 본 문서가 *프로젝트 본질* (SI 산출물 platform) 의 본격 설계.

---

## § 0 Self-check (의무, `phase4_retro.md` § 6 rule)

1. **본질 axis** — 다루는 axis: *Export / 양식 / 메타 / 묶음 / 검수 / 버전 / 8-endpoint view*. 가이드 § 2.1 의 "산출물 생성·**출력**" / "**메타데이터 관리**" / "MinIO/S3 (**산출물 파일**)" 직결.
2. **미커버 axis 명시** — 다루지 *않는* axis: 보안 (D85 W16 a1 별 매듭), 멀티모달 양방향 변환 (가이드 § 3.4, Phase 2), 메뉴-기능 매트릭스 (가이드 § 1.1 미커버 발견, Phase 2), `.hwp` / `.pdf` Export (1차 미스코프), artifacts 테이블 본격 영속화 (D86 동반 또는 후속).
3. **사용자 가치 단계** — *Export 파일 + 검수 UI + 승인 흐름*. UI MVP 1+2차 = "백엔드 endpoint + 화면 view" 까지였음. 본 매듭 = 그 *다음* 모든 단계.
4. **기술 데모 매듭 명시** — 본 매듭은 기술 데모 아님. 본질 매듭. `W16_ui_mvp_design.md` 가 기술 데모 (PoC 0차) 였음 — 본 문서로 본질 합류.

---

## § 1 본질 / 배경

### 1.1 핵심 발견 (2026-05-17 사용자 가치 검증 단계)

사용자 인용: *"이 프로젝트는 산출물 양식에 맞춘 산출물 파일을 뽑아내는거다. 그게 고려된거라 보이나?"*

솔직 평가: **NO**. Phase 4~6 의 8 endpoint (W8~W15) 는 백엔드 *생성 기능* 만 완료. **산출물 platform** (Export 파일 / 양식 템플릿 / 메타데이터 / 묶음 / 버전 관리 / 검수 UX) 미커버. **산출물 endpoint = 50% 완료** (생성 ✅, platform ❌).

`phase4_retro.md` § 5 갱신 + § 6 self-check rule 박음. 본 문서가 후속 매듭.

### 1.2 가이드 발췌 정리

| 위치 | 발췌 | 본 매듭과 관련 |
|---|---|---|
| § 1.1 line 50-52 | 설계/분석/개발 보조 산출물 3 분류 | 8 endpoint 매핑 + **메뉴-기능 매트릭스 미커버 발견** (Phase 2) |
| § 2.1 line 88·91 | Backend 책임 "산출물 생성·**출력**" / "**메타데이터 관리**" | 본 매듭 본질 = 출력 + 메타 |
| § 2.1 line 108 | Data Layer "MinIO/S3 (**산출물 파일**)" | 1차 = 로컬 FS / 사내 S3 추상화 layer (§ 3.7) |
| § 3.4 line 309~347 | 256K 컨텍스트 + 멀티모달 양방향 변환 | Phase 2 부채 (멀티모달 양방향) |
| § 4 line 569 | W16 = UI / 권한 / **산출물 버전 관리** | D86 → 본 매듭과 동반 또는 § 3.7 분리 |
| § 6 line 702~712 | `artifact_evaluations` 테이블 + `REFERENCES artifacts(id)` | **artifacts 테이블 가정 = 미커버**, 본 매듭과 묶임 |
| § 마무리 line 963 | "도메인 특화 — **한국 SI 산출물 양식에 집중**" | 양식 = 본질 |

### 1.3 PoC 0차 자산 (UI MVP 1+2차) — 본 매듭 input

| 자산 | 값 |
|---|---|
| Frontend stack | React 19 + TS + Vite 7 + Tailwind 3.4 (`ai-helper-ui/`) |
| 측정값 | TTFB 35ms / TTFC 553ms / TTFT 17.8s (ask SSE, PetClinic corpus) |
| 컴포넌트 | Sidebar / AskPanel / ErdPanel / Markdown / Mermaid |
| 활성 endpoint view | 2/15 (ask + erd) — 나머지 13 endpoint view 미커버 |

측정값 함의: 8 endpoint 묶음 호출 시 누적 시간 ≈ 8 × 17.8s = **~142s** (직렬). async pattern 필수 → § 3.5 묶음 출력 설계 input.

---

## § 2 1차 MVP scope (사용자 컨펌 2026-05-17)

| 항목 | 1차 MVP | Phase 2 |
|---|---|---|
| 파일 형식 | `.md` (재사용 0 비용) + `.docx` (python-docx) + `.xlsx` (openpyxl) + `.ppt` (python-pptx) | `.hwp` (pyhwpx 취약), `.pdf` (.docx → .pdf 전환) |
| Export 단위 | **3-way 동시 제공** — 개별 / .zip 묶음 / 통합 `.docx` (1 파일) | — |
| 표지/헤더 메타 | 프로젝트명 / 생성자 / 검수자 (3개) | 버전 / git sha / timestamp / confidence 요약 / fallback rate / source corpus / input file/dir |
| 양식 template | **프로젝트마다 다름** (동적 주입 layer) / 1차 sample = 행안부 표준 | 회사·고객별 template 파일 업로드 UX |
| 검수 UX | confidence chip (W5 HIGH/MEDIUM/LOW) + LLM fallback 경고 + 정형 vs LLM 보강 구분 | 승인 흐름 (반려/수정 요청), 검수 의견 코멘트 |
| 산출물 버전 관리 (D86) | **본 매듭 동반** — archive (file system) + diff (markdown text-diff) + 재현 (input/config snapshot) | DB 영속화 (`artifacts` 테이블), 버전 tree, branch 비교 |
| 8 endpoint view | UI 13 endpoint view 추가 (ask·erd 외) — `/api/spec/{api,table,crud-matrix,sequence,component}` + `/api/dev/{test-gen,impact}` + `/api/agent` | spec/dev SSE progress event 시각화 |

---

## § 3 Architecture (sub-feature 별 1차 design 은 후속 매듭)

각 sub-section 은 *책임·input·output·결정 큐 reservation* 만 박음. 1차 design 본문은 후속 매듭에서 별 문서 또는 본 문서 patch.

### § 3.1 8 endpoint view (UI 페이지 13개 보강)

- 책임: ask + erd 외 13 endpoint 의 React 페이지·컴포넌트 추가.
- input: 각 endpoint 의 응답 schema (markdown + 정형 메타).
- output: 페이지별 markdown 렌더 + Mermaid 분기 + 정형 메타 카드 (controllers/entities/cells 등) + Export 버튼.
- 후속 매듭: `W16_ui_platform_design_3_1_endpoints.md` 또는 본 문서 patch.

### § 3.2 Export layer

- 책임: markdown → `.docx` / `.xlsx` / `.ppt` 포맷 변환.
- input: endpoint markdown + 정형 메타 (정형 데이터는 표·Mermaid 분기 시 활용).
- output: `bytes` (binary file). UI 다운로드 자연.
- 변환 라이브러리: python-docx (.docx) / openpyxl (.xlsx) / python-pptx (.ppt). pandoc 통일 옵션도 검토 (D-? reservation).
- 책임 위치: ai-service `routers/export.py` 신규 그룹 (`/api/export/*`) 또는 endpoint 별 `?format=docx` query. 결정 큐 D-?.
- Mermaid → 이미지 변환 필요 (`.docx`·`.ppt`·`.xlsx` 는 Mermaid render X) — mermaid-cli (CLI) 또는 mermaid.ink (HTTP, 망분리 부적합). 결정 큐 D-?.

### § 3.3 양식 template 주입

- 책임: 행안부 표준 등 양식 파일을 endpoint 출력에 *주입*. 표지·머릿말·로고·페이지 번호·서식 (글꼴·간격) 등.
- input: template 파일 (`.docx` Word template = python-docx Document base) + endpoint 산출물 + § 3.4 메타.
- output: 양식 적용된 binary.
- 1차 sample: 행안부 정보화사업 표준 양식 (공공 문서). 하드코딩 X, 동적 주입 layer 필수 — *양식 추상화 = 본질*.
- 결정 큐 D-?: template 저장 위치 (filesystem / DB / 사용자 업로드), template ↔ endpoint 매핑 (1:1 vs 1:N vs 사용자 선택).

### § 3.4 메타데이터

- 책임: 표지·헤더·footer 에 들어갈 메타.
- 1차 표지 3개: 프로젝트명 / 생성자 / 검수자.
- 1차 footer (자동 주입 후보): 버전 / source git sha / 생성 timestamp. **사용자 1차 선택 안 함** — design 단계 재확인 필요 (D-? reservation: footer 메타 박을지 표지만 박을지).
- 책임 위치: backend (자동 주입) + UI 입력 form (사용자 입력).

### § 3.5 묶음 출력 (3-way 동시)

- 책임: 8 endpoint 한번에 export. 개별 / .zip / 통합 .docx 3-way.
- async pattern 결정 큐 D-?: 직렬 (142s) / asyncio.gather (≈ 30s, GPU 동시성 따라) / 부분 progressive (SSE 1 endpoint 완료마다 사용자에게 알림).
- 통합 .docx (Sub Document 패턴) 책임 위치: ai-service vs backend.
- .zip file naming convention: `{project}_{endpoint}_{version}.{ext}`.

### § 3.6 검수 UX

- 책임: 산출물에 LLM 보강·정형 부분 시각화. 사용자가 검수 시 *어디부터 봐야 하나* 명확화.
- 자산: W5 HIGH/MEDIUM/LOW + W11 D45 confidence 휴리스틱 + W15 risk_level enum + W14 parse_valid_rate + 8 endpoint 공통 `GenerationMetadata` (llm_fallback_used / llm_calls).
- output 분기:
  - markdown 본문 → confidence chip (정형 ✅ 옆 LLM 보강 부분에 chip)
  - 산출물 표지 영역 → 종합 chip (HIGH/MEDIUM/LOW count + fallback rate)
  - fallback 발생 시 → 경고 카드 (어떤 endpoint·왜)
- 결정 큐 D-?: chip 시각화 방식 (색깔·아이콘·텍스트), 정형 vs LLM 보강 구분 marker (markdown comment `<!-- llm:start -->` 등 sentinel?).

### § 3.7 D86 산출물 버전 관리 (본 매듭 동반)

- 책임: 산출물 archive + diff + 재현.
- 1차 (filesystem-only):
  - archive 위치: `artifacts/{project_id}/{endpoint}/{version}/{timestamp}.{ext}` (가이드 § 2.1 의 MinIO/S3 abstraction layer prototype).
  - diff: markdown text-diff (W12·W15 의 마크다운 보존 자산).
  - 재현 snapshot: input source files + config (model / num_ctx / corpus_name) JSON.
- Phase 2 (DB 영속화): `artifacts` 테이블 (가이드 § 6 line 705 가정), 버전 tree, branch 비교, `artifact_evaluations` (가이드 § 6 line 702~712).
- 결정 큐 D-?: 버전 명명 규칙 (semver? timestamp? incremental?), diff 가시화 위치 (UI inline / 별 페이지), 저장 quota.

---

## § 4 결정 큐 D119~

본 매듭 진입 시 박을 결정 슬롯 reservation. 1차 design 진입 시점에 D119~ 번호 박음 (`project_outstanding_work.md` § 2 결정 큐 추가).

| 후보 # | 사항 | sub-feature | 시점 |
|---|---|---|---|
| D-? | 변환 라이브러리 — 포맷별 직접 (python-docx/openpyxl/python-pptx) vs pandoc 통일 | § 3.2 | 1차 design 진입 |
| D-? | Mermaid → 이미지 변환 — mermaid-cli (망분리 OK) vs mermaid.ink (cloud) vs 사전 SVG embed | § 3.2 | 1차 design 진입 |
| D-? | Export endpoint 위치 — `/api/export/*` 신규 그룹 vs 기존 endpoint `?format=docx` | § 3.2 | 1차 design 진입 |
| D-? | template 저장 — filesystem / DB / 사용자 업로드 | § 3.3 | 1차 design 진입 |
| D-? | template ↔ endpoint 매핑 — 1:1 / 1:N / 사용자 선택 | § 3.3 | 1차 design 진입 |
| D-? | footer 자동 메타 — 박을 항목 (버전·git sha·timestamp) 결정 | § 3.4 | 1차 design 진입 |
| D-? | 묶음 async pattern — 직렬 vs gather vs SSE progressive | § 3.5 | 1차 design 진입 |
| D-? | 통합 `.docx` 책임 위치 — ai-service vs backend | § 3.5 | 1차 design 진입 |
| D-? | confidence chip 시각화 방식 — 색·아이콘·텍스트 | § 3.6 | 1차 design 진입 |
| D-? | 정형 vs LLM 보강 구분 marker — sentinel 주석 / DOM annotation | § 3.6 | 1차 design 진입 |
| D-? | 버전 명명 규칙 — semver / timestamp / incremental | § 3.7 | 1차 design 진입 |
| D-? | archive 저장 위치 abstraction — filesystem 1차 / S3·MinIO 인터페이스 정의 | § 3.7 | 1차 design 진입 |
| D-? | diff 가시화 위치 — UI inline / 별 페이지 | § 3.7 | 1차 design 진입 |

총 13개 결정 슬롯 reservation. 1차 design 매듭마다 4~6개 박는 식으로 분배 예상.

---

## § 5 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| `.hwp` Export (공공·행안부 제출 표준) | § 2 사용자 컨펌 | ⭐⭐ (행안부 sample = template, 제출 형식까지 .hwp 자연 흐름) |
| `.pdf` Export (.docx → .pdf 전환) | § 2 사용자 컨펌 | ⭐ |
| **메뉴-기능 매트릭스** (가이드 § 1.1 분석 산출물, 8 endpoint 미커버 발견) | § 1.2 | ⭐⭐ (가이드 명시 분류 누락) |
| 멀티모달 양방향 변환 (디자인 이미지 → 컴포넌트 / ERD 이미지 → JPA) | § 1.2 § 3.4 | ⭐ (현 Ollama gemma4:e4b 멀티모달 미지원 - 26b 운영 시점) |
| `artifacts` 테이블 DB 영속화 (filesystem → DB) | § 3.7 | ⭐⭐ (운영 진입 직전) |
| `artifact_evaluations` 영속화 (가이드 § 6) | § 3.7 | ⭐ (운영 검증 마일스톤 후) |
| 버전 tree / branch 비교 | § 3.7 | ⭐ (회사·고객별 산출물 가지치기 필요 시) |
| 회사·고객별 template 파일 업로드 UX | § 3.3 | ⭐⭐ (운영 진입 시 사용자별 분리) |
| 승인 흐름 (반려·수정 요청·검수 의견 코멘트) | § 3.6 | ⭐ (운영 검증 후) |
| spec/dev SSE progress event 시각화 (현 D11 ask/agent 만) | § 3.1 | ⭐ (사용자 체감 UX) |
| 묶음 호출 SSE progressive — 1 endpoint 완료마다 알림 | § 3.5 | ⭐ (사용자 체감, 142s 직렬 → progressive) |
| 코드 리뷰 / JavaDoc / 자연어 검색 endpoint (가이드 § 1.1 개발 보조 분류 미커버) | 가이드 § 1.1 | ⭐ (Phase 6 W14 확장) |

---

## § 6 평가 metric

- **산출물 *생성* 평가** = W8~W15 누적 metric (이미 박힘). 본 매듭은 *재측정* 안 함.
- **platform 평가** = e2e 사용자 흐름.
  - p50/p95 묶음 호출 시간 (8 endpoint × Export 동시)
  - Export 변환 실패율 (포맷별)
  - Mermaid 이미지 변환 실패율
  - 검수 UX TTC (Time-To-Correction): 사용자가 잘못된 LLM 보강 찾기까지 걸린 시간 (수동 측정 sample)
  - 양식 template 적용 fidelity (양식 vs 실 출력 visual diff sample 측정)
- 결정 큐 D-?: 평가 데이터셋 (PetClinic 위에 양식 적용 sample 행안부 표준 1개 일단).

---

## § 7 외부 자산 / 참조

- 가이드: `SI_LLM_구축_가이드_1.md` § 1.1 / § 2.1 / § 3.4 / § 4 W16 / § 6 / § 마무리
- 회고: `phase4_retro.md` § 5 (50% 완료 인지) + § 6 (self-check rule)
- PoC 0차: `W16_ui_mvp_design.md` (UI 기술 스택 입증)
- 누적 정착 패턴: `phase4_retro.md` § 1 (정형 truth + LLM 보강 + 추적성)
- 누적 endpoint 산출물: W8 (API) / W9 (ERD) / W10 (테이블) / W11 (CRUD) / W12 (시퀀스) / W13 (컴포넌트) / W14 (테스트) / W15 (영향) — 8개. ask·agent 는 endpoint 산출물 아님 (대화형).
- 한국 SI 표준 (가이드 § 11 line 897~901): 행정안전부 정보화사업 표준 가이드 / NIA / TTA
- 외부 라이브러리 후보: python-docx / openpyxl / python-pptx / mermaid-cli / pandoc (망분리 컷 검토)

---

## 다음 매듭 (sub-feature 별 1차 design)

골격 박힘 (본 문서). 다음 매듭 = § 3 sub-section 중 *어디부터 1차 design* 박을지 결정.

권장 순서 (2026-05-18 사용자 컨펌 — § 3.4 메타를 Export 다음으로):
1. **§ 3.2 Export layer** ⭐⭐⭐ (다른 § 의 input — 변환 라이브러리 결정이 § 3.3/3.5 묶음 등 전제)
2. § 3.4 메타 (Export output 에 포함, 양식·묶음·검수·버전 모두의 input)
3. § 3.3 양식 template 주입 (Export + 메타 위에 — 양식이 메타를 *어디·어떻게* 표현할지 결정)
4. § 3.5 묶음 (Export + 양식 + 메타 위에)
5. § 3.6 검수 UX (UI 분리, 다른 § 와 독립)
6. § 3.7 D86 버전 관리 (Export + 메타 위에 — 메타가 버전 식별의 자연 키)
7. § 3.1 8 endpoint view 보강 (다른 § 위에 UI 통합)

근거: 메타가 양식·묶음·버전 모두의 *데이터 input*. 양식 design 전에 메타 항목·footer reservation 박혀야 양식 layout 결정 가능. 버전 키 (project + version + timestamp) 도 메타 항목과 일치 → 메타 먼저 박는 게 자연.
