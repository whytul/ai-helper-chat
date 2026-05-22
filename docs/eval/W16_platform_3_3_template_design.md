# W16 § 3.3 — 양식 template 1차 design

작성: 2026-05-22
상태: D128~D135 박음. 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.3 reservation → 1차 design (본 문서), `W16_platform_3_2_export_design.md` (D119~D123, Export 변환 layer), `W16_platform_3_4_meta_design.md` (D124~D127, ExportMetadata schema).

본 문서 = platform 골격 § 3.3 의 sub-feature 1차 design. § 3.2 Export + § 3.4 메타 박힌 후 매듭. 다른 sub-section (§ 3.5 묶음 / § 3.6 검수 / § 3.7 D86 / § 3.1 UI 통합) 은 별 매듭.

---

## § 0 Self-check (rule)

1. **본질 axis** — 양식 template *주입*. NIA CBD SW개발 표준 산출물 가이드 (한국 SI 표준) 의 양식을 endpoint 출력에 적용. 가이드 § 마무리 line 963 "도메인 특화 — **한국 SI 산출물 양식에 집중**" 직결.
2. **미커버 axis** — Export 변환 layer (§ 3.2 박힘), 메타 schema (§ 3.4 박힘), 묶음 출력 (§ 3.5), 검수 UX (§ 3.6), 버전 관리 (§ 3.7), endpoint view (§ 3.1).
3. **사용자 가치 단계** — *한국 SI 산출물 형식 일치* — 검수자·발주자가 익숙한 표준 양식 받음. PoC 0차 (UI MVP) 의 markdown 노출에서 *실 검수자 제출 가능 산출물* 단계.
4. **기술 데모 매듭 아님** — 본질 매듭. *양식 추상화* 가 platform 본질의 핵심 (가이드 § 마무리 명시).

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.3 에 reservation 박혔던 2 axis (template 저장 위치 / 매핑) 를 **D128~D135** 8 axis 로 확장 박음. NIA CBD 가이드 sample 확인 후 자연 따라온 결정 + W14 abstraction mismatch 추가 axis 발견.

### 1.2 양식의 본질

PoC 0차 (UI MVP) = markdown 응답 노출 ↔ 검수자/발주자 제출 시 *표준 양식* 필수. 한국 SI 발주 환경 = 행안부/NIA/TTA 표준 양식 강제. 본 매듭 = ai-service 의 markdown + 정형 데이터 → **NIA 양식 layout 에 박혀 .docx 파일**.

§ 3.2 D119 (Pure Python vendor = python-docx) + D123 (.docx 변환 path) 위에 *layout 추상화 layer* 박는 매듭. § 3.4 D125 의 `ExportMetadata` 도 양식의 *어디* 박힐지 본 매듭에서 매핑.

### 1.3 NIA CBD 가이드 sample (2026-05-22 다운로드 + 분석)

| 항목 | 값 |
|---|---|
| 출처 | NIA 한국지능정보사회진흥원 |
| 파일 | `docs/eval/templates/CBD SW개발 표준 산출물 관리 가이드.pdf` (1.7MB, 79 page, 2011.12) |
| 사이드 자료 | `docs/eval/templates/NIA_CBDSW_표준산출물관리가이드.hwp` (2.3MB, 동일 자료 .hwp 형식) |
| 산출물 분류 | 25 필수 산출물 — 분석 R1~R3 / 설계 D1~D12 / 구현 I1~I3 / 시험 T1~T7 |
| 양식 구조 | 각 산출물 = 5 section (양식 → 작성 목적 → 작성 방법 → 항목 설명 → 작성 사례) |
| 공통 head | (1) 제·개정 이력 표 (날짜·버전·작성자·승인자·내용) + (2) 산출물 식별 표 (시스템명·서브시스템명·단계명·작성일자·버전) |
| layout 특성 | **표 형식 중심**, placeholder 박힘 X (Mail Merge 패턴 아님), layout 만 박힌 빈 cell |

### 1.4 본 프로젝트 endpoint × NIA 양식 매핑 강도

| endpoint | NIA 양식 | 매핑 강도 | 1차 적용 |
|---|---|---|---|
| W9 (ERD) | **D8** 엔티티 관계 모형 설계서 | ⭐⭐⭐ 완벽 | ✅ D8 양식 재현 |
| W10 (테이블) | **D9** 데이터베이스 설계서 | ⭐⭐⭐ 완벽 | ✅ D9 양식 재현 |
| W13 (컴포넌트) | **D3** 컴포넌트 설계서 | ⭐⭐ 부분 (D3 = internal class 명세까지) | ✅ D3 부분 채움 (매트릭스 + 컴포넌트 목록 표) |
| W14 (테스트) | **D11** 단위시험 케이스 | ⭐ 약함 (D11 = 자연어 케이스 표 / W14 = Java 코드) | ✅ (B) 코드만 + head 만 (D134 결정) |
| W8 (API 명세) | D4 인터페이스 설계서 (변형) | △ | default minimal layout |
| W11 (CRUD) | (가이드 외) | — | default minimal layout |
| W12 (시퀀스) | D1/D3 일부 | △ | default minimal layout |
| W15 (영향 분석) | (가이드 외) | — | default minimal layout |

→ 8 endpoint 중 **4 endpoint NIA 양식 직접 매핑**, 4 endpoint default minimal layout. SI 표준 본질 = D8/D9/D3/D11 (설계 단계 산출물) — 본 프로젝트의 *설계 보조 산출물* 본질과 자연 일치.

### 1.5 8 axis 컨펌 흐름 (2026-05-22)

NIA 가이드 PDF sample 직접 분석 후 4 산출물 (D3/D8/D9/D11) 양식 layout 확인. axis 1~7 자연 따라옴 + axis 8 (W14 mismatch) 추가 발견. 사용자 컨펌 D134 = (B) 코드만 + head 만.

---

## § 2 D128 — template 저장 위치

### 결정

**filesystem `docs/eval/templates/W{N}.docx`** — repo 안 commit, 망분리 친화.

### 디렉토리 구조

```
docs/eval/templates/
├── CBD SW개발 표준 산출물 관리 가이드.pdf  ← NIA 원본 sample (참조 자료)
├── NIA_CBDSW_표준산출물관리가이드.hwp      ← 동일 자료 .hwp 형식
├── base.docx                            ← 공통 head (이력 표 + 산출물 식별 표) base Mixin
├── W9_ERD.docx                          ← D8 엔티티 관계 모형 설계서 양식 재현
├── W10_TABLE.docx                       ← D9 데이터베이스 설계서 양식 재현
├── W13_COMPONENT.docx                   ← D3 컴포넌트 설계서 양식 재현 (부분)
├── W14_TEST.docx                        ← head 2 표 + 본문 = Java 코드 블록 (D134 (B))
└── default.docx                         ← W8/W11/W12/W15 fallback layout
```

### 근거

- 망분리 친화 (사내 mirror·DB·외부 storage 불필요)
- repo 영속화 — git history 로 양식 변경 추적
- 분량 작음 (각 .docx ~50~150KB, 7 files ≈ 1MB)
- python-docx `Document(path)` load 자연

### Phase 2 부채

- 사용자 업로드 (UI 도입 시점) — Export Modal 또는 ProjectSettings 페이지에 template 업로드
- 회사·고객별 분리 — `docs/eval/templates/{tenant}/W{N}.docx` 또는 DB BLOB
- template 버전 관리 (산출물 양식 자체의 변경 이력)

---

## § 3 D129 — template ↔ endpoint 매핑

### 결정

**(a) 1:1 매핑 + base template Mixin** — 각 endpoint 별 .docx + 공통 head 는 base template.

### 매핑 표

| endpoint | template | 매핑 강도 |
|---|---|---|
| W9 ERD | `W9_ERD.docx` | ⭐⭐⭐ |
| W10 테이블 | `W10_TABLE.docx` | ⭐⭐⭐ |
| W13 컴포넌트 | `W13_COMPONENT.docx` | ⭐⭐ |
| W14 테스트 | `W14_TEST.docx` | ⭐ (head 만) |
| W8 / W11 / W12 / W15 | `default.docx` | — |

### base Mixin 패턴

NIA 가이드의 모든 산출물 공통 head = 2 표:
1. **제·개정 이력 표** (날짜·버전·작성자·승인자·내용)
2. **산출물 식별 표** ({D코드 + 산출물명} | 시스템명·서브시스템명·단계명·작성일자·버전)

→ `base.docx` 가 위 2 표 layout 만 박음. 각 endpoint template (`W9_ERD.docx` 등) = `base.docx` import + 본문 layout 추가.

구현 패턴 (python-docx):
```python
def build_endpoint_docx(endpoint: str, template_dir: Path) -> Document:
    # 1. base template load (head 2 표)
    doc = Document(template_dir / "base.docx")
    # 2. endpoint template content append
    endpoint_template = template_dir / f"{endpoint}.docx"
    if endpoint_template.exists():
        _append_body(doc, Document(endpoint_template))
    else:
        _append_default_body(doc)
    return doc
```

### 근거

- 산출물별 본문 layout 다름 (D8 = ERD 명세 / D9 = DB 명세 / D3 = 컴포넌트 명세 — 각 다름) → 1:N 비현실
- head 통일 (이력 + 식별) = NIA 양식 공통 — base Mixin 자연
- Phase 2: (c) 사용자 선택 (Export Modal 에 template 드롭다운) 도입 가능

### Phase 2 부채

- (c) 사용자 선택 매핑 — 같은 endpoint 의 여러 양식 (회사·고객별)
- base Mixin 확장 — 표지 page 별도 분리, footer 통일 등

---

## § 4 D130 — template 적용 방식

### 결정

**(α) python-docx `Document("template.docx")` load + content append** — template 의 layout/style/표 상속, ai-service 가 표 cell 채움.

### 분기 (mock html 미박음, NIA 양식 분석으로 자연 결정)

| Option | 방식 | 분량 | NIA 양식 적합 |
|---|---|---|---|
| (α) Document load ✅ | template 로드 + 본문 표 cell 채움 | ⭐⭐ 중 | ⭐⭐⭐ NIA layout = 빈 표 cell 자연 |
| (β) docxtpl placeholder 치환 | `{{project_name}}` 같은 Jinja2 placeholder | ⭐⭐⭐ 큼 | ⭐ NIA 양식에 placeholder 없음 (재작성 비용) |
| (γ) style/layout 추출 + 새 Document | python-docx 한계 (style 추출 비현실) | ⭐⭐⭐⭐ 큼 | ⭐ 비현실 |

### 구현 패턴

```python
# ai-service/src/ai_helper_ai/export/template_loader.py (신규)
from pathlib import Path
from docx import Document
from docx.document import Document as DocxDocument

class TemplateLoader:
    def __init__(self, template_dir: Path):
        self.template_dir = template_dir
        self.base = self.template_dir / "base.docx"

    def load_for(self, endpoint: str) -> DocxDocument:
        """endpoint 별 template load. base + endpoint-specific 본문."""
        try:
            doc = Document(str(self.base))
        except Exception:
            doc = Document()  # graceful fallback (D135)
            self._inject_default_head(doc)

        endpoint_tpl = self.template_dir / f"{endpoint}.docx"
        if endpoint_tpl.exists():
            self._append_body_from(doc, Document(str(endpoint_tpl)))
        # else: default minimal layout = head 만 + 본문은 caller 가 markdown 변환 박음

        return doc
```

### 근거

- NIA 양식 = layout 중심 (placeholder 없음) → (α) 자연 매핑
- python-docx 표준 패턴, 추가 의존 0 (§ 3.2 D119 Option A 일관)
- docxtpl 도입 시 (β) 분량 ↑ + NIA 양식 재작성 비용

---

## § 5 D131 — NIA 메타 ↔ ExportMetadata 매핑

### 결정

NIA 양식의 head 2 표 필드 ↔ `ExportMetadata` 필드 매핑:

| NIA 양식 필드 | ExportMetadata 출처 | 1차 매핑 |
|---|---|---|
| (head 1) 날짜 | `auto.generated_at` (KST 날짜 부분) | `2026-05-22` |
| (head 1) 버전 | `input.version` | `v1.0.0` (default) |
| (head 1) 작성자 | `input.author` | `강호석` |
| (head 1) 승인자 | `input.reviewer` | `김검수` |
| (head 1) 내용 | (1차 = "최초 작성" 고정) | `최초 작성` |
| (head 2) 산출물명 | endpoint title 자동 | `ERD 산출물` 등 |
| (head 2) 시스템명 | `input.project_name` | `ai-helper` |
| (head 2) 서브시스템명 | (1차 = 빈 칸 또는 endpoint 이름) | `ERD` |
| (head 2) 단계명 | endpoint 별 고정 (W9/W10/W13 = "설계" / W14 = "시험") | `설계` |
| (head 2) 작성일자 | `auto.generated_at` (KST 날짜) | `2026-05-22` |
| (head 2) 버전 | `input.version` | `v1.0.0` |

### footer 자동 메타 (§ 3.4 D124) 와의 분리

§ 3.4 D124 footer 자동 메타 = 버전 / git sha / timestamp / confidence 요약 / LLM fallback rate. 위 head 2 표 매핑은 NIA 양식의 *표지 영역* 자연 일치 — git sha / confidence / fallback rate 은 NIA 양식에 없는 영역. § 3.4 footer 는 section footer 또는 본문 끝 별 영역 박음 (§ 3.4 D127 .docx spec 그대로).

### Phase 2 부채

- 단계명 자동 추론 (endpoint name → 단계 매핑 표 확장)
- 내용 (이력 표 내용 컬럼) = 다중 row (재작성 시 이전 row 보존) — D86 § 3.7 매듭과 묶임
- 산출물 식별 표의 시스템명/서브시스템명 분리 = 회사·고객별 운영 시 (Phase 2)

---

## § 6 D132 — 포맷별 template

### 결정

**1차 .docx only**. .xlsx/.ppt template = Phase 2.

### 근거

- NIA 가이드 = .docx/.hwp 중심 (표 형식 layout). .xlsx/.ppt 양식 가이드 자체 없음
- `.xlsx` = § 3.2 D123 의 *정형 데이터 직접 매핑* 패턴 (markdown 우회) — template 개념 부적합
- `.ppt` = § 3.2 D123 의 slide layout 패턴 — Phase 2 (template 도입 시 별 매듭)
- `.md` = template 개념 없음 (frontmatter + footer 표는 § 3.4 D127 박힘)

### Phase 2 부채

- `.xlsx` template — workbook style + cell color/border (회사·고객별 .xlsx 양식)
- `.ppt` template — slide master + theme (한컴 PT / Microsoft PPT 표준)
- `.hwp` template — 운영 진입 시 (§ 3.2 .hwp Phase 2 부채와 묶임)

---

## § 7 D133 — sample 확보 방식

### 결정

**NIA CBD 가이드 PDF 보고 본 매듭에서 직접 .docx 양식 재현 작성**.

### 진행 단계

1. **본 매듭 (design)**: NIA PDF 의 D3/D8/D9/D11 양식 layout 분석 + § 10 layout spec 박음 (본 문서 § 10)
2. **구현 매듭** (별 step): § 10 spec 따라 `W9_ERD.docx` / `W10_TABLE.docx` / `W13_COMPONENT.docx` / `W14_TEST.docx` / `base.docx` / `default.docx` = **6 .docx 파일 직접 작성**. 작성 도구 = MS Word / LibreOffice / 한컴오피스.
3. **검증**: 작성 후 python-docx 로 load + 표 cell 채움 e2e 테스트.

### 다른 옵션 검토 후 채택

| 옵션 | 비교 |
|---|---|
| **(a) NIA PDF 보고 직접 .docx 재현 ✅** | 본 매듭 자연 (PDF = sample), 분량 작음 (~6 .docx 손작업), python-docx 자연 load |
| (b) 사내 SI 산출물 template 받음 | 사용자 컨펌 = 행안부/NIA 외 사내 표준 미보유 (현재) |
| (c) 가상 PoC sample 작성 | NIA 양식이 *실 표준* 인데 무시할 이유 없음 |

### Phase 2 부채

- 사내·고객별 양식 받아 추가 (회사 SI 표준)
- HWPX (.hwpx OOXML 기반) template 분석 — `.hwp` 진입 시
- 자동 양식 다운로드 (행안부/NIA 사이트 watch) — 운영화 후

---

## § 8 D134 — W14 abstraction mismatch 해소

### 결정

**(B) 코드만 + head 만** — D11 양식의 head 2 표 (이력 + 식별) 만 따라감, 본문 = Java 코드 블록 (D11 의 케이스 표 미작성).

### 분기 (mock html 미박음, abstraction mismatch 명시 분석)

| Option | 방식 | 분량 | NIA 본질 충실 | 환각 위험 |
|---|---|---|---|---|
| (A) 코드 첨부 + D11 케이스 표 LLM 자동 생성 | LLM 호출 1회 추가 (코드 → 자연어 케이스 변환) | ⭐⭐⭐ 큼 | ⭐⭐⭐ 완벽 | ⭐⭐ 있음 |
| (B) 코드만 + head 만 ✅ | head 2 표 + 본문 = Java 코드 블록 | ⭐ 작음 (변경 0) | ⭐ 절반 (head 만 NIA) | 없음 |
| (C) D11 양식 무시, default layout | head 2 표 미작성 | 0 | 없음 | 없음 |

### 근거

- head 2 표 = 모든 산출물 공통 → W14 도 박는 게 일관성 (head 미박음 = (C) 비일관)
- 본문 = Java 코드 = W14 본질 직접 노출 (LLM 변환 layer 환각 회피)
- LLM 추가 호출 0 (W14 service 변경 0)
- 환각 위험 0

### W14 .docx 본문 구조

```
[head 2 표: 이력 + 식별 (D11 동일 양식)]

# 단위 테스트 코드

## 1. 대상 메서드
- 메서드: {target_method_fq_id}
- 클래스: {class_fqn}

## 2. 생성된 테스트 코드 ({test_count}개 테스트)

```java
@Test
void should_return_user_when_email_exists() { ... }
```
... (모든 테스트 메서드)

## 3. Mockito @Mock 설정
- {dependency_class}: @Mock injected ...

## 4. 산출물 메타 (§ 3.4 D124 footer)
```

### Phase 2 부채

- (A) D11 케이스 표 LLM 자동 생성 (운영 검증 후, 환각률 측정 가능 시점)
- 코드 syntax highlighting (.docx 내 monospace + 색) — python-docx 한계 (RGB Run 직접 박음)
- 테스트별 sub-section 분리 (현 = 통합 코드 블록)

---

## § 9 D135 — 유효성 검증 + fallback

### 결정

**graceful + default minimal layout fallback**.

### Fallback chain

```
1. endpoint template (W9_ERD.docx 등) load 시도
   └─ 실패 (파일 누락·구조 깨짐) → 2.
2. base.docx load 시도 (head 2 표만)
   └─ 실패 → 3.
3. python-docx Document() 신규 + 코드로 head 2 표 inject
   └─ 실패 → 4.
4. body 만 markdown 변환 (head 미박음, log warning)
```

### 구현 패턴

```python
class TemplateLoader:
    def load_for(self, endpoint: str) -> tuple[DocxDocument, TemplateFallbackMeta]:
        meta = TemplateFallbackMeta()
        try:
            doc = Document(str(self.template_dir / f"{endpoint}.docx"))
            meta.template_used = f"{endpoint}.docx"
            return doc, meta
        except Exception as e:
            meta.fallbacks.append(f"endpoint template load fail: {e}")

        try:
            doc = Document(str(self.base))
            meta.template_used = "base.docx"
            return doc, meta
        except Exception as e:
            meta.fallbacks.append(f"base.docx load fail: {e}")

        # last resort = code-built minimal head
        doc = Document()
        self._inject_default_head(doc)
        meta.template_used = "code-built"
        return doc, meta
```

### TemplateFallbackMeta → § 3.4 footer 자동 메타 noise 가능성

template fallback 발생 시 § 3.4 D124 footer 메타에 표시할지 결정 — 1차 = log warning 만, footer 노출 X (사용자 noise 회피). Phase 2 = 검수 UX (§ 3.6) 에 chip 표시.

---

## § 10 4 산출물 × NIA 양식 layout spec

본 매듭 구현 단계 (다음 매듭) 의 `W9_ERD.docx` / `W10_TABLE.docx` / `W13_COMPONENT.docx` / `W14_TEST.docx` 작성 spec.

### 10.1 base.docx (공통 head)

| 요소 | 내용 |
|---|---|
| **1. 제·개정 이력 표** | 5 컬럼 (날짜·버전·작성자·승인자·내용), 1 row (초기) |
| **2. 산출물 식별 표** | 2 row × 6 컬럼: row1 = {산출물명 (3 컬럼 merge) | 시스템명 | 서브시스템명 (2 컬럼 merge)} / row2 = {단계명 | 작성일자 | (빈) | 버전 (3 컬럼 merge)} |

스타일: NIA PDF page 73 (D8 양식) 의 layout 직접 재현. 한국어 폰트 (`맑은 고딕` 또는 `함초롬바탕`).

### 10.2 W9_ERD.docx (D8 엔티티 관계 모형 설계서 재현)

본문 구조:
```
[base head]
1. 엔티티 관계도 (ERD)
   - ERD ID: {auto}
   - ERD 명: {project_name + " ERD"}
   - [Mermaid erDiagram → PNG embed]  ← § 3.2 D120 mermaid_svgs PNG
2. 엔티티 명세서 (entity 별 반복)
   - 엔티티 ID: {entity_id}
   - 엔티티명: {entity_name}
   - 엔티티 설명: {description from LLM}
   - 속성 표: 속성명·동의어·타입·길이·NOT NULL·PK·FK·INX·기본값·제약조건
[footer 메타]
```

본 프로젝트 W9 service 가 응답하는 정형 데이터의 자연 매핑.

### 10.3 W10_TABLE.docx (D9 데이터베이스 설계서 재현)

본문 구조:
```
[base head]
1. 데이터베이스 목록 표
   - DB ID·명칭·주관부서·비고
2. 데이터베이스 정의 표
   - DB ID·DB명·Storage Group·Bufferpool·인덱스 BP·TS·테이블·인덱스·용량·비고
3. 테이블 명세 (테이블별 반복)
   - 테이블ID·테이블명·DB명·TS명·트리거 구성·테이블 설명
   - 초기건수·증가량·보관주기·최대건수·용량·비고
   - 컬럼 표: 컬럼명·컬럼ID·타입 및 길이·NOT NULL·PK·FK·IDX·기본값·제약조건
[footer 메타]
```

1·2 영역 (DB 목록·정의) = 본 프로젝트 1차 미커버 (단일 DB 가정, JPA `@Entity` only) → 빈 표 또는 default 1 row (`{project_name}-db`). 3 영역 (테이블 명세) = 본 프로젝트 W10 service 응답 직접 매핑.

### 10.4 W13_COMPONENT.docx (D3 컴포넌트 설계서 재현 — 부분)

본문 구조:
```
[base head]
1. 컴포넌트 구조도 (Mermaid graph LR → PNG embed)
2. 컴포넌트 목록 표
   - 컴포넌트ID·컴포넌트명·개요·관련 유스케이스ID
   - (1차 = domain × layer 매트릭스의 cell → 표 row 매핑)
3. 컴포넌트 명세 (컴포넌트별 반복)
   - 컴포넌트 ID·컴포넌트명·컴포넌트 개요
   - (1차 = LLM description 박음)
   - (1차 미커버: 내부 클래스·인터페이스 클래스 표)
4. 인터페이스 명세 — 1차 미커버 (Phase 2)
[footer 메타]
```

본 프로젝트 W13 = 컴포넌트 매트릭스 본질. D3 의 *internal class* / *interface 명세* 는 본 프로젝트 미커버 영역 (Phase 2 부채 확장).

### 10.5 W14_TEST.docx (D11 head 만 + Java 코드 본문)

본문 구조 (D134 (B) 결정):
```
[base head]  ← D11 head 2 표
# 단위 테스트 코드
## 1. 대상 메서드
- 메서드: {target_method_fq_id}
- 클래스: {class_fqn}
## 2. 생성된 테스트 코드 ({test_count}개 테스트)
   - Java code block (`@Test` 메서드 모두)
## 3. Mockito @Mock 설정
   - 의존성 list
[footer 메타]
```

D11 케이스 표 (시험데이터·시험항목·예상결과) 1차 미작성 (D134 (A) Phase 2).

### 10.6 default.docx (W8/W11/W12/W15 fallback)

```
[base head]
[본문 = markdown → python-docx AST 변환 (§ 3.2 D123 .docx path 일관)]
[footer 메타]
```

NIA 양식 직접 매핑 없는 4 endpoint 의 fallback. base head 만 적용 + 본문은 § 3.2 변환 패턴.

---

## § 11 TemplateContext + TemplateLoader schema

### TemplateContext schema

```python
# ai-service/src/ai_helper_ai/schemas/export.py (§ 3.4 ExportMetadata 와 같은 파일 또는 별 파일)

class TemplateContext(BaseModel):
    """endpoint 별 template 채움 데이터."""
    endpoint: str  # "W9", "W10", "W13", "W14", or default
    metadata: ExportMetadata  # § 3.4 D124~D127
    artifact_response: BaseSpecResponse  # W8~W15 응답 (정형 데이터)
    mermaid_pngs: list[MermaidPngRef] | None = None  # § 3.2 D120 UI 측 PNG
    template_fallback_meta: TemplateFallbackMeta | None = None  # § 9 D135


class TemplateFallbackMeta(BaseModel):
    template_used: str = "endpoint"  # "endpoint" | "base" | "code-built"
    fallbacks: list[str] = []  # 시도 → 실패 로그
```

### TemplateLoader / TemplateRenderer 책임 분리

```python
# ai-service/src/ai_helper_ai/export/template_loader.py (신규)
class TemplateLoader:
    """template .docx 파일 load + base Mixin + fallback chain."""
    def __init__(self, template_dir: Path): ...
    def load_for(self, endpoint: str) -> tuple[DocxDocument, TemplateFallbackMeta]: ...


# ai-service/src/ai_helper_ai/export/template_renderer.py (신규)
class TemplateRenderer:
    """TemplateLoader 가 준 Document + TemplateContext → 표 cell 채움 + 본문 박음."""
    def render(self, context: TemplateContext) -> bytes:
        doc, fb_meta = self.loader.load_for(context.endpoint)
        self._fill_head_tables(doc, context.metadata)  # NIA head 2 표 채움
        self._fill_body(doc, context)  # endpoint 별 본문 매핑 (§ 10)
        self._inject_footer_meta(doc, context.metadata)  # § 3.4 D127 .docx footer
        return self._save_bytes(doc)
```

§ 3.2 D123 의 `.docx` 변환 path 가 위 TemplateRenderer 호출하는 형태로 통합.

---

## § 12 1차 구현 scope vs Phase 2

### 1차 구현 scope

| 항목 | 1차 |
|---|---|
| `docs/eval/templates/` 디렉토리 + NIA PDF/.hwp 박힘 | ✅ |
| `base.docx` (head 2 표) 작성 | ✅ |
| `W9_ERD.docx` / `W10_TABLE.docx` / `W13_COMPONENT.docx` / `W14_TEST.docx` 작성 | ✅ |
| `default.docx` (4 endpoint fallback) | ✅ |
| `TemplateLoader` (fallback chain) | ✅ |
| `TemplateRenderer.render()` (head 표 채움 + body + footer) | ✅ |
| `TemplateContext` schema (`TemplateFallbackMeta` 포함) | ✅ |
| § 3.2 D123 .docx path 와 통합 (`TemplateRenderer` 호출) | ✅ |
| NIA 메타 ↔ ExportMetadata 매핑 (D131) | ✅ |
| W14 코드 첨부 (D134 (B)) | ✅ |
| 단위 테스트 (TemplateLoader fallback · TemplateRenderer head/body matrix) | ✅ |
| docxtpl placeholder 치환 (β) | ❌ Phase 2 |
| 사용자 업로드 template | ❌ Phase 2 |
| 회사·고객별 분리 | ❌ Phase 2 |
| .xlsx/.ppt template | ❌ Phase 2 |
| W14 D11 케이스 표 LLM 자동 생성 (D134 (A)) | ❌ Phase 2 |
| W13 internal class·interface 명세 (D3 풀세트) | ❌ Phase 2 |
| W10 DB 목록·정의 (다중 DB 운영) | ❌ Phase 2 |
| 코드 syntax highlighting (.docx) | ❌ Phase 2 |
| 한국어 폰트 embed (Noto Sans CJK) | ❌ Phase 2 |

### Phase 2 부채 우선순위

| 부채 | 출처 | 우선순위 |
|---|---|---|
| 사용자 업로드 template (UI) | § 2 D128 Phase 2 | ⭐⭐⭐ (운영 진입) |
| 회사·고객별 분리 | § 2 D128 Phase 2 | ⭐⭐ (운영) |
| W14 D11 케이스 표 LLM 자동 생성 | § 8 D134 Phase 2 | ⭐⭐ (환각 측정 후) |
| W13 internal class 명세 | § 4 § 10.4 Phase 2 | ⭐ (D3 풀세트) |
| .xlsx/.ppt template | § 6 D132 Phase 2 | ⭐ (포맷 다양화) |
| 한국어 폰트 embed | § 10 Phase 2 | ⭐⭐ (운영 진입) |
| docxtpl 도입 (placeholder) | § 4 D130 Phase 2 | ⭐ (양식 변경 빈도 ↑ 시) |
| W10 다중 DB 운영 | § 10.3 Phase 2 | ⭐ (운영 corpus) |

---

## § 13 평가

### Metric 1차

| Metric | 측정 방법 | 임계값 |
|---|---|---|
| template load 성공률 | 4 endpoint × .docx load (TemplateLoader.load_for) | 100% |
| fallback 발동율 | TemplateFallbackMeta.template_used != "endpoint" 비율 | 0% (sample 환경 기준) |
| head 2 표 채움 정확성 | NIA head 표 필드 ↔ ExportMetadata 매핑 (D131) 모든 cell 박힘 | 100% |
| 본문 채움 정확성 | endpoint 별 본문 표 cell ↔ artifact_response 정형 데이터 매핑 | 100% (cell 누락 0) |
| python-docx Document save 성공률 | bytes 출력 가능 | 100% |
| MS Word / LibreOffice 열림 검증 | 4 .docx + default × manual visual check (sample 5건) | 깨짐 없음 |
| 한국어 폰트 깨짐 (1차 limitation) | manual visual check | 시스템 default 한국어 폰트 한정 |

### 평가 corpus

- PetClinic corpus (§ 3.2 / § 3.4 일관)
- 4 endpoint (W9/W10/W13/W14) + 4 fallback (W8/W11/W12/W15) × .docx format = 8 조합 manual visual check
- python-docx unit test (head/body cell 채움 matrix)

### Phase 2 평가

- 양식 fidelity (NIA PDF 양식 vs 실 출력 visual diff)
- 사내·고객별 양식 적용 정확성
- 운영 corpus 의 W10 다중 DB / W13 internal class 풍부함

---

## § 14 결정 큐 박힘 — D128~D135

| # | 사항 | 결정 | axis |
|---|---|---|---|
| D128 | template 저장 위치 | **filesystem `docs/eval/templates/W{N}.docx`** + base.docx + default.docx. 망분리 친화. 사용자 업로드는 Phase 2. | 1 |
| D129 | template ↔ endpoint 매핑 | **(a) 1:1 + base Mixin** (head 2 표 공통). D8→W9 / D9→W10 / D3→W13 / D11→W14 (head 만). W8/W11/W12/W15 = default. | 2 |
| D130 | 적용 방식 | **(α) python-docx `Document(template).docx` load + content append**. NIA 양식 = placeholder 없음 → (β) docxtpl 미적합. | 3 |
| D131 | NIA 메타 ↔ ExportMetadata 매핑 | head 1 (이력) = generated_at + version + author + reviewer + "최초 작성". head 2 (식별) = endpoint title + project_name + endpoint name + 단계명 + generated_at + version. § 3.4 D124 footer 자동 메타와 분리 (footer 는 section footer 별 영역). | 4 |
| D132 | 포맷별 template | **1차 .docx only**. .xlsx/.ppt template = Phase 2. .md = template 무관. | 5 |
| D133 | sample 확보 방식 | **NIA CBD 가이드 PDF 보고 직접 .docx 양식 재현** (`docs/eval/templates/CBD SW개발 표준 산출물 관리 가이드.pdf`). 사내·고객별 template = Phase 2. | 6 |
| D134 | W14 abstraction mismatch | **(B) 코드만 + head 만** — D11 head 2 표 + 본문 = Java 코드. D11 케이스 표 자동 생성 = (A) Phase 2 (환각 측정 후). | 8 (신규) |
| D135 | 유효성 검증 + fallback | **graceful + default minimal layout fallback chain** (endpoint → base → code-built). `TemplateFallbackMeta` 로 추적. 1차 = log warning 만, footer 노출 X. | 7 |

`project_outstanding_work.md` § 2 결정 큐에 D128~D135 추가 박을 것 (본 매듭 마무리 시점).

---

## § 15 다음 매듭

본 매듭 마무리 후:
- **§ 3.5 묶음** 1차 design — 3-way 동시 export (개별 / .zip / 통합 .docx). async pattern 결정 (직렬 142s vs `asyncio.gather` ≈ 30s vs SSE progressive). 통합 .docx 책임 위치 (ai-service vs backend). .zip naming convention.

본 매듭 산출물:
- 본 design 문서 (`W16_platform_3_3_template_design.md`)
- NIA CBD 가이드 sample (`docs/eval/templates/CBD SW개발 표준 산출물 관리 가이드.pdf` + `.hwp`)
- `project_outstanding_work.md` D128~D135 박음 + 시작점 갱신

본 매듭 구현 산출물 (다음 코드 매듭, § 3.2 + § 3.4 구현과 묶임):
- 6 .docx 파일 작성 (`base.docx` + `W9_ERD.docx` + `W10_TABLE.docx` + `W13_COMPONENT.docx` + `W14_TEST.docx` + `default.docx`)
- `ai-service/src/ai_helper_ai/export/template_loader.py` (TemplateLoader + fallback chain)
- `ai-service/src/ai_helper_ai/export/template_renderer.py` (TemplateRenderer + NIA head 표 채움 + body + footer)
- `ai-service/src/ai_helper_ai/schemas/export.py` 에 `TemplateContext` + `TemplateFallbackMeta` 추가
- § 3.2 D123 .docx path 와 통합 (.docx 변환이 TemplateRenderer 호출하도록)
- 단위 테스트 (TemplateLoader fallback matrix · TemplateRenderer head/body 채움)
- e2e (4 endpoint × .docx 생성 + MS Word/LibreOffice manual visual check)

---

## § 16 외부 자산 / 참조

- 골격: `W16_ui_platform_design.md` § 3.3 reservation
- 직전 매듭들: `W16_platform_3_2_export_design.md` (D119~D123, Export 변환), `W16_platform_3_4_meta_design.md` (D124~D127, ExportMetadata schema)
- Sample 자료: `docs/eval/templates/CBD SW개발 표준 산출물 관리 가이드.pdf` (NIA, 2011.12, 79 page) + `.hwp` 동일 자료
- 가이드: `SI_LLM_구축_가이드_1.md` § 마무리 line 963 "한국 SI 산출물 양식에 집중"
- 회고: `phase4_retro.md` § 5 (50% 완료 인지) + § 6 (self-check rule)
- 후속 매듭: § 3.5 묶음 (다음) → § 3.6 검수 → § 3.7 D86 버전 → § 3.1 UI 통합. design 7 sub-section 중 3 완료 (§ 3.2 + § 3.4 + § 3.3), **4 남음**.
- NIA 자료 출처: https://nia.or.kr/site/nia_kor/ex/bbs/View.do?cbIdx=99852&bcIdx=6453
