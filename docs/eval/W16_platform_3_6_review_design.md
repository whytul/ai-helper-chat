# W16 § 3.6 — 검수 UX 1차 design

작성: 2026-05-24
상태: D144~D151 박음 (8 axis). 구현 1차 진입 전 design.
관련: `W16_ui_platform_design.md` § 3.6 reservation → 1차 design (본 문서). § 3.2 (D119~D123) / § 3.4 (D124~D127) / § 3.3 (D128~D135) / § 3.5 (D136~D143) 위에 박힘.

본 문서 = platform 골격 § 3.6 의 sub-feature 1차 design. 5번째 매듭 (7 sub-section 중 5/7). 남은 매듭: § 3.7 D86 버전 관리 / § 3.1 8 endpoint view UI 통합.

---

## § 0 Self-check (rule)

1. **본질 axis** — 검수 UX. 산출물에 LLM 보강·정형 부분 시각화 — 검수자가 *어디부터 봐야 하나* 명확화. § 3.5 event 의 `confidence_summary` 가 input, § 3.4 footer 메타와 위치 분리. 가이드 § 2.1 *"산출물 검수"* 직결.
2. **미커버 axis** — 변환 자체 (§ 3.2 박힘), 양식 (§ 3.3 박힘), 메타 입력 (§ 3.4 박힘), 묶음 호출 (§ 3.5 박힘), archive·diff·재현 (§ 3.7 다음), endpoint view UI 통합 (§ 3.1 다음). 본 매듭은 *시각화* 만, 검수 *action* (코멘트/승인/반려) Phase 2.
3. **사용자 가치 단계** — *검수자 신뢰성 노출* — 산출물 chip 보고 *MED 부터 우선 검수* 흐름 자연. 정형 truth (HIGH) 는 검수 skip → 검수 시간 ↓. 산출물 자체에 박혀 외부 공유 시에도 보존.
4. **기술 데모 매듭 아님** — 본질 매듭. 산출물 platform 의 *마지막 1마일* — 생성·변환·전송 다 완벽해도 검수자가 *어디 의심해야 하나* 모르면 platform 가치 ↓.

---

## § 1 본질 / 배경

### 1.1 reservation → 1차 design

`W16_ui_platform_design.md` § 3.6 에 reservation 박혔던 2 axis (chip 시각화 방식 / 정형 vs LLM 보강 구분 marker) 가 매듭 진입 후 **8 axis 로 확장**:

| reservation (골격) | 1차 design (본 매듭) |
|---|---|
| chip 시각화 방식 (색·아이콘·텍스트) | D146 — (C) 색+아이콘+텍스트 박음 |
| 정형 vs LLM 보강 구분 marker | D147 — (A) sentinel 주석 박음 |
| (reservation 없음) | D144 — 1차 scope (section grain) |
| (reservation 없음) | D145 — 검수 데이터 source (section metadata) |
| (reservation 없음) | D148 — chip 위치 본문 (margin 줄 끝) |
| (reservation 없음) | D149 — chip 위치 표지 (표지 상단 큰 chip 박스) |
| (reservation 없음) | D150 — fallback 경고 (산출물 본문 상단 callout) |
| (reservation 없음) | D151 — 검수 actions (read-only 1차) |

§ 3.3 (D128~D135) / § 3.5 (D136~D143) 패턴 답습 — reservation 초과는 정상.

### 1.2 검수 UX 의 본질

산출물 파일이 검수자에게 전달되는 상황 — 검수자가 산출물 보면서 다음을 알아야 함:

- **어디부터 봐야 하나** — 정형 truth (HIGH) 는 코드 AST 추출 = 검수 skip 가능. LLM 보강 (MED) 부터 *우선* 검수 흐름 자연.
- **얼마나 의심해야 하나** — confidence grain 별 (HIGH/MED/LOW) + LLM fallback 여부.
- **어떤 endpoint 가 문제** — § 3.5 묶음 호출 시 8 endpoint 중 어느 산출물이 fallback 발생.

§ 3.5 event 의 `confidence_summary` = endpoint 단위 (HIGH/MED/LOW count + llm_fallback_used). 본 매듭이 *fine-grained* 화 — section 단위 metadata 박음. 8 endpoint × N section = 검수자 입장에서 chip 따라 *어느 section* 부터 볼지 시각 신호.

### 1.3 § 3.5 event 자산 + axis 1 (B) section grain 박힘

§ 3.5 D141 박힌 event 의 `confidence_summary` = endpoint 단위. 본 매듭 D144 (B) 박힘 = section 단위 = *1단계 fine-grained* 화. sentence 단위 (C) 미박음 (환각 위험 ↑ + W8~W15 LLM 호출 코드 모두 변경).

section 단위 = ai-service 가 W8~W15 markdown 생성 시 **heading 별 metadata** 박음. 박는 방식:

- 정형 영역 (코드 AST 추출) → confidence=HIGH 자동 (heuristic, 무조건)
- LLM description 영역 (W8~W13 화이트리스트) → validate 통과 시 MED, 실패 시 LOW
- W14/W15 LLM 영역 (test body / risk_level) → 검증 결과별 (parse 통과 = MED, 실패 = LOW)

환각 영역 0 — *정형/LLM 분리는 기존 화이트리스트 패턴 답습* (W5/W8/W9/W10/W11/W12/W13 정신 일관).

### 1.4 8 axis 컨펌 (2026-05-24)

mock html 3개 (`axis1_scope_mock.html` 3 옵션 / `axis3_chip_style_mock.html` 3 옵션 + 색맹 a11y grayscale / `axis5_position_mock.html` 4 옵션) 시각화 후 사용자 컨펌:

| axis | 결정 | D# |
|---|---|---|
| 1 — 1차 scope | (B) 표지 + 본문 inline chip (section grain) | D144 |
| 2 — 검수 데이터 source | (B) section 단위 (heading 별 metadata) | D145 |
| 3 — chip 시각화 방식 | (C) 색+아이콘+텍스트 (HIGH/MED/LOW) | D146 |
| 4 — 정형 vs LLM 보강 marker | (A) sentinel 주석 `<!-- llm:section confidence=med -->` | D147 |
| 5 — chip 위치 (본문) | (B) margin 줄 끝 (오른쪽 margin chip) | D148 |
| 6 — chip 위치 (표지) | (A) 표지 상단 큰 chip 박스 | D149 |
| 7 — fallback 경고 | (A) 산출물 본문 상단 callout | D150 |
| 8 — 검수 actions | (A) read-only 1차 (chip 만 표시) | D151 |

---

## § 2 D144 — 1차 scope (section grain)

**박힘**: (B) 표지 + 본문 inline chip (section grain).

### 2.1 옵션 비교

| 옵션 | grain | 코드 변경 | 환각 위험 | 검수 가치 |
|---|---|---|---|---|
| (A) 표지/footer chip 만 | endpoint | UI 측만 (§ 3.5 event 직접 활용) | 0 | 너무 거칠 — 본문에서 *어디부터* 검수할지 신호 없음 |
| (B) 표지 + 본문 inline | section (heading 단위) | ai-service + UI | 0 (정형/LLM 분리는 기존 화이트리스트) | section 단위 정확한 검수 우선순위 |
| (C) 표지 + 본문 + sentinel | sentence (LLM 응답 안 sentinel) | W8~W15 LLM 호출 코드 모두 | ↑ (LLM 이 sentinel 잘못 박음) | 최대 fine-grained, 노이즈 큼 |

### 2.2 section grain 본질

1 산출물 = N section (markdown heading H2/H3). 각 section 의 confidence = 그 section 내부의 *정형/LLM 비중* 종합.

예시 — ERD 산출물의 section 별 confidence:

| section | grain | confidence | 근거 |
|---|---|---|---|
| `## 개요` | heading | HIGH | 정형 truth (entity count + relationship count) |
| `## 전체 ERD` | heading | HIGH | Mermaid erDiagram (W3 JPA AST) |
| `## Entity 상세` | heading | HIGH | section 자체는 정형 — 내부 entity 들이 각자 confidence |
| `### User` | sub-heading | HIGH | JPA `@Entity` annotation + 컬럼 표 |
| `### Order` | sub-heading | MED | description LLM 보강 (validate 통과) |

heading 옆 1 chip = section *전체* 의 confidence. 사용자가 본문 깊이 안 들어가도 section 단위 정합성 신호 인지.

---

## § 3 D145 — 검수 데이터 source (section metadata)

**박힘**: (B) section 단위 (heading 별 metadata).

### 3.1 ai-service 측 변경

W8~W15 의 markdown 생성 시 *각 heading 직전* 에 sentinel comment 박음. 책임 = ai-service `services/spec/*` + `services/dev/*`.

박는 방식 (예: W9 ERD):

```python
def render_erd_markdown(erd_spec: ErdSpec) -> str:
    lines = []
    lines.append(_section_marker("section", confidence="high", source="formal"))
    lines.append("## 개요")
    lines.append(f"본 ERD 는 {erd_spec.domain} 의 entity 관계를 정의합니다...")

    lines.append(_section_marker("section", confidence="high", source="formal"))
    lines.append("## 전체 ERD")
    lines.append("```mermaid")
    lines.append(erd_spec.mermaid)
    lines.append("```")

    lines.append(_section_marker("section", confidence="high", source="formal"))
    lines.append("## Entity 상세")
    for entity in erd_spec.entities:
        conf = "med" if entity.description else "high"
        lines.append(_section_marker("subsection", confidence=conf,
                                      source="llm" if entity.description else "formal"))
        lines.append(f"### {entity.name}")
        if entity.description:
            lines.append(entity.description)
        lines.append(_render_column_table(entity.columns))

    return "\n".join(lines)
```

`_section_marker` 가 sentinel 주석 박음 (D147 spec). confidence 매핑:

| section 영역 | confidence | source |
|---|---|---|
| heading + 정형 표 (컬럼/관계/메서드 등 AST 추출) | HIGH | formal |
| description 문장 (validate 통과 LLM 영역) | MED | llm |
| validate 실패 / LLM timeout / 정형 vs LLM 모순 (fallback) | LOW | fallback |
| W14 test body / W15 risk_level rationale (LLM 영역) | MED (parse OK) / LOW (parse 실패) | llm |

### 3.2 endpoint 별 section 분포 (운영 측정 input)

| endpoint | 정형 section | LLM section | fallback 영역 |
|---|---|---|---|
| W8 API 명세 | 개요/Controller 목록/엔드포인트 표 | description (controller·method 별) | LLM timeout |
| W9 ERD | 개요/전체 ERD/Entity 목록 | entity description / relationship description | validate (max 30자 명사구) 실패 |
| W10 테이블 | 개요/테이블 목록/컬럼 표 | column description / table description | validate (max 50자 / 80자) 실패 |
| W11 CRUD | 개요/매트릭스/cell 상세 | (정형 only, LLM description 없음) | confidence 휴리스틱 계산 |
| W12 시퀀스 | 개요/Mermaid/chain edge | message label (LLM) | validate (PascalCase/Mermaid keyword) 실패 |
| W13 컴포넌트 | 개요/매트릭스/컴포넌트 상세 | component description | validate (max 50자 / 명사구 동사 종결) 실패 |
| W14 단위 테스트 | target signature/Mockito setup | test body + assertion + scenario | parse 실패 (D70 backend syntax 검증) |
| W15 영향 분석 | callers BFS chain/cross-domain flag | risk_level enum + rationale | LLM timeout / enum 강제 실패 |

### 3.3 confidence_summary 합산 (§ 3.5 event 일관)

§ 3.5 event 의 `confidence_summary` = endpoint 단위 종합 = `{high: N, medium: N, low: N}` count. **본 매듭이 ai-service 측에서 *section 단위로 박은 후 endpoint 단위로 합산* 하는 layer 박음** — § 3.5 event 박는 코드 위에서 `_count_confidences(sections)` util 호출.

```python
def count_confidences(markdown: str) -> ConfidenceSummary:
    """sentinel marker 파싱 후 confidence count 합산."""
    sections = parse_sentinel_markers(markdown)  # D147 parser
    return ConfidenceSummary(
        high=sum(1 for s in sections if s.confidence == "high"),
        medium=sum(1 for s in sections if s.confidence == "med"),
        low=sum(1 for s in sections if s.confidence == "low"),
    )
```

§ 3.5 event 의 `confidence_summary` 박는 위치 = endpoint 완료 시 한번 — 본 util 호출.

---

## § 4 D146 — chip 시각화 (색+아이콘+텍스트)

**박힘**: (C) 색+아이콘+텍스트.

### 4.1 옵션 비교

| 옵션 | encoding | 접근성 | screen reader | 1차 채택 |
|---|---|---|---|---|
| (A) 색만 | 색 only | 색맹 차단 (한국 남성 5%) | ✗ "H/M/L" 약자 모호 | ❌ |
| (B) 색+아이콘 | 색 + 형태 (lucide check/alert/x) | 색 + 형태 dual | △ aria-label 박아야 | ❌ — SI 컨텍스트 친화 약함 |
| (C) 색+아이콘+텍스트 | triple encoding | 완전 접근성 | ✓ "HIGH/MED/LOW" 명확 | ✅ |

SI 검수자 환경 다양 (정부 산하 기관 = 다양한 OS/접근성 요구) → (C) triple encoding 보수적 안전.

### 4.2 chip 디자인 spec

W16 UI MVP 의 zinc/violet 톤 + lucide 아이콘 자산 그대로 활용.

| chip | 색 | 아이콘 (lucide) | 텍스트 |
|---|---|---|---|
| HIGH | green-100 bg / green-700 text / green-500 border | `check` | "HIGH" |
| MED | amber-100 bg / amber-700 text / amber-500 border | `alert-triangle` | "MED" |
| LOW | red-100 bg / red-700 text / red-500 border | `x-circle` | "LOW" |

CSS spec:

```css
.chip {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 4px 10px; border-radius: 5px;
  font-size: 11px; font-weight: 600;
  border: 1px solid transparent;
  font-family: "Inter", system-ui, sans-serif;
}
.chip.high { background: var(--green-100); color: var(--green-700); border-color: var(--green-500); }
.chip.med  { background: var(--amber-100); color: var(--amber-700); border-color: var(--amber-500); }
.chip.low  { background: var(--red-100); color: var(--red-700); border-color: var(--red-500); }
```

axis 3 mock html (`axis3_chip_style_mock.html`) 의 옵션 C spec 박힘 — 그 디자인 그대로 구현.

### 4.3 ARIA + screen reader

```html
<span class="chip med" role="status" aria-label="검수 신뢰도: 중간, LLM 보강 영역">
  <svg aria-hidden="true">...</svg>
  MED
</span>
```

- `role="status"` — screen reader 가 chip 인지
- `aria-label` — 색·아이콘 안 보여도 의미 전달
- `aria-hidden` on svg — 아이콘은 장식, 의미는 텍스트로

---

## § 5 D147 — sentinel marker 형식

**박힘**: (A) sentinel 주석.

### 5.1 옵션 비교

| 옵션 | marker | markdown 호환 | Export 호환 | 1차 채택 |
|---|---|---|---|---|
| (A) sentinel 주석 | `<!-- llm:section confidence=med source=llm -->` | ✓ markdown native (github/notion/외부 도구) | § 3.2 변환 시 marker 인식 → chip 렌더 | ✅ |
| (B) 별 메타 컬럼 | section 별 메타 표 박음 | 표 깨짐 (정형 표 vs 메타 표 혼동) | 표 추가 변환 | ❌ |
| (C) DOM annotation | UI 변환 시점에만 data-attr 박음 | markdown native 0 | Export 미작동 (`.docx` 등에서 안 보임) | ❌ |

### 5.2 sentinel marker syntax

```html
<!-- llm:section confidence=high source=formal -->
## 개요

<!-- llm:section confidence=med source=llm -->
### Order
주문 정보를 저장합니다. User 와 N:1 관계.

<!-- llm:section confidence=low source=fallback -->
### Payment
(LLM fallback — description 미생성)
```

**parser spec**:

```python
SENTINEL_REGEX = re.compile(
    r'<!--\s*llm:(?P<kind>section|subsection)'
    r'\s+confidence=(?P<conf>high|med|low)'
    r'\s+source=(?P<src>formal|llm|fallback)'
    r'\s*-->'
)

class SectionMarker(BaseModel):
    kind: Literal["section", "subsection"]
    confidence: Literal["high", "med", "low"]
    source: Literal["formal", "llm", "fallback"]
    line_no: int  # markdown 안 line 번호

def parse_sentinel_markers(markdown: str) -> list[SectionMarker]:
    return [
        SectionMarker(kind=m.group("kind"), confidence=m.group("conf"),
                       source=m.group("src"),
                       line_no=markdown[:m.start()].count("\n") + 1)
        for m in SENTINEL_REGEX.finditer(markdown)
    ]
```

### 5.3 marker 박는 위치 rule

- **각 heading 직전 1 marker** — heading H2/H3 단위 자연 (H4 이하는 미박음 — section grain 너무 fine)
- **marker → heading 매핑** = marker 다음 첫 heading
- **marker 누락 시** = confidence 미표시 (chip 안 박힘) — 검수자에게 *해당 section 은 신호 없음* 의미

### 5.4 Export 변환 호환성 (§ 3.2 D123)

§ 3.2 의 `.docx` 변환 (markdown-it-py AST → python-docx) 시 sentinel comment 가 AST 의 `html_inline` 토큰으로 들어옴 — 변환 layer 가 인식해서 chip 박음:

```python
# § 3.2 markdown-it-py renderer 확장
def render_html_inline(token, env):
    match = SENTINEL_REGEX.match(token.content)
    if match:
        env.setdefault("pending_chip", []).append(SectionMarker.from_match(match))
        return ""  # sentinel 자체는 출력 X
    return token.content

def render_heading_open(token, env):
    chip = env.pop("pending_chip", [])
    # heading 옆에 chip 박는 python-docx run 추가
    ...
```

`.xlsx` / `.ppt` 변환은 정형 데이터 직접 매핑 (§ 3.2 D123) — sentinel 미사용, ai-service 가 `ConfidenceSummary` 데이터를 직접 박음.

`.md` 변환 (pass-through) = sentinel 그대로 보존 — UI 측 markdown renderer 가 chip 렌더 (§ 6).

---

## § 6 D148 — chip 위치 (본문, margin 줄 끝)

**박힘**: (B) margin 줄 끝.

### 6.1 옵션 비교 (axis 5 mock 박힘)

| 옵션 | noise | 검수 정확도 | Export 호환 | 1차 채택 |
|---|---|---|---|---|
| (A) inline (문장 끝) | 높음 (표 셀까지 침투) | 매우 높음 | ✓ | ❌ |
| (B) margin 줄 끝 | 낮음 | 높음 | ✓ (.docx margin 또는 본문 우측) | ✅ |
| (C) floating panel sidebar | 매우 낮음 | 중간 (1단계 거침) | ✗ Export 미작동 | ❌ |
| (D) hover tooltip | 매우 낮음 | 낮음 (발견성 ↓↓) | ✗ touch/Export 미작동 | ❌ |

### 6.2 UI 측 구현 (`Markdown.tsx` 확장)

react-markdown 의 `components` 옵션으로 heading custom renderer 박음:

```tsx
function Heading({ level, children, node }: HeadingProps) {
  const chip = useChipForHeading(node);  // sentinel marker → chip 매핑
  const HTag = `h${level}` as const;
  return (
    <div className="heading-row">
      <HTag>{children}</HTag>
      {chip && <ConfidenceChip {...chip} />}
    </div>
  );
}

// CSS
.heading-row {
  display: grid;
  grid-template-columns: 1fr auto;
  align-items: baseline;
  gap: 16px;
}
.heading-row .chip { justify-self: end; }
```

`useChipForHeading` hook = react-markdown rehype plugin 으로 sentinel comment 박힌 직후 heading 의 props 에 chip data 박음.

### 6.3 `.docx` Export 변환 (§ 3.2 답습)

python-docx 의 `Paragraph` + tab 으로 우측 정렬 chip 박음:

```python
def add_heading_with_chip(doc, text, level, chip_data):
    para = doc.add_heading(text, level)
    if chip_data:
        # tab right-align + chip text run
        para.paragraph_format.tab_stops.add_tab_stop(
            width=Inches(6.0), alignment=WD_TAB_ALIGNMENT.RIGHT)
        run = para.add_run(f"\t[{chip_data.confidence.upper()}]")
        run.font.color.rgb = CHIP_COLORS[chip_data.confidence]
        run.font.size = Pt(9)
        run.font.bold = True
```

`.docx` 는 SVG 아이콘 박기 부담 ↑ → 텍스트만 (`[HIGH]` / `[MED]` / `[LOW]`) + 색. § 3.4 footer chip 박힘 패턴 답습.

### 6.4 Phase 2 부채 — responsive

모바일 좁은 화면에선 margin chip 보일 자리 없음 → 자동 inline 전환 (CSS media query). 1차 = 데스크탑 친화 (PC 검수가 SI 표준 환경).

---

## § 7 D149 — chip 위치 (표지, 표지 상단 큰 chip 박스)

**박힘**: (A) 표지 상단 큰 chip 박스.

### 7.1 § 3.4 footer 메타와 위치 분리

| 위치 | 역할 | chip 크기 | grain |
|---|---|---|---|
| **표지 상단** (§ 3.6 본 매듭) | *우선순위* 신호 (검수자 첫 인상) | 큰 chip (font 14px) | endpoint 종합 |
| **본문 heading 옆** (§ 3.6 본 매듭) | *위치* 신호 (어느 section 의심) | 작은 chip (font 11px) | section |
| **footer 메타** (§ 3.4 D124 박힘) | *발견* 메타 (생성 정보) | 작은 chip (font 10px) | endpoint 종합 (요약) |

표지 상단 큰 chip = *우선순위 신호*. 검수자 산출물 펼치자마자 보임 — "이 산출물은 HIGH 4, MED 1, LOW 0" → MED 1개 부터 우선 검수.

### 7.2 표지 chip 박스 spec

```html
<div class="cover-chips-box">
  <div class="cover-chips-label">검수 신호</div>
  <div class="cover-chips">
    <span class="chip-large high">
      <svg>check</svg> HIGH <span class="count">4</span>
    </span>
    <span class="chip-large med">
      <svg>alert</svg> MED <span class="count">1</span>
    </span>
    <span class="chip-large low">
      <svg>x</svg> LOW <span class="count">0</span>
    </span>
    <span class="chip-large fallback">
      fallback 0%
    </span>
  </div>
</div>
```

- 위치 = 표지 page 의 *제목 직후* (§ 3.4 표지 spec 일관)
- chip 크기 = font 14px (heading 옆 11px 의 1.3 배)
- 4번째 chip = `llm_fallback_used` 율 (§ 3.5 event 의 `llm_fallback_used` boolean → endpoint 별 평균 또는 단일 endpoint 일 시 0%/100%)

axis 1 mock (`axis1_scope_mock.html`) 의 표지 디자인 그대로 — 옵션 B 의 cover chip 박스 spec.

### 7.3 `.docx` Export 변환

§ 3.4 D127 박힌 `.docx` 표지 page (제목 + 메타 표 + chip 박스) 패턴 — § 3.4 의 표 5 row 직후에 chip 박스 행 추가. 자세히는 § 3.2 D123 의 `.docx` 매핑 layer 가 ConfidenceSummary 박을 위치 갖고 있음.

---

## § 8 D150 — fallback 경고 (산출물 본문 상단 callout)

**박힘**: (A) 산출물 본문 상단 callout.

### 8.1 옵션 비교

| 옵션 | 위치 | Export 호환 | 검수 가치 | 1차 채택 |
|---|---|---|---|---|
| (A) 본문 상단 callout | 산출물 안 (표지 다음, 본문 시작 전) | ✓ (.md/.docx 모두) | 외부 공유 시에도 보존 | ✅ |
| (B) UI 페이지 banner | UI 페이지 상단 | ✗ Export 안 보임 | UI 한정 | ❌ Phase 2 |
| (C) § 3.5 event 그대로 (별 추가 X) | event 만 | 산출물 안 보임 | UI 한정 | ❌ |
| (D) (A)+(B) 둘 다 | 본문 + UI | ✓ | 가장 풍부 | ❌ — 1차 (A) 만 |

### 8.2 callout 박는 조건

`llm_fallback_used == True` 일 때만 박음. 정상 시 미박음 (불필요 noise 회피).

```python
def maybe_add_fallback_callout(lines, generation_metadata):
    if generation_metadata.llm_fallback_used:
        lines.append("")
        lines.append('<!-- llm:callout severity=warning -->')
        lines.append('> ⚠ **LLM fallback 발생**')
        lines.append('>')
        lines.append('> 정형 truth 만 사용 — 정형 vs LLM 모순으로 LLM 응답 폐기됨')
        lines.append('>')
        lines.append('> 우선 검수 대상: 본문의 LOW chip 박힌 section')
        lines.append("")
```

markdown 의 `>` blockquote 활용 — markdown native, 모든 외부 도구 호환.

### 8.3 callout 디자인 (UI 측)

react-markdown 의 `blockquote` custom renderer + sentinel `<!-- llm:callout -->` 인식:

```tsx
function CalloutBlockquote({ children, severity }: Props) {
  return (
    <div className={`callout callout-${severity}`}>
      <AlertTriangle aria-hidden />
      <div>{children}</div>
    </div>
  );
}

// CSS — axis 3 mock 의 fallback-demo-C 디자인 답습
.callout-warning {
  background: var(--amber-100); color: var(--amber-700);
  padding: 12px 14px; border-radius: 6px;
  display: flex; gap: 10px; align-items: flex-start;
  border-left: 3px solid var(--amber-500);
}
```

### 8.4 `.docx` Export 변환

python-docx 의 `Shading` + border + amber 색 paragraph 박음. 아이콘은 텍스트 (`⚠`) 만 — emoji 안전 영역.

---

## § 9 D151 — 검수 actions (read-only 1차)

**박힘**: (A) read-only 1차 (chip 만 표시).

### 9.1 옵션 비교

| 옵션 | 사용자 가치 | 분량 | 1차 채택 |
|---|---|---|---|
| (A) read-only (chip 만) | 검수 시각화 1차 가치 검증 | ~1050줄 | ✅ |
| (B) 코멘트 박기 (사이드바 thread) | 검수자 협업 (반려 사유 명시) | + ~800줄 (코멘트 DB + UI thread) | ❌ Phase 2 |
| (C) 승인·반려 흐름 | 결재 흐름 (조직 절차) | + ~1500줄 (워크플로우 + 알림 + 권한) | ❌ Phase 2 |

### 9.2 1차 = *시각화* 만

본 매듭의 본질 = "검수자가 어디부터 봐야 하나" 명확화 — *시각화* 자체. *action* 은 운영 검증 후 가치 측정 자연.

운영 측정 input:
- 검수자가 *MED chip 박힌 section* 의 description 을 *실제 어떤 정확도* 로 잡아내나? (정성 측정)
- LLM fallback callout 보고 *실제 검수 흐름* 어떻게 바뀌나? (사용자 abort/재실행 패턴)
- chip 미박힌 section (sentinel 누락) 발견 빈도

이 측정값이 (B) 코멘트 / (C) 결재 흐름 의 가치 검증 input.

### 9.3 Phase 2 actions 후보

- **코멘트 박기** — chip 클릭 → 코멘트 input → backend `comments` 테이블 (artifact_id + section_id + user + text + timestamp). 다른 검수자가 코멘트 thread 추적
- **승인/반려** — workflow state machine (draft / in_review / approved / rejected). 권한 layer (검수자 vs 작성자)
- **수정 요청** — 반려 시 *어느 section* 어떤 수정 요청인지 markdown 안 inline 코멘트
- **diff 가시화** — § 3.7 D86 archive 와 묶임 — 이전 버전 vs 현재 버전 검수 변경 추적

---

## § 10 schema spec

### 10.1 ai-service 측 (markdown 생성 + sentinel 박음)

```python
# ai_helper_ai/schemas/review.py
class SectionMarker(BaseModel):
    kind: Literal["section", "subsection"]
    confidence: Literal["high", "med", "low"]
    source: Literal["formal", "llm", "fallback"]
    line_no: int

class CalloutMarker(BaseModel):
    severity: Literal["warning", "info", "error"]
    line_no: int

class ConfidenceSummary(BaseModel):  # § 3.5 event 일관
    high: int = 0
    medium: int = 0
    low: int = 0

def render_section_marker(confidence: str, source: str, kind: str = "section") -> str:
    return f"<!-- llm:{kind} confidence={confidence} source={source} -->"

def parse_sentinel_markers(markdown: str) -> list[SectionMarker]:
    ...

def parse_callout_markers(markdown: str) -> list[CalloutMarker]:
    ...

def count_confidences(markdown: str) -> ConfidenceSummary:
    sections = parse_sentinel_markers(markdown)
    return ConfidenceSummary(
        high=sum(1 for s in sections if s.confidence == "high"),
        medium=sum(1 for s in sections if s.confidence == "med"),
        low=sum(1 for s in sections if s.confidence == "low"),
    )
```

### 10.2 § 3.5 event 의 `confidence_summary` 박는 위치

§ 3.5 D141 의 `endpoint_completed` event payload 의 `confidence_summary` 필드 = 본 매듭의 `count_confidences(markdown)` 결과. ai-service `bundle_service.run_one_endpoint(ep)` 안에서 markdown 생성 직후 호출:

```python
async def run_one_endpoint(ep) -> EndpointResult:
    markdown = await generate_markdown(ep)  # W8~W15 각각의 service 호출
    confidence = count_confidences(markdown)
    return EndpointResult(
        markdown=markdown,
        confidence_summary=confidence,  # § 3.5 event 박힘
        llm_fallback_used=detect_fallback(markdown),
    )
```

### 10.3 UI 측 (`Markdown.tsx` 확장)

```tsx
// rehype plugin — sentinel comment 인식 + 다음 heading 의 props 에 chip data 박음
function rehypeSentinelChips() {
  return (tree: Root) => {
    visit(tree, "raw", (node, index, parent) => {
      const match = SENTINEL_REGEX.exec(node.value);
      if (!match) return;
      // 다음 heading element 찾아 chip data 박음
      for (let i = index + 1; i < parent.children.length; i++) {
        const next = parent.children[i];
        if (isHeading(next)) {
          next.data = next.data || {};
          next.data.hProperties = next.data.hProperties || {};
          next.data.hProperties["data-chip-confidence"] = match.groups.conf;
          next.data.hProperties["data-chip-source"] = match.groups.src;
          break;
        }
      }
    });
  };
}

// react-markdown 사용
<ReactMarkdown
  rehypePlugins={[rehypeSentinelChips, rehypeRaw]}
  components={{
    h2: HeadingWithChip("h2"),
    h3: HeadingWithChip("h3"),
    blockquote: CalloutBlockquote,
  }}
>
  {markdown}
</ReactMarkdown>
```

### 10.4 표지 chip 박스 (UI + Export 공통 데이터)

```python
class CoverChipBox(BaseModel):
    confidence_summary: ConfidenceSummary
    llm_fallback_used: bool
    fallback_rate: float = 0.0  # § 3.5 묶음 시 endpoint 별 평균
```

UI 측 = `<CoverChipBox>` React 컴포넌트. Export 측 = python-docx 의 표지 page 박는 layer 가 같은 데이터 받음.

---

## § 11 구현 분량 예상

| 모듈 | 신규/수정 | 분량 |
|---|---|---|
| ai-service `schemas/review.py` — SectionMarker / CalloutMarker / ConfidenceSummary / parser / count_confidences | 신규 ~80 줄 | 80 |
| ai-service `services/spec/*` + `services/dev/*` — W8~W15 markdown 생성 시 sentinel 박음 (8 endpoint × ~25 줄) | 수정 ~200 줄 | 200 |
| ai-service `services/bundle_service.py` (§ 3.5) — `confidence_summary` event 박을 때 `count_confidences` 호출 | 수정 ~20 줄 | 20 |
| ai-service `utils/fallback_callout.py` — `maybe_add_fallback_callout` + 회귀 | 신규 ~40 줄 | 40 |
| § 3.2 markdown-it-py `.docx` 변환 layer 확장 — sentinel 인식 + chip 박음 (heading + callout) | 수정 ~80 줄 | 80 |
| 단위 테스트 (sentinel parse / count / endpoint 별 markdown sample 회귀) | 신규 ~150 줄 | 150 |
| UI `lib/rehypeSentinelChips.ts` — rehype plugin | 신규 ~70 줄 | 70 |
| UI `components/ConfidenceChip.tsx` + CSS | 신규 ~80 줄 | 80 |
| UI `components/HeadingWithChip.tsx` (h2/h3 wrapper) + CSS (heading-row grid) | 신규 ~60 줄 | 60 |
| UI `components/CoverChipBox.tsx` + CSS | 신규 ~80 줄 | 80 |
| UI `components/CalloutBlockquote.tsx` + CSS | 신규 ~40 줄 | 40 |
| UI `Markdown.tsx` 통합 (rehype + components) | 수정 ~30 줄 | 30 |
| UI 측 회귀 (ConfidenceChip 색·아이콘·텍스트 / Heading chip 위치 / Cover chip 박스 / Callout) | 신규 ~80 줄 | 80 |
| Export e2e (markdown sample 8 endpoint → `.docx` 변환 후 chip 렌더 검증) | 신규 ~60 줄 | 60 |
| **합계** | | **~1090 줄** |

§ 3.5 (~1070줄) 와 비슷한 분량. ai-service 측 분량 (~340줄) < UI 측 분량 (~440줄) — 검수 UX 본질 = UI 측.

---

## § 12 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| sentence 단위 chip (sentinel LLM 응답에 박음) | axis 1 D144 | ⭐ (환각 위험 + 운영 가치 검증 후) |
| 코멘트 박기 (chip 클릭 → thread) | axis 8 D151 | ⭐⭐ (운영 검증 후 검수자 협업 가치 ↑) |
| 승인·반려 흐름 (workflow + 권한 + 알림) | axis 8 D151 | ⭐⭐ (조직 결재 절차, 운영 진입 시) |
| 수정 요청 (반려 시 inline 코멘트) | axis 8 D151 | ⭐ (B 박힌 후) |
| UI banner (페이지 상단 fallback 경고) — (A) callout 외 추가 | axis 7 D150 | ⭐ (운영 fallback 빈도 측정 후) |
| responsive (모바일 좁은 화면 = inline 자동 전환) | axis 5 D148 | ⭐ (PC 검수 우선) |
| W14 parse_valid_rate + W12 mermaid_syntax_valid → confidence_summary 통합 | § 3.5 D141 + 본 매듭 | ⭐⭐ (검수 신호 다양화) |
| floating panel sidebar (검수 패널 — chip list + scroll sync) | axis 5 D148 | ⭐ (운영 단계별 검수 흐름 확립 후) |
| chip 클릭 → backend Phase 2 코멘트 / 승인 흐름 (axis 8 묶임) | axis 5 + 8 | ⭐⭐ |
| `.xlsx` / `.ppt` chip 렌더 (현 sentinel 은 .md/.docx 중심) | § 3.2 D123 + 본 매듭 | ⭐ (운영 corpus 진입 시) |
| 검수 흐름 분석 dashboard (어떤 endpoint 가 fallback 자주, 어떤 section MED 많이) | 운영 측정 | ⭐⭐ (검수 흐름 개선 input) |

---

## § 13 평가 metric

| metric | 의미 | 측정 |
|---|---|---|
| sentinel parse rate | markdown 안 sentinel marker 인식 성공률 | 단위 테스트 (8 endpoint sample × N section) |
| confidence_summary 정합성 | § 3.5 event 의 count 가 markdown 안 chip 수와 일치 | bundle e2e |
| chip 렌더 timing | markdown → rehype → React render 까지 시간 | UI 측 (large markdown 1MB sample) |
| Export `.docx` chip fidelity | sample markdown → `.docx` 변환 후 chip 보존 (시각 검증) | manual sample |
| fallback callout 빈도 | endpoint × project 별 fallback 발생률 | 운영 데이터 (Phase 7 일괄) |
| 검수 TTC (Time-To-Correction) | 검수자가 잘못된 LLM 보강 찾기까지 걸린 시간 | manual sample (검수자 1명 × 5 산출물) |
| chip 분포 정합성 | HIGH/MED/LOW 비율이 endpoint 별 정형/LLM 비중과 일치 | sample 측정 (W8~W15 expected vs actual) |

---

## § 14 외부 자산 / 참조

- **§ 3.2 Export design** (`b437808`, D119~D123) — markdown-it-py `.docx` 변환 layer 가 sentinel 인식 layer 박힐 곳
- **§ 3.4 메타 design** (`2cbfcbf`, D124~D127) — footer 메타 chip + 표지 page 위치 (본 매듭의 표지 chip 박스 위치 input)
- **§ 3.5 묶음 design** (`7ef9e5e`, D136~D143) — `confidence_summary` event 박는 layer + ai-service `bundle_service`
- **§ 3.3 양식 design** (`92e5696`, D128~D135) — NIA 양식 layout 안에서 chip 박을 위치 (양식 호환 검토 Phase 2)
- **W16 UI MVP 자산** — `Markdown.tsx` (react-markdown + mermaid 분기) / zinc/violet 톤 + lucide 아이콘 / `@microsoft/fetch-event-source`
- **mock html 3개** — `axis1_scope_mock.html` (1차 scope 옵션 시각화) / `axis3_chip_style_mock.html` (chip 디자인 비교 + a11y grayscale) / `axis5_position_mock.html` (chip 위치 옵션 비교)

---

## § 15 다음 매듭

본 매듭 종료 후 platform 골격 § 3 의 7 sub-section 중 **5/7 완료** (§ 3.2 / § 3.3 / § 3.4 / § 3.5 / § 3.6). 남은 매듭:

| 매듭 | 의존 input | 우선순위 |
|---|---|---|
| § 3.7 D86 버전 관리 | § 3.5 의 `run_id` + filesystem 자산 + 본 매듭의 `confidence_summary` → archive 메타 | ⭐⭐⭐ 다음 |
| § 3.1 8 endpoint view UI 통합 | § 3.2~§ 3.7 모든 매듭 박힌 후 UI 페이지 통합 | ⭐ (마지막) |

§ 3.7 가 자연 다음: § 3.5 의 `run_id` (UUID4) + filesystem (`exports_tmp/{run_id}/`) 자산 + 본 매듭의 `confidence_summary` 메타 → archive 매듭 (artifacts 테이블 영속화 + 버전 명명 규칙 + diff 가시화 + 재현 snapshot).
