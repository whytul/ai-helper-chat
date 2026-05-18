# W16 § 3.2 — Export layer 1차 design

작성: 2026-05-18
상태: D119~D123 박음. 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.2 reservation → 1차 design (본 문서)

본 문서 = platform 골격 § 3.2 의 sub-feature 1차 design. 다른 sub-section (§ 3.3/3.4/3.5 등) 은 별 매듭.

---

## § 0 Self-check (rule)

1. **본질 axis** — Export. 산출물 markdown → 사용자 친화 포맷 변환. 가이드 § 2.1 "산출물 생성·**출력**" 직결.
2. **미커버 axis** — 양식 template (§ 3.3 다음), 메타 (§ 3.4 다음), 묶음 (§ 3.5), 검수 UX (§ 3.6), 버전 관리 (§ 3.7), endpoint view (§ 3.1).
3. **사용자 가치 단계** — *Export 파일* — 산출물 *파일* 생성 본질.
4. **기술 데모 매듭 아님** — 본질 매듭. 산출물 파일이 본 프로젝트 본질.

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.2 에 reservation 박혔던 5개 결정 (D-?) 을 D119~D123 으로 박음. 다른 § 의 input — Export 라이브러리 결정이 § 3.3 양식·§ 3.5 묶음 전제.

### 1.2 Export 의 본질

8 endpoint (W8~W15) 가 이미 markdown 출력 — UI 에서 렌더 OK. 단 산출물 *파일* (`.docx` / `.xlsx` / `.ppt`) 는 미커버. 이것이 가이드 § 1.1 의 *분석 산출물* 본질 — 고객·검수자에게 *파일* 로 제출.

사용자 컨펌 (2026-05-17): 1차 MVP scope = `.md` + `.docx` + `.xlsx` + `.ppt`. `.hwp`·`.pdf` Phase 2.

---

## § 2 D119 — 변환 라이브러리: Option A (Pure Python vendor)

### 결정

**Pure-Python 라이브러리만 사용, 모두 PyPI 의존 (사내 mirror 또는 wheel commit).** pandoc·Node.js·Chrome 미사용.

| 포맷 | 라이브러리 | 라이선스 | 크기 |
|---|---|---|---|
| `.docx` | python-docx + markdown-it-py | MIT | ~700KB |
| `.xlsx` | openpyxl | MIT | ~250KB |
| `.ppt` | python-pptx | MIT | ~3MB |
| `.md` | pass-through (변환 0) | — | — |

총 의존 추가 ~4MB (PyPI). uv venv 표준 ↔ 자연.

### 분기 분석 (사용자 컨펌 2026-05-18)

| Option | 변환 도구 | repo 크기 | 라이선스 | 사내 정책 |
|---|---|---|---|---|
| A (Recommended ✅) | Pure Python (4개 MIT lib) | +4MB | MIT 깨끗 | PyPI mirror 만 OK |
| B | pandoc binary vendor | +35MB | **GPL2+** 외부 배포 리스크 | binary 박음 |
| C | + Node.js + mermaid-cli + Chrome | +245MB | MIT + BSD-3 | Git LFS 필수, Chrome 무거움 |

**선택 근거**:
- 라이선스 깨끗 (외부 SI 고객 배포 시 부담 0)
- 사내 정책 무관 (Python venv 가 우리 표준)
- repo 가벼움 (~4MB)
- Chrome 의존 회피 (D120 와 묶임)

### Trade-off

- 비용 = markdown → `.docx` 직접 매핑 코드 ~400~500 줄 (pandoc 의 자동 풀세트 손해). 일회성 비용, 8 endpoint 공유 layer.
- pandoc 의 `--reference-doc` 양식 풍부함 손해 → § 3.3 양식 매듭에서 python-docx `Document("template.docx")` load 패턴으로 보완.

---

## § 3 D120 — Mermaid 이미지 변환: UI 측 SVG 추출

### 결정

**UI (React) 의 mermaid.js 가 SVG 렌더링 → backend 로 SVG 전송 → ai-service 가 `.docx`·`.ppt` 에 embed.**

### 흐름

```
사용자 "Export .docx" 클릭
  └─ UI: endpoint markdown 로드 (이미 가지고 있음 — AskPanel/ErdPanel)
      └─ UI: markdown 의 mermaid block 추출 + mermaid.js render() → SVG list
          └─ UI: POST /api/export/{endpoint}?format=docx
              body: { markdown: str, mermaid_svgs: list[{block_id, svg}], metadata: {...} }
              └─ ai-service: markdown → python-docx 변환 + mermaid block 만나면 svg → add_picture
                  └─ .docx binary 반환
                      └─ UI: blob 다운로드
```

### 근거

- W16 UI MVP 의 `Mermaid.tsx` 가 이미 mermaid.js 사용 (브라우저 렌더링 자산 재활용)
- Chrome headless 완전 회피 (Option A 와 자연 묶임)
- 망분리 무관 (mermaid.js 는 npm bundle 안에 포함, 이미 박혀 있음)
- SVG → python-docx `add_picture` 는 SVG 직접 X (현재 python-docx 는 PNG/JPEG 만) → **SVG → PNG 변환 필요**

### SVG → PNG 변환 (브라우저 vs 서버)

- 옵션 A1: UI 가 SVG → Canvas → PNG 추출 (`svg → <img> → canvas.toDataURL("image/png")`). 브라우저 자산 활용, 서버 부담 0.
- 옵션 A2: ai-service 에 `cairosvg` lib (Cairo binding, Python). 망분리 OK (PyPI), 단 Cairo C 라이브러리 시스템 의존 ⚠️.
- 옵션 A3: ai-service 에 `svglib` + `reportlab` (pure-Python, PyPI). MIT, 시스템 의존 0.

**1차 선택 = A1 (UI SVG → Canvas → PNG)** — 서버 부담 0, Pure-Python 의존 늘리지 않음, mermaid 렌더링 위치 일관 (브라우저).

### Phase 2 부채

- ai-service 단독 export (UI 우회 시) → A3 (svglib) 도입 검토
- 산출물 캐시 (한번 렌더링한 mermaid PNG 재사용)

---

## § 4 D121 — Export endpoint URL design: `?format=` 확장

### 결정

**기존 8 endpoint 에 `?format=md|docx|xlsx|ppt` query 확장.** 1 endpoint = 1 산출물 책임 일관.

### 영향 endpoint

| endpoint | 기존 응답 | 1차 추가 format |
|---|---|---|
| `/api/spec/api` | markdown | docx, xlsx, ppt |
| `/api/spec/erd` | markdown + mermaid | docx, ppt (xlsx 부적합 — 표 형식 아님) |
| `/api/spec/table` | markdown | docx, xlsx |
| `/api/spec/crud-matrix` | markdown | docx, **xlsx** (1순위, 매트릭스 본질) |
| `/api/spec/sequence` | markdown + mermaid | docx, ppt |
| `/api/spec/component` | markdown + mermaid | docx, ppt |
| `/api/dev/test-gen` | markdown + Java code | docx (md 우선, Phase 2) |
| `/api/dev/impact` | markdown + mermaid | docx, ppt |

기본 (`?format` 미지정) = 기존 응답 형식 (markdown JSON) 유지 — backward compat.

### POST 본문 추가 필드 (format 지정 시)

```python
class SpecApiRequest(...):
    java_sources: list[str]
    # 추가
    format: Literal["md", "docx", "xlsx", "ppt"] = "md"
    mermaid_svgs: list[MermaidSvgRef] | None = None  # UI 가 사전 추출
    metadata: ExportMetadata | None = None  # 표지 메타 — § 3.4 매듭

class MermaidSvgRef(BaseModel):
    block_id: str  # markdown 의 mermaid block 순서 또는 hash
    png_base64: str  # UI 가 SVG → Canvas → PNG 변환

class ExportMetadata(BaseModel):
    project_name: str | None = None
    author: str | None = None  # 생성자
    reviewer: str | None = None  # 검수자
    # version / git_sha / timestamp 등 footer 메타는 § 3.4 매듭 결정
```

### 묶음은 별 endpoint

8 endpoint 통합 묶음 (`개별 / .zip / 통합 .docx`) 은 **§ 3.5 매듭에 별 endpoint `/api/export/bundle`** 신규. 본 매듭은 *개별 1 endpoint × format 변환* 만.

### 응답

- `format=md` → 기존 JSON 응답 (호환)
- `format=docx|xlsx|ppt` → binary file (`Content-Type: application/vnd.openxmlformats-...`) + `Content-Disposition: attachment; filename=...`

### 대안 검토 (왜 query 확장)

| 대안 | 비교 |
|---|---|
| `/api/export/{endpoint}` 신규 group | 1 endpoint = 1 산출물 책임 깨짐 (생성 vs 변환 2곳에서) — *동일 산출물 다른 표현* 의 본질 깨짐. 묶음만 별 group 자연. |
| `?format=` query 확장 ✅ | 동일 산출물의 다른 표현 = query option 자연. backward compat 쉬움. |
| Accept header 분기 | RESTful 정확하지만 클라이언트 (UI/curl) 다루기 어려움. 묶음 endpoint 와 일관 안 됨. |

---

## § 5 D122 — 변환 책임 위치: ai-service

### 결정

**ai-service** (Python 측). backend 미관여.

### 근거

- markdown 이 이미 ai-service 에서 생성 (W8~W15 service layer) → 자연
- python-docx / openpyxl / python-pptx 모두 Python ecosystem
- backend (Java) 에 POI / Apache POI 등 가능하지만 분량 ↑ + 메타 / mermaid 변환은 Python ecosystem 강함
- UI 가 `/api/spec/*?format=docx` 호출 시 Vite proxy 가 그대로 ai-service 전달 — 신규 라우팅 필요 없음

### Phase 2 부채

- 산출물 영속화 (§ 3.7 매듭, D86) 시 backend 가 `artifacts` 테이블 관리, ai-service 는 변환만 — 책임 분리 명확화

---

## § 6 D123 — 변환 path 매핑

### `.md` — pass-through

변환 0. 기존 markdown JSON 응답 그대로 + `Content-Disposition` 만 추가. 사용자가 그대로 사내 wiki 붙여넣기 / 다른 도구로 후처리.

### `.docx` — markdown-it-py + python-docx

```
markdown (str)
  └─ markdown-it-py → AST (Token list)
      └─ AST traversal → python-docx Document 호출
          ├─ heading h1~h6 → Document.add_heading(level=N)
          ├─ paragraph → add_paragraph + Run (bold/italic/inline code 매핑)
          ├─ bullet list → add_paragraph(style="List Bullet") + 들여쓰기 level
          ├─ ordered list → add_paragraph(style="List Number")
          ├─ table → add_table + cell merge + header style
          ├─ code block → add_paragraph(style="No Spacing") + monospace Run
          ├─ inline link → hyperlink Run (외부 lib 보조 또는 직접 XML)
          ├─ image (![](path)) → add_picture
          └─ mermaid block (```mermaid) → mermaid_svgs[].png_base64 매칭 → add_picture
```

분량 예상: ~400~500 줄 (heading/paragraph/list/table/code/inline/image/mermaid 8 매핑).

### `.xlsx` — openpyxl

W10 (table) / W11 (CRUD) / W8 (API list) 같이 *표 형식 정형 데이터* 자연. markdown 변환 우회 — 정형 데이터 직접 매핑이 더 풍부.

```
endpoint 응답의 정형 필드 (controllers / entities / cells)
  └─ openpyxl Workbook
      ├─ Sheet "summary": markdown 본문 plain text
      ├─ Sheet "{정형 객체 이름}": 정형 표
      │   ├─ header row (style: bold + fill)
      │   ├─ data rows (정형 값 매핑)
      │   └─ 셀 width / border / merge
      └─ Sheet "metadata": 표지 메타 (project_name, author, reviewer, ...)
```

분량 예상: ~150~200 줄.

#### 1차 endpoint 매핑

- `/api/spec/crud-matrix` ⭐⭐⭐ — 매트릭스 본질, `.xlsx` 가 가장 자연
- `/api/spec/table` ⭐⭐ — 컬럼 표
- `/api/spec/api` ⭐ — controller endpoint 목록
- 나머지 (erd / sequence / component / test-gen / impact) — `.xlsx` 부적합 (시각 / 코드 / 추론 본질)

### `.ppt` — python-pptx

발표·고객 미팅 자료 자연 — heading slide 구조 + mermaid 1 slide picture.

```
endpoint 응답
  └─ python-pptx Presentation
      ├─ Title slide: 프로젝트명 / 생성자 / 검수자 / 산출물 제목
      ├─ Section slide (h1): h1 제목만 큰 글씨
      ├─ Content slide (h2 + 본문): h2 제목 + bullet list (h3~ 들여쓰기)
      ├─ Diagram slide (mermaid block): 1 slide picture full screen
      └─ Closing slide: 메타 + thanks
```

분량 예상: ~200 줄. slide layout 매핑이 핵심.

#### 1차 endpoint 매핑

- `/api/spec/erd` ⭐⭐ — Mermaid 다이어그램 1 slide 자연
- `/api/spec/sequence` ⭐⭐ — Mermaid sequenceDiagram 1 slide
- `/api/spec/component` ⭐⭐ — Mermaid graph 1 slide
- `/api/dev/impact` ⭐ — 영향 분석 발표
- 나머지 — 1차 미스코프 (Phase 2)

---

## § 7 의존성 / 사내 설치

### 추가 PyPI 패키지

```toml
# ai-service/pyproject.toml
dependencies = [
    # 기존 ...
    "markdown-it-py>=3.0",   # MIT, ~100KB
    "python-docx>=1.1",      # MIT, ~600KB
    "openpyxl>=3.1",         # MIT, ~250KB
    "python-pptx>=1.0",      # MIT, ~3MB
]
```

총 ~4MB. uv resolver 가 자동 해석.

### 사내 mirror 옵션

| 옵션 | 설명 |
|---|---|
| A. 사내 PyPI mirror (pip index) | uv 가 `--index-url` 설정 따름. 운영팀 의존. |
| B. wheel 파일 repo commit (`vendor/wheels/*.whl`) | `uv pip install` 시 local wheel 우선. repo 무거워짐 (+4MB). |
| C. uv lock file 통한 hash 고정 | offline reproducibility 보장. 별도 install path X. |

**1차 권장 = A (사내 PyPI mirror)** — uv 표준 + 가벼움. mirror 미준비 시 B fallback.

### Native 배포 (W17)

산출물 native 배포 (Phase 7) 시 PyInstaller / uv venv 통째 동봉. 시스템 의존 0 → native 배포 친화.

---

## § 8 1차 구현 scope vs Phase 2

### 1차 구현 scope

| 항목 | 1차 |
|---|---|
| `.md` pass-through | ✅ |
| `.docx` markdown → 변환 (heading/paragraph/list/table/code/inline/mermaid) | ✅ |
| `.docx` 표지 메타 (프로젝트명/생성자/검수자) | ✅ (§ 3.4 매듭과 동반) |
| `.xlsx` 정형 데이터 매핑 (CRUD/table/api 우선) | ✅ 3 endpoint |
| `.ppt` heading slide + mermaid picture (erd/sequence/component/impact 우선) | ✅ 4 endpoint |
| Mermaid UI 측 PNG 추출 | ✅ |
| `?format=` query 확장 (8 endpoint) | ✅ |
| 양식 template 주입 (행안부 sample) | ❌ § 3.3 매듭 |
| 묶음 출력 (.zip / 통합 .docx) | ❌ § 3.5 매듭 |
| footer 메타 (version/git sha/timestamp) | ❌ § 3.4 매듭 |
| 검수 chip (HIGH/MEDIUM/LOW) markdown 시각화 | ❌ § 3.6 매듭 |

### Phase 2 부채

- `.hwp` (공공·행안부 제출 표준) — pyhwpx / hwp5 lib 검토. 망분리 친화도 확인.
- `.pdf` (.docx → .pdf 또는 직접 reportlab/WeasyPrint)
- `.docx` 모든 endpoint 표 매핑 (현재 정형 데이터 풍부한 3 endpoint 만 `.xlsx`)
- `.ppt` 양식 풍부화 (slide layout 다양, 한국 SI 표준)
- 한국어 폰트 embed (Noto Sans CJK 등) — `.docx` 글꼴 명시
- mermaid 사전 PNG 캐시 (변환 중복 회피)
- ai-service 단독 export (UI 우회) — svglib path
- 변환 실패 graceful fallback (Mermaid render 실패 시 code block text 로 보존)

---

## § 9 평가

### Metric 1차

| Metric | 측정 방법 | 임계값 |
|---|---|---|
| 변환 실패율 (포맷 × endpoint) | 자동 — 각 (format, endpoint) 조합 1회 호출 후 binary response 200 + valid Office file (magic byte) | 0% (실패는 retry/fallback 필요 추적) |
| 변환 시간 p50 | endpoint 응답 받은 후 binary 도착까지 (UI 측정) | < 3s (markdown 본문 ~5KB 기준) |
| 변환 시간 p95 | 위 | < 10s |
| Mermaid embed 정확성 | 사용자 manual visual check (sample 5건) | 명백한 깨짐 없음 |
| `.xlsx` 정형 데이터 row count | endpoint 응답의 정형 객체 수 ↔ xlsx data row 수 일치 | 100% |
| 한국어 깨짐 | manual visual check | 없음 (Office default font 기준) |

### 평가 corpus

- 8 endpoint 각 × 4 format = 32 조합. 단 부적합 조합 (erd × xlsx 등) 제외 → 약 24 조합.
- 각 조합 1회 실측. PetClinic corpus 사용 (W16 UI MVP 측정과 일관).

### Phase 2 평가

- 양식 fidelity (양식 vs 실 출력 visual diff)
- 묶음 호출 시 누적 시간 (8 endpoint × format)
- 사용자 검수 TTC (잘못된 LLM 보강 찾기까지 걸린 시간)

---

## § 10 결정 큐 박힘 — D119~D123

| # | 사항 | 결정 | sub-feature |
|---|---|---|---|
| D119 | 변환 라이브러리 | **Option A — Pure Python vendor** (markdown-it-py + python-docx + openpyxl + python-pptx, 모두 MIT). pandoc·Node.js·Chrome 미사용. | § 2 |
| D120 | Mermaid 이미지 변환 | **UI 측 mermaid.js + Canvas → PNG**, ai-service 는 base64 receive + python-docx `add_picture`. Chrome headless 회피. | § 3 |
| D121 | Export endpoint URL | **`?format=md\|docx\|xlsx\|ppt` query 확장** (8 기존 endpoint). 묶음만 별 endpoint `/api/export/bundle` (§ 3.5 매듭). | § 4 |
| D122 | 변환 책임 위치 | **ai-service**. backend 미관여. | § 5 |
| D123 | 변환 path 매핑 | `.md` pass-through / `.docx` markdown-it-py + python-docx 매핑 / `.xlsx` openpyxl + 정형 데이터 직접 / `.ppt` python-pptx + slide layout | § 6 |

`project_outstanding_work.md` § 2 결정 큐에 D119~D123 추가 박을 것 (다음 매듭 또는 본 매듭 마무리 시점).

---

## § 11 다음 매듭

본 매듭 마무리 후:
- **§ 3.4 메타** 1차 design (사용자 컨펌 순서) — Export 의 표지 메타 + footer 자동 메타 결정. 본 design `ExportMetadata` schema 의 *내부* 필드 채움.
- 그 다음 **§ 3.3 양식 template** — 행안부 sample template 분석 + python-docx `Document("template.docx")` 패턴 1차.

본 매듭 산출물:
- 본 design 문서 (W16_platform_3_2_export_design.md)
- `project_outstanding_work.md` D119~D123 박음 + 1차 design 진입 trigger 박음

본 매듭 구현 산출물 (다음 코드 매듭):
- `ai-service/src/ai_helper_ai/export/` 신규 모듈 (md/docx/xlsx/ppt 변환기)
- 8 endpoint `?format=` query 확장
- 의존성 4개 추가 (uv add)
- 단위 테스트 (변환기 별 매핑 unit + format × endpoint matrix e2e)
- UI Export 버튼 + Mermaid SVG → PNG 추출 + POST 호출
