# 요구사항 추적성 (Requirement Traceability) 1차 design

작성: 2026-05-24
상태: D168~D175 박음 (8 axis). 별 매듭 — platform 매듭 (§ 3.x) 전제 input layer.
관련: § 3.2 (D119~D123) / § 3.4 (D124~D127) / § 3.3 (D128~D135) / § 3.5 (D136~D143) / § 3.6 (D144~D151) / 별 매듭 W_functional_scope (D152~D159) / § 3.7 (D160~D167).

본 문서 = **SI 표준 본질 axis** — *platform 매듭의 전제 input layer*. § 3.1 박기 전 박힘 (UI 통합 시 요구사항 ID picker 박혀야 자연).

---

## § 0 Self-check (rule)

1. **본질 axis** — 요구사항 추적성 (traceability). SI 표준 = 요구사항 → 설계 → 구현 → 시험 *순방향* 일관 추적. 본 프로젝트 = 역방향 (코드 → 산출물) 박혀있어 *요구사항 정의서* 단계 결손. 모든 8 endpoint 산출물에 "관련 요구사항 ID" 매핑 X = SI 표준 위반.
2. **미커버 axis** — 변환·양식·메타·묶음·검수·archive·기능별 scope (platform 매듭 박힘) / endpoint view UI 통합 (§ 3.1 다음).
3. **사용자 가치 단계** — *SI 본질 결손 회복*. 검수자 + 외부 감사 (정부 SI / 회계) 추적성 보장. 요구사항 → 산출물 누락 detect. 요구사항 변경 시 영향 산출물 자동 발견.
4. **기술 데모 매듭 아님** — 본질 매듭 — *platform 매듭의 뼈대*. 본 매듭 미박힘 = 부채 박음 부자연 (운영 진입 시 큰 refactor 부담). 본 매듭 박힌 후 platform 매듭 (§ 3.7 + § 3.1) 소폭 정정.

---

## § 1 본질 / 배경

### 1.1 사용자 발견 (2026-05-24)

§ 3.7 D86 매듭 박힌 후 사용자 본질적 발견:

> "보통 SI 프로젝트는 요구사항정의서의 요구사항id가 키가 되어 산출물이 시작된다. 요구사항 ID는 RFP와 인터뷰를 통해 정의되고. 이단계 건너띄고 진행되어 산출물의 연결이 안된다."

→ **SI 표준 본질 axis 결손**. 본 프로젝트가 platform 매듭 6/7 박힌 시점에 발견. 부채 박는 게 *뼈대 axis 회피* 라 별 매듭 design 즉시 진입:

> "부채로 진행하기에는 뼈대 아닌가?"

→ 인정 + 별 매듭 design 즉시 진입.

### 1.2 SI 표준 흐름 (CBD 가이드 답습)

```
RFP / 인터뷰
  ↓
요구사항 정의서 (R-?) — 요구사항 ID 박힘 (예: SS_REQ_USER_001)
  ↓
유스케이스 명세서 — 유스케이스 ID ↔ 요구사항 ID
  ↓
설계 산출물 (D2 화면 / D3 컴포넌트 / D8 ERD / D9 테이블) — 모두 "관련 요구사항 ID" 박힘
  ↓
구현 (코드)
  ↓
시험 산출물 (D11 단위 / T6 인수) — "관련 요구사항 ID" 박힘
```

**CBD 가이드 박힘 확인** (PDF page 30/37/72/143):
- D2 사용자 인터페이스 설계서 = `관련 유스케이스 ID` column 박힘
- D3 컴포넌트 설계서 = `관련 유스케이스 ID` column 박힘
- D8 ERD = (시퀀스도 ID 박힘 path)
- T6 인수시험 시나리오 = `관련 요구사항 ID` column 박힘

→ 모든 산출물 *요구사항 ID 로 연결* = SI 표준 본질.

### 1.3 본 프로젝트 결손 매트릭스

| 산출물 | 현재 박힘 | 결손 |
|---|---|---|
| W8 API 명세 | controller method | 관련 요구사항 ID 매핑 X |
| W9 ERD | entity | 관련 요구사항 ID X |
| W10 테이블 정의서 | 테이블 | 관련 요구사항 ID X |
| W11 CRUD 매트릭스 | cell | 관련 요구사항 ID X |
| W12 시퀀스 다이어그램 | call chain | 관련 유스케이스 ID X |
| W13 컴포넌트 설계서 | 컴포넌트 | 관련 유스케이스 ID X (sample = `UC-USER-01` placeholder, 실 매핑 X) |
| W14 단위 테스트 | test method | 관련 요구사항 ID X |
| W15 영향 분석 | caller chain | 관련 요구사항 ID X |

→ **모든 8 endpoint 영향**. 본 결손이 platform 매듭의 *전제 input layer*.

### 1.4 8 axis 컨펌 (2026-05-24)

| axis | 결정 | D# |
|---|---|---|
| 1 — 요구사항 ID 박힘 source | (A) 사용자 Excel/CSV import (1차) + Phase 2 LLM/JIRA | D168 |
| 2 — 요구사항 ID schema | (A) 사용자 정의 자유 ID (manifest 자산 답습) | D169 |
| 3 — 매핑 방식 | (A) 수동 + LLM 보조 (사용자 박힘 우선, LLM 추천만) | D170 |
| 4 — 매핑 grain | (A) endpoint 단위 1차 + Phase 2 section 단위 | D171 |
| 5 — UI picker | (A) multi-select picker + LLM 추천 chip | D172 |
| 6 — Traceability matrix | (B) inline column 1차 + Phase 2 매트릭스 view | D173 |
| 7 — 요구사항 변경 영향 분석 | Phase 2 부채 (W15 답습 — `/api/dev/requirement-impact`) | D174 |
| 8 — manifest 자산 통합 | 별 sub-매듭 `W_manifest_consistency_design.md` (W6-3 + ID 명명 + archive + 본 매듭 4 부채 묶음) | D175 |

mock html 시각화 박힘 = `W_requirement_traceability_overview_mock.html` (8 axis 시각화 + manifest 통합 그래프).

---

## § 2 D168 — 요구사항 ID 박힘 source (Excel/CSV import)

**박힘**: (A) 사용자 Excel/CSV import 1차.

### 2.1 옵션 비교

| 옵션 | source | 정확도 | 자동화 | 1차 채택 |
|---|---|---|---|---|
| (A) **Excel/CSV import** | 사용자 박힘 | ★★★ (정확) | 수동 (분석가 박힘) | ✅ |
| (B) RFP 직접 LLM 추출 | RFP PDF/문서 | △ (환각 위험) | 자동 | ❌ Phase 2 |
| (C) 외부 시스템 API | JIRA / Redmine / Confluence | ★★ | 자동 (API 연동) | ❌ Phase 2 |
| (D) 수동 박음 (UI form) | 사용자 박힘 | ★★★ | 수동 | △ (보조) |

### 2.2 Excel/CSV 박힌 이유

- **SI 환경 자연** — 요구사항 정의서 = 이미 Excel/CSV 박힌 환경 (RFP 분석 결과). 1차 가장 현실적
- **정확도 ★★★** — 사용자 박힘 = 신뢰 자산
- **분석가 친화** — SI 환경 분석가 = Excel 사용 자연
- **openpyxl vendor 자산 재사용** — § 3.2 D119 박힌 vendor (W10 테이블 sample 첫 검증)

### 2.3 Excel 형식 (1차)

```
| ID                | 설명                              | 도메인  |
|-------------------|-----------------------------------|---------|
| SS_REQ_USER_001   | 사용자 신규 가입 (이메일 unique)  | User    |
| SS_REQ_USER_002   | 사용자 정보 조회                  | User    |
| SS_REQ_ORDER_001  | 주문 생성 (재고 확인)             | Order   |
| SS_REQ_ORDER_002  | 주문 취소 + 환불                  | Order   |
| SS_REQ_PAY_001    | 결제 처리 (카드/뱅크)             | Payment |
```

필수 column = `ID` / `설명`. 선택 = `도메인` / `우선순위` / `상태` 등 (사용자 박힘 보존, 매핑 자유).

### 2.4 import endpoint

```python
# routers/requirement.py
@router.post("/api/requirement/import")
async def import_requirements(file: UploadFile, project_id: str):
    """Excel/CSV 파싱 → manifest 박음."""
    wb = openpyxl.load_workbook(file.file)
    requirements = parse_requirements_sheet(wb)
    validate_unique_ids(requirements)
    save_requirements_manifest(project_id, requirements)
    return {"count": len(requirements), "project_id": project_id}
```

### 2.5 Phase 2 — LLM/JIRA

- (B) RFP LLM 추출 = 운영 환경에서 RFP 문서 자체 박힌 경우 (Phase 2 ai-helper 의 RFP 분석 endpoint 신규)
- (C) JIRA/Redmine API 연동 = 사내 issue tracker 박힌 환경 운영 진입 시

---

## § 3 D169 — 요구사항 ID schema (사용자 정의 자유)

**박힘**: (A) 사용자 정의 자유 ID — ID 명명 부채 manifest 자산 답습.

### 3.1 옵션 비교

| 옵션 | 패턴 | 운영 다양성 | 1차 채택 |
|---|---|---|---|
| (A) **사용자 정의 자유 ID** | `SS_REQ_USER_001` / `PCL-001` / `REQ-USER-CREATE-001` / `PETCLINIC.001` 등 | ★★★ (운영 자연) | ✅ |
| (B) 패턴 강제 | `{PROJECT}_REQ_{DOMAIN}_{SEQ}` 강제 | 강제 부자연 | ❌ |

### 3.2 자유 ID 박힌 이유 (ID 명명 부채 답습)

본 프로젝트 ID 명명 부채 답습 = 운영 환경마다 패턴 다양:
- 정부 SI = `SS_REQ_USER_001` (시스템_REQ_도메인_시퀀스)
- PoC/스타트업 = `PCL-001`
- 읽기 친화 = `REQ-USER-CREATE-001`
- legacy 시스템 = `PETCLINIC.001`

→ 강제 패턴 = 운영 환경 부자연. 자유 ID 답습.

### 3.3 검증 spec

자유 ID 박힘 = manifest 자산 답습:
- ID 중복 박힘 시 error
- ID 형식 검증 X (사용자 책임)
- 보존만 박음 (변환 X)

### 3.4 ID 변경 시 영향

자유 ID 박힌 후 *ID 변경* 시:
- manifest 안 lookup 매핑 = 변경 (manifest 자산 활용)
- 영향 산출물 = 매핑 lookup 으로 자동 정정
- **별 sub-매듭 manifest 통합 design 박힌 후** 자동 propagate

---

## § 4 D170 — 매핑 방식 (수동 + LLM 보조)

**박힘**: (A) 수동 + LLM 보조.

### 4.1 옵션 비교

| 옵션 | 정확도 | 자동화 | 1차 채택 |
|---|---|---|---|
| (A) **수동 + LLM 보조** | 사용자 박힘 우선 + LLM 추천만 | 균형 | ✅ |
| (B) 자동 rule engine | controller method → 요구사항 ID 매핑 룰 | 정확도 ↓ (룰 부정확) | ❌ |
| (C) LLM 추론 only | LLM 박힘 strong | 환각 위험 ↑ | ❌ |

### 4.2 수동 + LLM 보조 spec

```
사용자 산출물 생성 시 (예: W13 컴포넌트 설계서):
  1. 사용자 = UI picker 박힘 (multi-select)
  2. LLM = call chain + entity + name pattern 분석 → 요구사항 ID 추천
  3. 사용자 = LLM 추천 chip 클릭 → input 박힘 (사용자 컨펌)
  4. 산출물 안 "관련 요구사항 ID" column = 사용자 박힘 만 박힘
```

### 4.3 LLM 추천 alg

```python
async def recommend_requirement_ids(
    component: ComponentInfo,
    requirements_manifest: list[Requirement],
) -> list[RequirementRecommendation]:
    """
    LLM 추천 = 컴포넌트 분석 → 매칭 요구사항 ID + 확신도.

    Input:
      - component.name (예: OrderService)
      - component.summary (예: "주문 도메인 비즈니스 로직")
      - component.call_chain (W4 답습)
      - component.entity_refs (W9 답습)

    Output:
      - [(req_id, confidence, rationale), ...]
    """
    prompt = f"""
컴포넌트 {component.name} ({component.summary}) 가 해결하는 요구사항 ID 추천.
요구사항 list:
{format_requirements(requirements_manifest)}

산출물 입력:
  - call chain: {component.call_chain}
  - entity refs: {component.entity_refs}

추천 요구사항 ID 와 확신도 박음 (JSON).
"""
    response = await llm.invoke(prompt)
    return parse_recommendations(response)
```

### 4.4 환각 가드

- LLM 추천 = manifest 안 박힌 ID 만 (`requirements_manifest` 안 박힘 검증)
- 새 ID 박힘 시 = 박힘 X (validate_llm_output 답습 — § 3.6 패턴)
- 사용자 컨펌 X = 산출물 안 박힘 X (LLM 추천 = *추천만*)

---

## § 5 D171 — 매핑 grain (endpoint 단위 1차)

**박힘**: (A) endpoint 단위 1차 + Phase 2 section 단위.

### 5.1 옵션 비교

| 옵션 | grain | 분량 | 1차 채택 |
|---|---|---|---|
| (A) **endpoint 단위** | W13 컴포넌트 단위 / W9 entity 단위 등 (1 endpoint = 1 산출물 = 1+ 요구사항 ID) | 작음 | ✅ 1차 |
| (B) section 단위 | § 3.6 D144 답습 — heading 단위 | 중간 | △ Phase 2 |
| (C) sentence 단위 | LLM sentinel 박음 | 큼 + 환각 | ❌ |

### 5.2 endpoint 단위 spec

| 산출물 | endpoint 단위 매핑 |
|---|---|
| W8 API 명세 | controller method 별 1+ 요구사항 ID |
| W9 ERD | entity 별 1+ 요구사항 ID |
| W10 테이블 정의서 | 테이블 별 1+ 요구사항 ID |
| W11 CRUD 매트릭스 | cell (controller × entity) 별 1+ 요구사항 ID |
| W12 시퀀스 다이어그램 | entry_point 별 1+ 요구사항 ID (유스케이스 답습) |
| W13 컴포넌트 설계서 | 컴포넌트 별 1+ 요구사항 ID |
| W14 단위 테스트 | test method 별 1+ 요구사항 ID |
| W15 영향 분석 | target_method 별 1+ 요구사항 ID |

### 5.3 Phase 2 section grain

§ 3.6 D144 답습 — section 단위 (heading 별 metadata) 박힘 시 가능:
- 1 section = 1+ 요구사항 ID
- sentinel marker 안 박힘 (`<!-- llm:section confidence=med req_ids=SS_REQ_USER_001 -->`)
- chip 옆 요구사항 ID 박힘 (§ 3.6 답습)

---

## § 6 D172 — UI picker (multi-select + LLM 추천)

**박힘**: (A) multi-select picker + LLM 추천 chip.

### 6.1 picker spec (mock html axis 3+5 박힘)

```
┌─────────────────────────────────────────┐
│ 컴포넌트: OrderService (ORD_002)        │
├─────────────────────────────────────────┤
│  관련 요구사항 ID                        │
│  ┌────────────────────────────────────┐ │
│  │ [SS_REQ_ORDER_001 x]               │ │
│  │ [SS_REQ_ORDER_002 x]               │ │
│  └────────────────────────────────────┘ │
│  사용자 박힘 우선 (multi-select)         │
│                                          │
│  ✦ LLM 추천 (call chain 분석 박음):      │
│  ┌────────────────────────────────────┐ │
│  │ [SS_REQ_PAY_001]  [SS_REQ_USER_002]│ │
│  └────────────────────────────────────┘ │
│  클릭 → input 박힘 (사용자 컨펌 후 확정)  │
└─────────────────────────────────────────┘
```

### 6.2 UI spec

```tsx
function RequirementPicker({ componentInfo, onChange }) {
  const requirements = useRequirementsManifest(projectId);
  const recommendations = useLLMRecommendations(componentInfo, requirements);
  const [selected, setSelected] = useState<string[]>([]);

  return (
    <div>
      <RequirementChips
        ids={selected}
        onRemove={(id) => setSelected(selected.filter(s => s !== id))}
      />
      <RequirementDropdown
        options={requirements}
        selected={selected}
        onAdd={(id) => setSelected([...selected, id])}
      />
      <RecommendationChips
        ids={recommendations.map(r => r.id)}
        onConfirm={(id) => setSelected([...selected, id])}
      />
    </div>
  );
}
```

### 6.3 § 3.5 묶음 picker 통합

§ 3.5 D138 박힌 endpoint × format picker = 본 매듭 picker 추가:

```python
class BundleEndpointSelection(BaseModel):
    id: Literal[...]
    format: Literal[...]
    scope: Literal["full", "functional"] = "full"
    target_method_fq_id: str | None = None
    scope_depth: int = 3
    # 본 매듭 추가
    requirement_ids: list[str] = []  # 산출물 안 박힐 요구사항 ID
```

---

## § 7 D173 — Traceability Matrix (inline column 1차)

**박힘**: (B) inline column 1차 + Phase 2 매트릭스 view.

### 7.1 옵션 비교

| 옵션 | UI | 검수자 가치 | 1차 채택 |
|---|---|---|---|
| (A) **inline column 1차** | 산출물 안 "관련 요구사항 ID" column | CBD 양식 답습 | ✅ |
| (B) 매트릭스 view (별 UI 페이지) | 요구사항 × 산출물 N × M view | 누락 detect ★★★ | △ Phase 2 |

### 7.2 inline column spec

각 산출물 (`.docx`/`.xlsx`/`.md`) 안 "관련 요구사항 ID" column 박힘 = CBD 양식 답습.

**W13 컴포넌트 설계서 예시**:

```markdown
## 2. 컴포넌트 목록

| 컴포넌트 ID | 컴포넌트명     | 개요                 | 관련 요구사항 ID                  |
|-------------|----------------|----------------------|-----------------------------------|
| USR_001     | UserController | 사용자 REST API 진입 | SS_REQ_USER_001, SS_REQ_USER_002  |
| USR_002     | UserService    | 사용자 비즈니스      | SS_REQ_USER_001, SS_REQ_USER_002  |
| ORD_002     | OrderService   | 주문 비즈니스        | SS_REQ_ORDER_001, SS_REQ_ORDER_002|
```

**W14 단위 시험 명세 예시** (CBD D11 답습):

```markdown
| 시험 케이스 ID | 대상 method            | 관련 요구사항 ID  |
|----------------|------------------------|-------------------|
| TC_USER_001    | UserService.create     | SS_REQ_USER_001   |
| TC_ORDER_001   | OrderService.placeOrder| SS_REQ_ORDER_001  |
```

### 7.3 Phase 2 매트릭스 view (mock html axis 6 박힘)

```
┌──────────────┬────────────────┬──┬──┬──┬──┬──┬──┬──┐
│ 요구사항 ID  │ 설명           │W8│W9│W10│W11│W12│W13│W14│
├──────────────┼────────────────┼──┼──┼──┼──┼──┼──┼──┤
│ SS_REQ_USER_001 │ 사용자 가입 │ ✓│ ✓│ ✓│ ✓│ ✓│ ✓│ ✓│
│ SS_REQ_USER_002 │ 사용자 조회 │ ✓│ ✓│ ✓│ ✓│ △│ ✓│ ! │
│ ...                            │ ...                  │
└──────────────────────────────────────────────────────┘
  ✓ 박힘 / △ 부분 박힘 (LLM 추천만) / ! 누락 (검수 우선순위 ↑)
```

→ Phase 2 = 별 UI 페이지 (`/traceability`) 박음 + manifest lookup. 1차 = inline column 만.

---

## § 8 D174 — 요구사항 변경 영향 분석 (Phase 2)

**박힘**: Phase 2 부채 — W15 영향 분석 endpoint 답습.

### 8.1 본질

요구사항 ID 변경 (예: SS_REQ_ORDER_002 description 변경) 시:
- manifest lookup → 영향 산출물 set 발견 (W8/W9/W11/W13/W15)
- 재생성 우선순위 큐 박힘
- 기존 archive 버전 = 보존 (§ 3.7 답습), 새 버전 박힘

### 8.2 Phase 2 endpoint

```
POST /api/dev/requirement-impact
{
  "project_id": "petclinic",
  "changed_requirements": ["SS_REQ_ORDER_002"]
}
→ {
    "affected_artifacts": [
      {"endpoint": "api_spec", "components": ["OrderController"]},
      {"endpoint": "erd", "entities": ["Order", "Payment"]},
      ...
    ],
    "regeneration_priority": ["W13", "W12", "W14"]
  }
```

### 8.3 W15 답습

W15 영향 분석 (caller chain BFS) = 본 매듭 답습:
- W15 = code 변경 → caller 영향
- 본 매듭 = requirement 변경 → 산출물 영향

같은 alg (BFS lookup + risk_level 평가) 답습.

### 8.4 1차 미박음 이유

본 매듭 1차 분량 ↓ + manifest 자산 박힘 후 자연 (별 sub-매듭 design 박힌 후).

---

## § 9 D175 — manifest 자산 통합 (별 sub-매듭)

**박힘**: 별 sub-매듭 `W_manifest_consistency_design.md` 박음.

### 9.1 4 부채 묶음

| 부채 | manifest 본질 |
|---|---|
| W6-3 vector DB 정합성 | chunk 자연 키 ↔ point_id |
| ID 명명 규칙 | 컴포넌트 자연 키 ↔ 산출물 ID |
| § 3.7 archive | run_id ↔ version |
| **본 매듭 요구사항 추적** | 자연 키 ↔ requirement_ids |

→ 4 부채 = 같은 alg (manifest pattern + auto-generated seq + diff propagation). 별 매듭 design 가치 ↑.

### 9.2 본 매듭에서 박힘

본 매듭은 *reference 만*:
- `ArtifactManifest.requirement_ids: list[str]` (§ 3.7 manifest 박힘)
- `Requirement.id: str` (사용자 자유 ID)
- `requirements_manifest.json` filesystem 박힘

본 매듭 1차 = 본 매듭 자체 manifest 만 박음. 4 매듭 통합 = 별 sub-매듭 design.

### 9.3 별 sub-매듭 design 시점

§ 3.1 박힌 후 운영 진입 직전 일괄. 4 부채 같은 alg → 1 design 통합 자연.

---

## § 10 schema + URL spec 종합

### 10.1 schema (ai-service)

```python
# ai_helper_ai/schemas/requirement.py
class Requirement(BaseModel):
    id: str  # 사용자 자유 ID (예: SS_REQ_USER_001)
    summary: str
    domain: str | None = None
    priority: str | None = None
    status: str | None = None
    # custom fields (Excel 박힘 보존)
    extras: dict[str, Any] = {}


class RequirementManifest(BaseModel):
    project_id: str
    requirements: list[Requirement]
    imported_at: datetime
    source: Literal["excel", "csv", "manual", "llm", "jira"]
    # cross-reference (별 sub-매듭 박힌 후)
    artifact_mappings: dict[str, list[str]] = {}  # natural_key → req_ids


class RequirementRecommendation(BaseModel):
    """LLM 추천 결과 (사용자 컨펌 전)."""
    requirement_id: str
    confidence: float  # 0.0 ~ 1.0
    rationale: str  # 추천 이유 (max 100자)
```

### 10.2 URL spec

```
POST /api/requirement/import
  Excel/CSV 파일 + project_id → manifest 박음
  Response: {count, project_id}

GET  /api/requirement/list?project_id={p}
  manifest 안 requirements list 박힘

POST /api/requirement/recommend
  컴포넌트/entity info → LLM 추천 list (사용자 컨펌 전)

POST /api/requirement/mapping
  자연 키 (예: ORD_002) → requirement_ids 박음 (수동 저장)

GET  /api/requirement/traceability?project_id={p}
  Phase 2 — 요구사항 × 산출물 매트릭스 view
```

### 10.3 § 3.5 묶음 picker 통합

§ 3.5 D138 picker = `BundleEndpointSelection.requirement_ids: list[str] = []` 추가.

### 10.4 § 3.7 archive manifest 통합

§ 3.7 `ArtifactManifest` = `requirement_ids: list[str] = []` 추가 — 산출물 단위 박힘.

---

## § 11 구현 분량 예상

| 모듈 | 신규/수정 | 분량 |
|---|---|---|
| ai-service `routers/requirement.py` — import/list/recommend/mapping/traceability endpoint | 신규 ~150 | 150 |
| ai-service `services/requirement_service.py` — Excel parser + manifest 박음 | 신규 ~180 | 180 |
| ai-service `services/requirement_recommender.py` — LLM 추천 alg | 신규 ~150 | 150 |
| ai-service `schemas/requirement.py` | 신규 ~80 | 80 |
| 8 endpoint 각자 `requirement_ids` field 추가 + 매핑 layer (`services/spec/*` + `services/dev/*`) | 수정 ~200 | 200 |
| § 3.5 picker / § 3.7 archive manifest 통합 | 수정 ~30 | 30 |
| 단위 테스트 (Excel parser / LLM 추천 / 매핑 / endpoint 회귀) | 신규 ~200 | 200 |
| e2e 테스트 (import → component generation → archive manifest 안 req_ids 박힘) | 신규 ~80 | 80 |
| UI `components/RequirementPicker.tsx` — multi-select + LLM 추천 chip | 신규 ~200 | 200 |
| UI `pages/RequirementImportPage.tsx` — Excel 업로드 + preview | 신규 ~120 | 120 |
| UI `lib/api/requirement.ts` | 신규 ~50 | 50 |
| 8 endpoint UI 측 picker 통합 (모든 산출물 생성 화면) | 수정 ~100 | 100 |
| **합계** | | **~1540 줄** |

§ 3.7 (~1340) 와 비슷한 분량. UI 측 (~470) > ai-service (~990) — picker 본질.

---

## § 12 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| RFP 직접 LLM 추출 endpoint (`/api/requirement/extract-rfp`) | axis 1 D168 | ⭐⭐ (RFP 분석 본격 운영 시) |
| JIRA/Redmine/Confluence API 연동 | axis 1 D168 | ⭐ (사내 issue tracker 환경) |
| section 단위 grain (sentinel marker 안 req_ids 박힘) | axis 4 D171 | ⭐⭐ (§ 3.6 답습 — 검수 chip + req_id chip 통합) |
| Traceability Matrix UI 페이지 (`/traceability`) | axis 6 D173 | ⭐⭐⭐ (외부 감사 친화 ★★★) |
| 요구사항 변경 영향 분석 endpoint | axis 7 D174 | ⭐⭐ (운영 운영 시) |
| `W_manifest_consistency_design.md` 별 sub-매듭 | axis 8 D175 | ⭐⭐⭐ (4 부채 묶음 매듭) |
| LLM 추천 정확도 측정 (precision/recall) | 운영 측정 | ⭐⭐ (운영 corpus 진입 시) |
| 요구사항 우선순위/상태 박힘 운영 (Critical / High / Medium / Low + Draft/Approved 등) | axis 2 D169 | ⭐ (정부 SI 환경 운영 시) |
| 유스케이스 ↔ 요구사항 ID 간접 매핑 (CBD 답습 — D2 화면 ↔ 유스케이스 ↔ 요구사항) | 본 매듭 | ⭐ (유스케이스 endpoint 신규 박힌 후) |
| 누락 detect 자동 alert (매트릭스 ! mark 발견 시) | axis 6 D173 | ⭐⭐ (검수자 친화) |

---

## § 13 평가 metric

| metric | 의미 | 측정 |
|---|---|---|
| Excel parser 정확도 | sample Excel × 변형 → 박힘 row 수 | 단위 테스트 (정상/오타/빈 row) |
| LLM 추천 precision | LLM 추천 ID 중 *사용자 컨펌* 박힌 비율 | 운영 측정 (사용자 클릭 패턴) |
| LLM 추천 recall | 사용자 박힘 ID 중 *LLM 추천* 박힌 비율 | 운영 측정 |
| 매핑 완료율 | 산출물 안 요구사항 ID 박힘 % (Phase 2 매트릭스 ✓ 비율) | manifest 통계 |
| 누락 발견율 | 매트릭스 ! mark 박힌 후 검수자 발견까지 시간 | manual (UI 도입 후) |
| import time | Excel 100 row 박힌 후 manifest 박힘 까지 시간 | 단위 측정 |

---

## § 14 외부 자산 / 참조

- **CBD 가이드** (`docs/eval/templates/CBD SW개발 표준 산출물 관리 가이드.pdf`):
  - page 30 = D2 사용자 인터페이스 설계서 "관련 유스케이스 ID" column
  - page 37 = D3 컴포넌트 설계서 "관련 유스케이스 ID" column
  - page 73 = D8 ERD (시퀀스도 ID 박힘)
  - page 143 = T6 인수시험 시나리오 "관련 요구사항 ID" column
- **§ 3.5 묶음** (`7ef9e5e`) — `BundleEndpointSelection.requirement_ids` 추가 자연
- **§ 3.6 검수** (`52c1273`) — sentinel marker 안 `req_ids` 박힘 (Phase 2 section 단위)
- **§ 3.7 archive** (`f465787`) — `ArtifactManifest.requirement_ids` 추가
- **별 매듭 W_functional_scope** (`7d21cb1`) — scope 시작점 옵션 `target_requirement_id` Phase 2 추가
- **W15 영향 분석** — `/api/dev/requirement-impact` Phase 2 답습 base
- **W6-3 부채 / ID 명명 부채 / § 3.7 archive** — manifest 통합 별 sub-매듭 묶음
- **mock html** `W_requirement_traceability_overview_mock.html` — 8 axis 시각화 + manifest 통합 그래프

---

## § 15 다음 매듭

본 매듭 종료 후 platform 매듭 진행:

| 매듭 | 의존 input | 우선순위 |
|---|---|---|
| § 3.1 8 endpoint view UI 통합 | platform 매듭 6/7 박힌 후 + 본 매듭 picker | ⭐⭐⭐ 마지막 |
| **별 sub-매듭** `W_manifest_consistency_design.md` | 4 부채 묶음 (W6-3 + ID 명명 + archive + 본 매듭) | ⭐⭐ (§ 3.1 박힌 후 운영 진입 직전 일괄) |

본 매듭 박힌 후 platform 매듭 정정 (소폭):
- § 3.7 `ArtifactManifest.requirement_ids` 추가
- § 3.5 `BundleEndpointSelection.requirement_ids` 추가
- § 3.1 UI 통합 안 requirement picker 박음
- 별 매듭 W_functional_scope scope 옵션 추가 (Phase 2)

design 7 sub-section 중 **6 완료, 1 남음** (§ 3.1) + 별 매듭 2 (W_functional_scope + 본 매듭).
