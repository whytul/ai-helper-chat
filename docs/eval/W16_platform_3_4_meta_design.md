# W16 § 3.4 — 메타데이터 1차 design

작성: 2026-05-20
상태: D124~D127 박음. 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.4 reservation → 1차 design (본 문서), `W16_platform_3_2_export_design.md` 의 `ExportMetadata` 내부 필드 채움.

본 문서 = platform 골격 § 3.4 의 sub-feature 1차 design. § 3.2 Export design (D119~D123) 다음 매듭. 다른 sub-section (§ 3.3 양식 / § 3.5 묶음 / § 3.6 검수 / § 3.7 D86 / § 3.1 UI 통합) 은 별 매듭.

---

## § 0 Self-check (rule)

1. **본질 axis** — 메타데이터. 산출물 표지·footer 의 사용자 입력 메타 (프로젝트명·생성자·검수자) + 자동 메타 (버전·git sha·timestamp·confidence 요약·LLM fallback rate). 가이드 § 2.1 "**메타데이터 관리**" 직결.
2. **미커버 axis** — 양식 template (§ 3.3 다음), 묶음 (§ 3.5), 검수 UX (§ 3.6 — confidence chip 본격 시각화), 버전 관리 (§ 3.7 — artifacts 테이블 영속화), endpoint view (§ 3.1), Export 변환 자체 (§ 3.2 박힘).
3. **사용자 가치 단계** — *산출물 신뢰성 노출* — 산출물만 봐도 누가 언제 어떤 환경에서 만들었는지·LLM 보강 비율·검수 우선순위 노출. § 3.6 검수 UX 매듭의 input.
4. **기술 데모 매듭 아님** — 본질 매듭. 메타가 양식·묶음·검수·버전 모두의 데이터 input.

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.4 에 reservation 박혔던 4 axis 를 **D124~D127** 로 박음. § 3.2 Export design (`b437808`) 의 `ExportMetadata` schema 가 표지 3 필드 (project_name/author/reviewer) 만 박은 상태였음 — 본 매듭이 footer 자동 메타 항목·input 흐름·영속화·포맷별 표시 채움.

### 1.2 메타의 본질

산출물 *파일* 만 검수자에게 전달되는 상황 — 검수자가 산출물 보면서 다음을 알아야 함:

- **누가·언제·어떤 버전** 만들었나 (프로젝트명·생성자·검수자·timestamp·git sha)
- **얼마나 신뢰할 만한가** (confidence 요약·LLM fallback rate) — *검수 우선순위 신호*
- **재현 가능한가** (Phase 2 = 모델·corpus·input source)

가이드 § 2.1 line 91 *"메타데이터 관리"* 가 본 매듭. 본 매듭 결정 = *어떤 메타를·어디서·언제·어떻게* 박는지.

### 1.3 4 axis 컨펌 (2026-05-20)

mock html 3개 (`W16_platform_3_4_meta_axis2_mock.html` / `axis3_mock.html` / `axis4_mock.html`) 로 옵션 시각화 후 사용자 컨펌:

| axis | 결정 |
|---|---|
| 1 — footer 자동 메타 항목 | Minimal 3 (버전·git sha·timestamp) + confidence 요약 (HIGH/MED/LOW count) + LLM fallback rate |
| 2 — 표지 메타 input 흐름 | (b) localStorage prefill — form prefill, 검수자만 매번 바꾸는 흐름 자연 |
| 3 — 메타 영속화 위치 | (a) Export request body 일회성 — DB 미박음, § 3.7 D86 매듭과 책임 분리 |
| 4 — 포맷별 표시 위치 | mock spec 그대로 — .md frontmatter+footer / .docx 표지+section footer / .xlsx metadata sheet / .ppt Title+Closing slide |

---

## § 2 D124 — footer 자동 메타 항목

### 결정

**Minimal 3 + confidence 요약 + LLM fallback rate** = 총 5 항목.

| # | 항목 | 출처 | 형식 예 |
|---|---|---|---|
| 1 | 버전 | request body `version` (없으면 자동 v1.0.0) | `v1.0.0` |
| 2 | git sha | ai-service 시작 시 `git rev-parse --short HEAD` 캐시 (없으면 빈 값) | `b437808` |
| 3 | 생성 timestamp | `datetime.now(KST)` | `2026-05-20 14:30 KST` |
| 4 | confidence 요약 | 산출물 응답의 정형 데이터 traverse (W5 confidence 필드 count) | `HIGH 12 / MED 3 / LOW 1` |
| 5 | LLM fallback rate | 산출물 응답의 `generation_metadata.llm_fallback_used` 비율 | `6%` (3/50 endpoint sub-call) |

### 근거

- **검수 신호 (4·5번) footer 박힘 = 산출물만 봐도 검수 우선순위 노출** — 사용자 자가 평가의 "검수 흐름 누락" 해소의 1차 단계 (사용자 발견 2026-05-17).
- **§ 3.6 검수 UX 매듭의 input** — 단순 표시 (footer) vs 정교한 UX (§ 3.6 markdown 안 chip) 분리. footer 가 1차 라이트 wiring.
- **분량 ↑ 작음** — footer 한 줄 + 표지 chip row 추가.

### Phase 2 부채

- corpus_name / model / num_ctx 등 *재현* 메타 (사용자 컨펌 시 Full 옵션 = 미선택)
- input source file/dir snapshot (D86 § 3.7 매듭과 묶임)
- llm_calls 횟수 (W8~W15 누적 metric, footer 노출 가치 < 분량)

### 자동 메타 계산 책임

- ai-service 측. `MetadataBuilder` 서비스 신규 — request body 의 사용자 메타 + 자동 메타 계산 (git sha 캐시·timestamp·confidence count·fallback rate) 한꺼번에 build.
- git sha 는 ai-service 시작 시 1회 계산 후 모듈 변수 캐시 (런타임 비용 0).

---

## § 3 D125 — 표지 메타 input 흐름

### 결정

**(b) localStorage prefill** — Export Modal 안에 form, localStorage 에 마지막 입력값 저장, 다음 Export 시 prefill.

### React hook spec

```typescript
// ai-helper-ui/src/lib/useExportMetadata.ts (신규)
const STORAGE_KEY = 'ai-helper.export.metadata';

interface ExportMetadataInput {
  project_name: string;
  author: string;
  reviewer: string;
}

export function useExportMetadata() {
  const [meta, setMeta] = useState<ExportMetadataInput>(() => {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored) {
      try {
        return JSON.parse(stored);
      } catch {
        // schema 변경 시 빈 값 fallback
      }
    }
    return { project_name: '', author: '', reviewer: '' };
  });

  const save = (next: ExportMetadataInput) => {
    setMeta(next);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  };

  return { meta, save };
}
```

### Export Modal 흐름

1. Modal 열림 → `useExportMetadata()` 가 localStorage 에서 prefill
2. 사용자가 검수자 (또는 다른 필드) 수정
3. Export 클릭 → `save(meta)` (localStorage 갱신) + POST `/api/spec/{endpoint}?format=...` body 의 `metadata` 필드에 박힘

### 근거

- 브라우저 단일 사용자 자연. 사용자 짜증 0.
- 검수자만 매번 바꾸는 실제 흐름 자연.
- 분량 ~20 줄 (React hook + JSON serialize).
- (c) ProjectSettings 페이지 (전역 상태 lib Zustand 도입) 는 운영 진입 가까울 때 자연 마이그레이션 path.

### Phase 2 부채

- 회사·고객별 분리 (Phase 2) → localStorage key 분리 (`ai-helper.export.metadata.{project_id}`) 또는 (c) ProjectSettings 페이지 도입
- backend `user_settings` 테이블 (운영 진입 시, D1 user scope 와 묶임)
- schema 변경 시 migration (1차 = 빈 값 fallback, Phase 2 = version field + migration)

---

## § 4 D126 — 메타 영속화 위치

### 결정

**(a) Export request body 일회성** — UI form (axis 2 의 localStorage) → POST body 의 `metadata` 필드 → ai-service 가 변환에 사용 후 버림. DB 미박음.

### 데이터 흐름

```
UI Export Modal (axis 2: localStorage prefill)
  ↓
POST /api/spec/erd?format=docx
  body: { java_sources: [...], format: "docx", metadata: {...}, mermaid_svgs: [...] }
  ↓
ai-service: MetadataBuilder.build(request.metadata) + 변환 + 표지/footer 박음
  ↓
binary 응답 → 사용자 다운로드 (메타 휘발)
```

### 근거

- **§ 3.4 매듭 ↔ § 3.7 매듭 책임 분리 명확** — Export layer = 변환만, archive 책임 = § 3.7 D86 매듭에서 본격.
- 분량 0 (Export 변환 layer 의 자연 흐름).
- backend 변경 0, Flyway 마이그레이션 0.
- axis 2 localStorage 와 깨끗 분리 (양쪽 저장·동기화 axis 없음).

### § 3.7 D86 매듭과의 관계

운영 진입 시 § 3.7 매듭에서 `artifacts` 테이블 추가 + 메타·binary·confidence 통합 영속화. 본 매듭의 `ExportMetadata` schema 가 그대로 `artifacts` row 의 컬럼으로 마이그레이션 — 자연 path.

### Phase 2 부채

- `artifacts` 테이블 (§ 3.7 D86 매듭) — 메타 + binary + confidence 통합 archive
- MinIO/S3 abstraction (가이드 § 2.1 line 108)
- 산출물 히스토리 UI (이전 Export 메타 조회·재다운로드)

---

## § 5 D127 — 포맷별 메타 표시 위치

### 결정

**4 포맷 × spec** (mock html 의 1차 안 그대로).

### .md

```markdown
---
project_name: ai-helper
author: 강호석
reviewer: 김검수
artifact_type: erd
version: v1.0.0
git_sha: b437808
generated_at: 2026-05-20T14:30:00+09:00
model: gemma4:e4b
---

# ERD 산출물

... (본문) ...

## 산출물 메타

| 항목 | 값 |
|---|---|
| 버전 | v1.0.0 |
| git sha | b437808 |
| 생성 시각 | 2026-05-20 14:30 KST |
| 모델 | gemma4:e4b |

`HIGH 12` `MED 3` `LOW 1` `fallback 6%`
```

- 표지 = YAML frontmatter (도구 친화·git diff 가독)
- footer = `## 산출물 메타` h2 + 표 + confidence chip row (markdown link 패턴)
- § 3.7 D86 markdown text-diff 자연 (frontmatter 만 비교하면 메타 변경 추적 OK)

### .docx

**표지 page (page 1)** — 분리:
- 제목 (h1, violet 톤)
- 표지 메타 표 5 row (프로젝트명·생성자·검수자·생성·버전)
- 하단 confidence chip 박스 (green border, "검수 신호" label + 4 chip)

**본문 page (page 2~)** — python-docx section footer:
- 왼쪽: `{git_sha} · {version}`
- 가운데: 페이지 번호
- 오른쪽: timestamp (YYYY-MM-DD)
- footer 색: amber tone (서식 강조)

**core_properties** 박음:
- `doc.core_properties.author = author`
- `doc.core_properties.title = "{artifact_type} 산출물"`
- `doc.core_properties.created = generated_at`
- MS Word 속성 패널 노출 + 운영체제 검색 친화

### .xlsx

**"metadata" sheet (첫 탭)** — openpyxl Worksheet:
- A1 section header "표지 메타" (violet 배경, bold)
- A2~B4: 프로젝트명·생성자·검수자 key/value (violet 배경)
- A5 section header "자동 메타" (amber 배경)
- A6~B11: 버전·git sha·생성 시각·모델·confidence·fallback rate (amber 배경)
- column A 색: zinc-500 / column B 색: zinc-900 + bold

**본문 sheet (2번째~)** — 정형 데이터 (W11 CRUD matrix·W10 column 등). § 3.2 D123 spec 일관.

### .ppt

**Title slide (slide 1)** — python-pptx Title Layout:
- 제목 + subtitle (artifact_type)
- 표지 메타 3 line (프로젝트명·생성자·검수자)
- 배경 violet gradient

**Content slides (slide 2~N-1)** — python-pptx Content Layout:
- h1/h2 + Mermaid picture
- footer: 왼쪽 프로젝트명 / 가운데 git sha+timestamp / 오른쪽 페이지 번호
- amber tone footer

**Closing slide (slide N)** — python-pptx Title Layout:
- "산출물 메타" 제목
- 전체 메타 (버전·git sha·생성·모델·confidence·fallback rate) 표
- 배경 amber gradient

**footer 범위**: title/closing slide 제외, content slide 만 (python-pptx slide layout 분기).

### 쟁점 5개 (1차 안 박힘)

| # | 쟁점 | 1차 안 |
|---|---|---|
| 1 | .docx 표지 분리 | 항상 page 분리 (정식 SI 표준). Phase 2 = 본문 줄 수 기준 분기 옵션. |
| 2 | .xlsx 시트 순서 | "metadata" 첫 sheet (정식). Phase 2 = workbook 활성 sheet 옵션. |
| 3 | .ppt footer 범위 | content slide 만 (title/closing 제외). slide layout 분기. |
| 4 | .docx confidence chip 위치 | 표지 page 하단 chip 박스 (시각 강조). footer 는 git sha+버전만. |
| 5 | .docx core_properties | 박음 (사용자 친화 + OS 검색 친화). |

---

## § 6 `ExportMetadata` schema 1차 완성형

§ 3.2 Export design 의 schema 가 표지 3 필드만 박은 상태였음. 본 매듭이 footer 자동 메타·계산 책임 채움.

```python
# ai-service/src/ai_helper_ai/schemas/export.py (신규 또는 export 관련 schema 모듈)

from datetime import datetime
from pydantic import BaseModel, Field


class ExportMetadataInput(BaseModel):
    """사용자 입력 메타 (표지). UI form 또는 request body 의 metadata 필드."""
    project_name: str | None = None
    author: str | None = None
    reviewer: str | None = None
    version: str = "v1.0.0"  # 사용자 미지정 시 default


class AutoMetadata(BaseModel):
    """자동 계산 메타 (footer). ai-service MetadataBuilder 가 계산."""
    git_sha: str  # ai-service 시작 시 캐시
    generated_at: datetime
    model: str  # env LLM_MODEL
    confidence_summary: dict[str, int]  # {"HIGH": 12, "MED": 3, "LOW": 1}
    llm_fallback_rate: float  # 0.06 (6%)
    llm_calls: int = 0  # Phase 2 — 1차 미사용


class ExportMetadata(BaseModel):
    """최종 메타. 표지 + footer 통합."""
    input: ExportMetadataInput
    auto: AutoMetadata
```

### MetadataBuilder 책임

```python
# ai-service/src/ai_helper_ai/services/metadata_service.py (신규)

class MetadataBuilder:
    _git_sha_cache: str | None = None

    @classmethod
    def get_git_sha(cls) -> str:
        if cls._git_sha_cache is None:
            try:
                cls._git_sha_cache = subprocess.check_output(
                    ["git", "rev-parse", "--short", "HEAD"],
                    text=True,
                ).strip()
            except Exception:
                cls._git_sha_cache = ""  # 빈 값 fallback (망분리 친화)
        return cls._git_sha_cache

    @staticmethod
    def build(
        user_input: ExportMetadataInput,
        artifact_response: BaseSpecResponse,  # W8~W15 응답
        model: str,
    ) -> ExportMetadata:
        # confidence count traverse (정형 데이터 W5 confidence 필드)
        confidence_summary = _count_confidence(artifact_response)
        # fallback rate (generation_metadata.llm_fallback_used 비율)
        fallback_rate = _compute_fallback_rate(artifact_response)

        auto = AutoMetadata(
            git_sha=MetadataBuilder.get_git_sha(),
            generated_at=datetime.now(KST),
            model=model,
            confidence_summary=confidence_summary,
            llm_fallback_rate=fallback_rate,
        )
        return ExportMetadata(input=user_input, auto=auto)
```

### Export request body 통합

```python
# 8 endpoint 별 *Request 스키마에 통일 박음
class SpecApiRequest(...):
    java_sources: list[str]
    format: Literal["md", "docx", "xlsx", "ppt"] = "md"
    mermaid_svgs: list[MermaidSvgRef] | None = None
    metadata: ExportMetadataInput | None = None  # § 3.4 매듭 추가
```

`metadata` 미지정 시 = 모든 표지 필드 빈 값 (`.docx` 표지 page 의 빈 row 처리 = "(미입력)" 표시).

---

## § 7 포맷별 매핑 path

§ 3.2 D123 변환 path 에 메타 layer 추가.

### .md path

```
markdown (str) + ExportMetadata
  └─ YAML frontmatter 박음 (표지)
      └─ 본문 그대로
          └─ "## 산출물 메타" h2 + 표 + chip row 박음 (footer)
              └─ 최종 .md (str)
```

### .docx path

```
markdown + ExportMetadata + mermaid_svgs
  └─ Document() 신규
      └─ 표지 page: add_heading + add_table (메타 표) + 하단 chip 박스
          └─ Document.add_page_break()
              └─ 본문 page: markdown → AST traversal → python-docx 호출 (§ 3.2 D123)
                  └─ Section.footer 박음 (왼쪽 git_sha+version / 가운데 페이지번호 / 오른쪽 date)
                      └─ core_properties 박음
                          └─ 최종 .docx (bytes)
```

### .xlsx path

```
정형 데이터 (artifact_response) + ExportMetadata
  └─ Workbook() 신규
      └─ Sheet "metadata" (첫 탭, axis 4 결정): 표지 section + 자동 section
          └─ Sheet "summary" (markdown plain text)
              └─ Sheet "{정형 객체}" (W11 CRUD matrix · W10 column 등)
                  └─ 최종 .xlsx (bytes)
```

### .ppt path

```
markdown + ExportMetadata + mermaid_svgs
  └─ Presentation() 신규
      └─ Title slide: 메타 3 line + 제목
          └─ Content slides: h1/h2 + Mermaid picture + footer (slide layout 분기, title/closing 제외)
              └─ Closing slide: 전체 메타 표
                  └─ 최종 .ppt (bytes)
```

분량 예상 (§ 3.2 D123 의 ~750~900줄 위에 추가):
- MetadataBuilder + ExportMetadata schema: ~80~100 줄
- .md frontmatter + footer 박음: ~30 줄
- .docx 표지 page + section footer + core_properties: ~120 줄
- .xlsx metadata sheet: ~50 줄
- .ppt Title + Closing slide: ~80 줄
- React useExportMetadata hook + Export Modal form: ~40 줄
- **합계 ~400 줄** + 단위 테스트

---

## § 8 1차 구현 scope vs Phase 2

### 1차 구현 scope

| 항목 | 1차 |
|---|---|
| `ExportMetadataInput` schema (project/author/reviewer/version) | ✅ |
| `AutoMetadata` schema (git_sha/generated_at/model/confidence_summary/llm_fallback_rate) | ✅ |
| `MetadataBuilder.build()` + git sha 캐시 | ✅ |
| `.md` YAML frontmatter + footer 표 + chip row | ✅ |
| `.docx` 표지 page + section footer + core_properties | ✅ |
| `.xlsx` "metadata" 첫 sheet | ✅ |
| `.ppt` Title slide + content slide footer + Closing slide | ✅ |
| React `useExportMetadata()` hook + localStorage prefill | ✅ |
| Export Modal form 3 필드 | ✅ |
| 8 endpoint request schema 에 `metadata` 필드 추가 | ✅ |
| corpus_name / num_ctx / llm_calls / input source meta | ❌ Phase 2 |
| `artifacts` 테이블 영속화 | ❌ § 3.7 D86 매듭 |
| 회사·고객별 분리 (localStorage key 분리) | ❌ Phase 2 |
| (c) ProjectSettings 페이지 + 전역 상태 lib | ❌ Phase 2 |
| .docx 표지 분리 분기 (짧은 산출물 통합) | ❌ Phase 2 |
| .xlsx 활성 sheet 옵션 (workbook 첫 탭 vs 본문 sheet) | ❌ Phase 2 |
| .ppt title/closing slide 도 footer 박음 | ❌ Phase 2 |
| metadata schema migration (version field) | ❌ Phase 2 |

### Phase 2 부채 우선순위

| 부채 | 출처 | 우선순위 |
|---|---|---|
| `artifacts` 테이블 영속화 | § 3.7 D86 | ⭐⭐⭐ (운영 진입 시) |
| corpus/model/num_ctx footer 메타 | § 2 D124 Phase 2 | ⭐⭐ (재현 가치) |
| ProjectSettings 페이지 (axis 2 (c)) | § 3 D125 Phase 2 | ⭐⭐ (회사·고객별 운영) |
| 회사·고객별 localStorage 분리 | § 3 D125 Phase 2 | ⭐ (단일 사용자 운영 시 OK) |
| .docx 표지 분기 옵션 | § 5 쟁점 1 | ⭐ (산출물 짧은 경우 UX) |
| .xlsx 활성 sheet 옵션 | § 5 쟁점 2 | ⭐ (UX 미세 조정) |
| metadata schema migration | § 3 D125 Phase 2 | ⭐ (운영 진입 후) |
| input source file/dir snapshot | § 2 D124 Phase 2 | ⭐ (D86 재현 후속) |

---

## § 9 평가

### Metric 1차

| Metric | 측정 방법 | 임계값 |
|---|---|---|
| 표지 메타 박힘 정확성 | 4 포맷 × 표지 메타 빈 값 없음 (사용자 입력 시) | 100% |
| footer 자동 메타 박힘 정확성 | 4 포맷 × 5 항목 (버전·git sha·timestamp·confidence·fallback) 박힘 | 100% |
| git sha 캐시 정확성 | ai-service 시작 시 1회만 git 호출 (모듈 변수 캐시) | 호출 1회 (런타임 비용 0) |
| confidence count 정확성 | 정형 데이터 traverse 결과 ↔ 응답의 confidence 필드 수 일치 | 100% |
| fallback rate 계산 정확성 | `llm_fallback_used=True` count / 전체 sub-call count | float 정확성 |
| `.docx` core_properties 박힘 | MS Word 속성 패널에 author/title/created 노출 | 자동 visual check (sample 5건) |
| `.md` YAML frontmatter 형식 | YAML parser (PyYAML) 로 parse 가능 | parse 성공률 100% |
| localStorage prefill 동작 | 첫 Export 입력 후 두 번째 Modal 열림 시 prefill | manual check |

### 평가 corpus

- PetClinic corpus (W16 UI MVP·§ 3.2 일관)
- 8 endpoint × 4 format 중 § 3.2 적합 조합 (~24) 각 1회 + 메타 박힘 자동 visual check

### Phase 2 평가

- 사용자 검수 TTC (jq grep confidence_summary 로 footer 메타 빠른 추출 가능 여부)
- 산출물 archive 시 메타 일관성 (D86 매듭)

---

## § 10 결정 큐 박힘 — D124~D127

| # | 사항 | 결정 | axis |
|---|---|---|---|
| D124 | footer 자동 메타 항목 | **Minimal 3 (버전·git sha·timestamp) + confidence 요약 (HIGH/MED/LOW count) + LLM fallback rate** = 5 항목. corpus·model·num_ctx 는 Phase 2. | axis 1 |
| D125 | 표지 메타 input 흐름 | **(b) localStorage prefill** — React `useExportMetadata()` hook, key `ai-helper.export.metadata`, schema 변경 시 빈 값 fallback. (c) ProjectSettings 페이지 = 운영 진입 가까울 때 Phase 2. | axis 2 |
| D126 | 메타 영속화 위치 (1차 MVP) | **(a) Export request body 일회성** — DB 미박음. § 3.7 D86 매듭에서 `artifacts` 테이블 영속화 — 책임 분리. | axis 3 |
| D127 | 포맷별 메타 표시 위치 | **mock spec 그대로** — .md YAML frontmatter + footer 표 / .docx 표지 page (chip 박스 포함) + section footer + core_properties / .xlsx "metadata" 첫 sheet / .ppt Title+Closing slide + content footer. 쟁점 5개 1차 안 모두 박힘 (표지 항상 분리·첫 sheet·title/closing footer 제외·chip 표지 박스·core_properties 박음). | axis 4 |

`project_outstanding_work.md` § 2 결정 큐에 D124~D127 추가 박을 것 (본 매듭 마무리 시점). § 3.2 의 D119~D123 도 같이 박혀야 함 (이전 매듭 정리 시 누락 가능성 확인).

---

## § 11 다음 매듭

본 매듭 마무리 후:
- **§ 3.3 양식 template** 1차 design — 행안부 sample template 분석 + python-docx `Document("template.docx")` load 패턴 + template ↔ endpoint 매핑 + 본 매듭의 `ExportMetadata` 가 양식의 어디에 박히는지 매핑.

본 매듭 산출물:
- 본 design 문서 (`W16_platform_3_4_meta_design.md`)
- 시각 자료 3개 (`axis2_mock.html` / `axis3_mock.html` / `axis4_mock.html`) — 의사 결정 추적용
- `project_outstanding_work.md` D124~D127 (+ 누락 시 D119~D123) 박음 + 1차 design 진입 trigger 갱신

본 매듭 구현 산출물 (다음 코드 매듭, § 3.2 구현과 묶임):
- `ai-service/src/ai_helper_ai/schemas/export.py` (ExportMetadataInput / AutoMetadata / ExportMetadata)
- `ai-service/src/ai_helper_ai/services/metadata_service.py` (MetadataBuilder)
- 8 endpoint *Request 스키마에 `metadata` 필드 추가
- `ai_helper_ai/export/` 내 4 포맷 변환기에 메타 박음 layer 추가
- `ai-helper-ui/src/lib/useExportMetadata.ts` (React hook)
- Export Modal form 3 필드 (project_name / author / reviewer)
- 단위 테스트 (MetadataBuilder · 4 포맷 메타 박힘 매핑 unit + e2e)

---

## § 12 외부 자산 / 참조

- 골격: `W16_ui_platform_design.md` § 3.4 reservation
- 직전 매듭: `W16_platform_3_2_export_design.md` (D119~D123, ExportMetadata schema 표지 3 필드 박음)
- 시각 자료: `W16_platform_3_4_meta_axis2_mock.html` / `axis3_mock.html` / `axis4_mock.html`
- 가이드: `SI_LLM_구축_가이드_1.md` § 2.1 line 91 "메타데이터 관리"
- 회고: `phase4_retro.md` § 5 (50% 완료 인지) + § 6 (self-check rule)
- 후속 매듭: § 3.3 양식 (다음) → § 3.5 묶음 → § 3.6 검수 → § 3.7 D86 버전 → § 3.1 UI 통합. design 7 sub-section 중 2 완료 (§ 3.2 + § 3.4), 5 남음.
