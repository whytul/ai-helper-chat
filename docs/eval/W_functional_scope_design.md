# W9/W10/W11/W13 v2 — 기능별 산출물 scope 1차 design

작성: 2026-05-24
상태: D152~D159 박음 (8 axis). 별 매듭 = platform 매듭 (§ 3.x) 밖.
관련: W9 ERD design (D29~D34) / W10 테이블 (D36~D42) / W11 CRUD (D43~D50) / W13 컴포넌트 (D60~D65) / W12 시퀀스 (D51~D59) / W14 단위 테스트 (D66~D74) / W15 영향 분석 (D75~D83) / § 3.5 묶음 (D136~D143) / § 3.6 검수 UX (D144~D151)

본 문서 = **별 매듭** — platform 매듭 (§ 3.2~§ 3.7) 의 sub-section 아닌 *endpoint v2 functional scope* 분류. 4 endpoint (W9/W10/W11/W13) 의 입력 모델 확장 통합 design.

---

## § 0 Self-check (rule)

1. **본질 axis** — 기능별 산출물 scope. 4 endpoint (W9 ERD / W10 테이블 / W11 CRUD / W13 컴포넌트) 가 1차 *통합 산출물 only* 박힘 — 큰 SI corpus 운영 진입 시 노이즈 ↑. 사용자가 *어떤 기능* 박으면 *그 기능 영향 받은 entity/method* 만 산출물 박힘. W12/W14/W15 의 entry-based 입력 답습.
2. **미커버 axis** — Export 변환 (§ 3.2 박힘), 양식 (§ 3.3), 메타 (§ 3.4), 묶음 (§ 3.5), 검수 UX (§ 3.6), archive·diff·재현 (§ 3.7 다음), UI 통합 (§ 3.1 다음). 본 매듭은 *input scope filter* 만 — 산출물 생성·변환은 기존 자산 wrap.
3. **사용자 가치 단계** — *큰 SI corpus 검수자 친화*. PetClinic 25 file (5 entity) 환경 = 통합 ERD 자연. 실 SI 프로젝트 (수십~수백 entity) = 통합 ERD 노이즈 ↑ → 기능별 fork 가치 큼.
4. **기술 데모 매듭 아님** — 본질 매듭. 본 매듭 결과 = endpoint 입력 schema 확장 + 발견 algorithm util. 4 endpoint 공통 layer 박음 → DRY + 운영 일관.

---

## § 1 본질 / 배경

### 1.1 별 매듭 본질 — 골격 reservation 없음, 사용자 가치 발견

본 매듭은 platform 골격 (`W16_ui_platform_design.md`) 의 reservation slot 없음. W9 ERD sample 검증 단계 (2026-05-24) 에서 사용자 발견:

> "ERD 의 경우 테이블의 시작점을 모를텐데 기능별로 요청하면 기능에 해당하는 테이블의 ERD 관계도를 보여주는 건가?"

= 운영 가치 검증 단계의 *본질 발견* — platform 매듭 (산출물 *어떻게* 박음) 과 다른 axis = 산출물 *무엇* 박음 (scope filter).

추가로 발견 = 본 axis = *ERD 만 해당 X, 4 endpoint 공통*:

> "이건 erd만 해당 하지 않을거라 생각한다. 시퀀스다이어그램, 컴포넌트 설계서도 해당된다."

→ W9 + W12 + W13 + W11 + W10 = 5 endpoint 영향 axis. 단 **W12 시퀀스는 이미 `entry_points: list[str]` 박힘** (D52) — 기능별 입력 자연 박힘. → 본 매듭 적용 = **W9/W10/W11/W13 = 4 endpoint** (통합 only).

### 1.2 4 endpoint 현황 매트릭스

| endpoint | 현재 입력 (1차) | scope | 기능별 박힘? | 본 매듭 v2 영향 |
|---|---|---|---|---|
| W9 ERD | `java_sources: list[str]` | 통합 (전체 JPA entity) | ✗ | ✅ functional scope axis |
| W10 테이블 | `java_sources: list[str]` | 통합 (전체 table) | ✗ | ✅ |
| W11 CRUD | `java_sources: list[str]` | 통합 (전체 entity × controller) | ✗ | ✅ |
| W13 컴포넌트 | `java_sources: list[str]` | 통합 (전체 domain × layer) | ✗ | ✅ |
| W12 시퀀스 | + `entry_points: list[str]` | entry 별 1 diagram (D52) | ✓ | (영향 X) |
| W14 단위 테스트 | `target_method_fq_id` + java | target 1개 (D66~D67) | ✓ | (참조 input — schema 답습) |
| W15 영향 분석 | `target_method_fq_id` + java | target 1개 (D75~D83) | ✓ | (참조 input — schema 답습) |

### 1.3 본 매듭 본질 = *입력 scope filter*

본 매듭은 *산출물 생성 자체* 박지 않음. W9~W13 의 기존 생성 layer = 그대로. **입력 *filter layer* 신규 박음**:

```
사용자 → POST /api/spec/{erd|table|crud-matrix|component}?scope=functional
       body = FunctionalScopeRequest {
         target_method_fq_id: "com.example.order.OrderController.create",
         java_sources: [...],
         scope_depth: 3
       }
  ↓
filter layer (본 매듭 신규):
  1. backend /api/analyze/call-graph (W4 자산) — target method N hop callees
  2. method_fqns set → JPA repository / MyBatis mapper 식별 (W5 자산)
  3. repository → entity 매핑
  ↓
filtered entity/method set
  ↓
기존 W9~W13 생성 layer (자산 그대로) — entity set 으로 EntityAnalysis filter
  ↓
산출물 (ERD/테이블/CRUD/컴포넌트) — entity set 만 박힘
```

### 1.4 8 axis 컨펌 (2026-05-24)

| axis | 결정 | D# |
|---|---|---|
| 1 — 기능 시작점 정의 | (A) endpoint method FQN (controller.method) | D152 |
| 2 — input model 통일 vs 자연 | (A) **통일** 공통 schema `FunctionalScopeRequest` | D153 |
| 3 — entity/method 발견 algorithm | 기존 자산 wrap (W4 + W5 + JPA repo 매핑) | D154 |
| 4 — scope depth | (B) N hop (default=3, W14/W15 일관, le=10) | D155 |
| 5 — 통합 vs 기능별 hybrid | (A) hybrid — `?scope=full\|functional` query | D156 |
| 6 — 산출물 단위 (entry list 박힌 시) | (A) entry 별 분리 (W12 답습) + 통합 markdown anchor ToC | D157 |
| 7 — 여러 entry 동시 처리 | (A) 직렬 1차 (gather Phase 2) | D158 |
| 8 — W14/W15 input 답습 | (A) `target_method_fq_id` 통일 (axis 1+2 일관) | D159 |

---

## § 2 D152 — 기능 시작점 정의 (endpoint method FQN)

**박힘**: (A) endpoint method FQN — `controller.method` 박힘.

### 2.1 옵션 비교

| 옵션 | 시작점 표현 | 사용자 학습 | endpoint 별 자연성 |
|---|---|---|---|
| (A) **endpoint method FQN** | `com.example.order.OrderController.create` | W14/W15 답습 — 사용자 일관 | ★ controller = 기능 진입점 자연 |
| (B) domain prefix | `com.example.order` | 짧음 | △ W13 자연, W9 약함 |
| (C) entity FQN | `com.example.order.Order` | 짧음 | △ W9 자연, W11 약함 (controller 시작) |
| (D) 사용자 정의 그룹 | `{"name": "order", "entities": [...], "methods": [...]}` | 학습 비용 ↑ | ◯ 유연 (Phase 2 가치) |

### 2.2 (A) 박힌 이유

- **W14/W15 답습** — 본 프로젝트의 기능 시작점 표현 일관
- **controller method = 기능 진입점 자연** — SI 산출물 검수자 멘탈 모델 ("이 API 가 사용하는 ...")
- **운영 시나리오**:
  ```
  사용자 "주문 생성 기능의 ERD 보여줘"
  → target_method_fq_id = "com.example.order.OrderController.create"
  → 자동: OrderController.create → OrderService.save → OrderRepo.save (Order)
          → PaymentService → PaymentRepo (Payment) → UserRepo (User)
  → entity set = {Order, Payment, User}
  → ERD = 3 entity sub-graph
  ```

### 2.3 Phase 2 부채

(B)/(C)/(D) 옵션 = Phase 2 — 운영 가치 검증 후. (D) 사용자 정의 그룹 = 도메인 지식 박힌 사용자 친화 (검수자 정의 박는 패턴).

---

## § 3 D153 — input model 통일 (FunctionalScopeRequest)

**박힘**: (A) 통일 공통 schema.

### 3.1 schema spec

```python
class FunctionalScopeRequest(BaseModel):
    """W9/W10/W11/W13 의 v2 입력 schema — W14/W15 의 target_method_fq_id 답습."""
    target_method_fq_id: str = Field(
        ...,
        description="기능 시작점 (예: com.example.order.OrderController.create)",
        examples=["com.example.order.OrderController.create"],
    )
    java_sources: list[str] = Field(..., min_length=1)
    scope_depth: int = Field(default=3, ge=1, le=10)
```

### 3.2 4 endpoint 공통 활용

```python
# ai_helper_ai/services/spec/erd_spec.py
async def generate_erd(req: SpecErdRequest | FunctionalScopeRequest, scope: Literal["full", "functional"]):
    if scope == "functional":
        assert isinstance(req, FunctionalScopeRequest)
        entity_set = await discover_entities(req)  # § 4 D154 algorithm
        filter_entities = lambda all: [e for e in all if e.fqn in entity_set]
    else:
        filter_entities = lambda all: all  # 1차 통합

    entities = await _call_backend_entities(req.java_sources)
    entities = filter_entities(entities)
    # 기존 W9 생성 layer 그대로
    ...
```

### 3.3 (B) endpoint 별 자연 옵션 폐기 이유

endpoint 별 자체 schema 박으면 사용자 학습 비용 ↑. W11 CRUD = controller 시작 자연, W9 ERD = entity 시작 자연 → schema 달라짐. 단 *기능 시작점 본질* = "이 기능부터 영향 받은 자산" = controller method FQN 으로 통일 가능 (axis 1 = (A)).

---

## § 4 D154 — entity/method 발견 algorithm

**박힘**: 기존 자산 wrap — W4 call_edges + W5 MyBatis + JPA repository 매핑.

### 4.1 algorithm 5 step

```python
async def discover_entities(req: FunctionalScopeRequest) -> EntitySet:
    """target method 부터 BFS traverse → JPA/MyBatis 통한 entity 발견."""

    # step 1 — W4 call_edges (multi-file resolve)
    call_graph = await backend_client.analyze_call_graph(req.java_sources)
    method_set = bfs_callees(
        call_graph, start=req.target_method_fq_id, max_depth=req.scope_depth
    )

    # step 2 — W3 type info (interface vs class)
    type_info = await backend_client.analyze_file(req.java_sources)  # 또는 cache

    # step 3 — JPA Repository 식별
    jpa_entities = set()
    for method_fqn in method_set:
        owner_class = method_fqn.rsplit(".", 1)[0]
        if is_jpa_repository(owner_class, type_info):  # extends JpaRepository<T>
            entity_type = extract_generic_param(owner_class, type_info)
            jpa_entities.add(entity_type)

    # step 4 — MyBatis SQL 통한 table refs
    mybatis_tables = set()
    for method_fqn in method_set:
        owner_class = method_fqn.rsplit(".", 1)[0]
        if is_mybatis_mapper(owner_class, type_info):  # @Mapper annotation
            mapper_method = method_fqn.rsplit(".", 1)[1]
            mybatis_analysis = await backend_client.analyze_mybatis(
                req.java_sources, xml_sources=...
            )
            stmt = find_statement(mybatis_analysis, owner_class, mapper_method)
            if stmt and stmt.sql_analysis:
                mybatis_tables.update(stmt.sql_analysis.affected_tables)

    # step 5 — table → entity 매핑 (JPA @Table(name=...))
    all_entities = await backend_client.analyze_entities(req.java_sources)
    table_to_entity = {e.table_name: e.fqn for e in all_entities}
    mybatis_entities = {
        table_to_entity[t] for t in mybatis_tables if t in table_to_entity
    }

    return EntitySet(
        method_set=method_set,
        entity_set=jpa_entities | mybatis_entities,
        unresolved_tables=mybatis_tables - set(table_to_entity.keys()),
    )
```

### 4.2 알고리즘 정확도

- **JPA Repository** = 정확 ★★★ (interface generic + annotation)
- **MyBatis Mapper** = 정확 ★★ (namespace + SQL affected_tables, jsqlparser 한계 = dynamic SQL 일부 약함)
- **table → entity** = 정확 ★★★ (`@Table(name=...)` 직접 매핑)
- **unresolved tables** = MyBatis 의 dynamic SQL 또는 JPA `@Table` 없는 entity → `EntitySet.unresolved_tables` 노출 (검수자 인지)

### 4.3 자산 재사용 매트릭스

| step | 자산 | 신규 코드 |
|---|---|---|
| step 1 | backend `/api/analyze/call-graph` (W4) | bfs_callees util |
| step 2 | backend `/api/analyze/file` (W3) | wrapper |
| step 3 | type_info 의 interface extends 추출 | is_jpa_repository + extract_generic_param |
| step 4 | backend `/api/analyze/mybatis` (W5 SqlAnalyzer) | wrapper |
| step 5 | backend `/api/analyze/entities` (W9) | table_to_entity 매핑 |
| 합산 | ai-service 신규 ~250 줄 | discover_entities + util |

---

## § 5 D155 — scope depth (N hop default 3)

**박힘**: (B) N hop 사용자 박음 (default=3, ge=1 le=10).

### 5.1 옵션 비교

| 옵션 | depth | 가치 |
|---|---|---|
| (A) single (1 hop) | target method 직접 callees 만 | 너무 좁음 — service layer 안 거치면 entity 없음 |
| (B) **N hop (default=3)** | target → service → repo → entity | W14/W15 default 일관, 운영 자연 |
| (C) 전체 영향 (∞) | 무한 traverse | 노이즈 ↑ — cycle 위험, large corpus 폭발 |

### 5.2 default=3 박힌 이유

운영 시나리오:
- depth 1: controller 자체 (callees 0) → method_set = {target} → entity 0
- depth 2: controller → service → method_set = {target, ServiceImpl.save} → entity 0 (repo 안 거침)
- **depth 3: controller → service → repository → method_set = {target, ServiceImpl.save, OrderRepo.save} → JPA entity 발견** ★
- depth 4: + transitive (UserService 가 OrderService 호출) → entity 풀세트

→ depth 3 = SI 표준 controller→service→repo 패턴 자연 매핑.

### 5.3 cycle + 안전선

- `visited: set[str]` 박음 (W12 D53 답습 — cycle 차단)
- `max_depth=10` 상한 — 운영 비용 폭발 가드 (call_graph 깊이 ↑)

---

## § 6 D156 — 통합 vs 기능별 hybrid (?scope= query)

**박힘**: (A) hybrid — `?scope=full|functional` query.

### 6.1 옵션 비교

| 옵션 | URL | backward compat |
|---|---|---|
| (A) **hybrid query** | `POST /api/spec/erd?scope=full\|functional` (default=full) | ✓ 기존 호출자 영향 0 |
| (B) 기능별 only fork | `POST /api/spec/erd/v2` 별 endpoint | ✓ 단 URL 분산 |
| (C) 기능별 only 강제 | `POST /api/spec/erd` 만 (기능별 only) | ✗ breaking, 1차 통합 잃음 |

### 6.2 (A) 박힌 이유

- **backward compat** = 1차 통합 (D32 박힘) 그대로 호출 가능, 기존 사용자 영향 0
- **사용자 friction ↓** = 같은 URL 의 옵션 query
- **W4 D3-c hybrid 답습** (multi-file resolve 도입 시 query 옵션 박힘 패턴)

### 6.3 URL spec

| URL | body | 1차 박힘 |
|---|---|---|
| `POST /api/spec/erd` (default scope=full) | `SpecErdRequest` (기존) | ✓ |
| `POST /api/spec/erd?scope=functional` | `FunctionalScopeRequest` (v2) | ✓ 본 매듭 |
| `POST /api/spec/table?scope=full\|functional` | 동일 패턴 | ✓ |
| `POST /api/spec/crud-matrix?scope=full\|functional` | 동일 패턴 | ✓ |
| `POST /api/spec/component?scope=full\|functional` | 동일 패턴 | ✓ |

### 6.4 § 3.5 묶음 매듭과 정합

§ 3.5 D138 박힌 endpoint × format picker = `BundleEndpointSelection{id, format}`. 본 매듭 도입 시 picker 확장:

```python
class BundleEndpointSelection(BaseModel):
    id: Literal["api_spec", "erd", "table", ...]
    format: Literal["md", "docx", "xlsx", "ppt"]
    scope: Literal["full", "functional"] = "full"  # § 3.5 묶음 + 본 매듭 정합
    target_method_fq_id: str | None = None  # scope="functional" 시 필수
    scope_depth: int = 3
```

UI 측 picker (axis3_picker_mock.html 답습) = endpoint 별 scope radio 추가. § 3.5 묶음 매듭 v2 부채.

---

## § 7 D157 — 산출물 단위 (entry 별 분리 vs 통합)

**박힘**: (A) entry 별 분리 (W12 답습) + 통합 markdown anchor ToC.

### 7.1 옵션 비교

| 옵션 | 동작 | endpoint 별 자연성 |
|---|---|---|
| (A) **entry 별 분리** (W12 답습) | 1 entry = 1 산출물 + 통합 markdown anchor ToC | W12 답습 |
| (B) 통합 산출물 (entry set 전체 통합) | 모든 entry 의 영향 자산 합쳐 1 산출물 | W11/W13 매트릭스 본질 자연 |
| (C) 동적 선택 (사용자 박음) | request flag `unified: bool` | 유연 Phase 2 |

### 7.2 endpoint 별 자연 grain (1차 design 안)

```python
# 1차 결정 = entry list 입력 시 (B) 통합 산출물 자연 — 4 endpoint 모두
# entry 1개 입력 = (A)/(B) 동일 결과
# entry 여러 개 입력 = (B) 통합 1 산출물 (매트릭스/ERD 본질 답습)

# 1차 entry list 미지원 — single entry 만 (D158 직렬 1차 답습)
# entry list 박힘 = Phase 2
```

→ 1차 = single entry only, entry list 박힘 시 → Phase 2 = (B) 통합 산출물 자연 (W11/W13 매트릭스 본질 일관).

### 7.3 D157 결정 정정

박힘 권장 = (A) entry 별 분리 = W12 시퀀스 본질 답습. 단 *본 매듭 1차 = single entry only* → axis 6 적용 시점 = Phase 2 entry list 도입 시. 본 매듭 1차 박힘 = (B) 통합 single 결과.

→ **D157 1차 박힘 정정**: single entry only. entry list 도입 시 (Phase 2) — 매트릭스 본질 endpoint (W11/W13) = (B) 통합 산출물 + diagram 본질 endpoint (W12 답습) = (A) entry 별 분리.

본 매듭 = single entry 가정 = (A)/(B) 동일 결과 → 1차 결정 박을 필요 없음.

---

## § 8 D158 — 여러 entry 동시 처리

**박힘**: (A) 직렬 1차 — 단, **1차 = single entry only** (entry list 미지원).

### 8.1 옵션 비교

| 옵션 | 동작 | 분량 |
|---|---|---|
| (A) **직렬 1차** | single entry only (1차) | + ~0 (single 가정) |
| (B) entry list + gather | list[entry] + asyncio.gather | + ~150 |
| (C) entry list + SSE progressive | § 3.5 D137 답습 | + ~400 (SSE wiring) |

### 8.2 1차 single entry only

1차 = single `target_method_fq_id: str` 박음. entry list 박힘 = Phase 2 부채:
- (B) gather = Ollama `num_parallel=1` 제약 (W17 부채 e) → 운영 setup 박힌 후
- (C) SSE progressive = § 3.5 묶음 매듭 v2 부채

본 매듭 1차 분량 ↓ + § 3.5 묶음 매듭 답습 자연.

---

## § 9 D159 — W14/W15 input 답습 (target_method_fq_id 통일)

**박힘**: (A) `target_method_fq_id` 통일.

### 9.1 4 endpoint v2 + W14/W15 일관

| endpoint | input field |
|---|---|
| W9 ERD v2 (?scope=functional) | `target_method_fq_id` ★ |
| W10 테이블 v2 | `target_method_fq_id` ★ |
| W11 CRUD v2 | `target_method_fq_id` ★ |
| W13 컴포넌트 v2 | `target_method_fq_id` ★ |
| W14 단위 테스트 (기존) | `target_method_fq_id` |
| W15 영향 분석 (기존) | `target_method_fq_id` |

= 6 endpoint 통일 input. 사용자 학습 비용 ↓.

### 9.2 schema 재사용

`FunctionalScopeRequest` = W14/W15 의 base schema 확장 가능 (W14 = `target_method_fq_id` + `java_sources`, W15 = + `max_depth`). 본 매듭 schema = 사실상 W14/W15 schema super-set.

```python
class FunctionalScopeRequest(BaseModel):
    target_method_fq_id: str  # W14/W15 동일
    java_sources: list[str]   # W14/W15 동일
    scope_depth: int = 3      # W15 max_depth 와 동일

# 향후 통합 base class 박을 가치 ↑ (DRY)
class TargetMethodRequest(BaseModel):
    target_method_fq_id: str
    java_sources: list[str]

class FunctionalScopeRequest(TargetMethodRequest):
    scope_depth: int = 3

class TestGenRequest(TargetMethodRequest): ...
class ImpactAnalysisRequest(TargetMethodRequest):
    max_depth: int = 3
```

---

## § 10 schema + URL spec 종합

### 10.1 schema (ai-service)

```python
# ai_helper_ai/schemas/functional_scope.py
class FunctionalScopeRequest(BaseModel):
    target_method_fq_id: str = Field(...)
    java_sources: list[str] = Field(..., min_length=1)
    scope_depth: int = Field(default=3, ge=1, le=10)

class EntitySet(BaseModel):
    """discover_entities 결과."""
    method_set: list[str]  # BFS traverse 결과 method FQN list
    entity_set: list[str]  # 발견 entity FQN list
    unresolved_tables: list[str]  # MyBatis dynamic SQL 등 미해결 table
    discovered_via: dict[str, Literal["jpa", "mybatis"]]  # entity → 발견 출처
```

### 10.2 URL spec (4 endpoint v2)

```
POST /api/spec/erd?scope=functional
POST /api/spec/table?scope=functional
POST /api/spec/crud-matrix?scope=functional
POST /api/spec/component?scope=functional
```

body = `FunctionalScopeRequest`. `?scope=full` (default) = 기존 `SpecXxxRequest` 호환.

### 10.3 응답 schema 확장

기존 응답 + `functional_scope` 메타 추가:

```python
class SpecErdResponse(BaseModel):
    markdown: str
    entities: list[EntityAnalysis]
    generation_metadata: GenerationMetadata
    # ↓ scope=functional 시 박힘
    functional_scope: FunctionalScopeMetadata | None = None

class FunctionalScopeMetadata(BaseModel):
    target_method_fq_id: str
    scope_depth: int
    entity_set: list[str]
    method_set: list[str]
    unresolved_tables: list[str]
    discovered_via: dict[str, str]
```

검수자가 응답 안 `functional_scope` 보고 *어떤 entity 가 발견됐는지* 인지. unresolved_tables 박힘 = 검수 우선순위 신호 (§ 3.6 검수 UX 답습).

---

## § 11 구현 분량 예상

| 모듈 | 신규/수정 | 분량 |
|---|---|---|
| ai-service `schemas/functional_scope.py` — FunctionalScopeRequest / EntitySet / FunctionalScopeMetadata | 신규 ~50 | 50 |
| ai-service `services/functional_scope.py` — discover_entities (5 step algorithm) | 신규 ~250 | 250 |
| ai-service `services/spec/erd_spec.py` — `?scope=functional` 분기 + filter | 수정 ~60 | 60 |
| ai-service `services/spec/table_spec.py` — 동일 패턴 | 수정 ~60 | 60 |
| ai-service `services/spec/crud_matrix_spec.py` — 동일 패턴 | 수정 ~60 | 60 |
| ai-service `services/spec/component_spec.py` — 동일 패턴 | 수정 ~60 | 60 |
| ai-service `routers/spec.py` — 4 endpoint `?scope=` query parameter | 수정 ~40 | 40 |
| backend repository / mapper 식별 helper (필요 시) — type info 의 interface extends 추출 | 수정 ~50 | 50 |
| 단위 테스트 (discover_entities 5 step / 4 endpoint v2 동작) | 신규 ~250 | 250 |
| e2e 테스트 (functional scope 통합 — sample corpus 활용) | 신규 ~100 | 100 |
| UI 측 — endpoint 별 scope radio (`full` / `functional`) + entry picker | 신규 ~150 | 150 |
| § 3.5 묶음 picker 확장 (BundleEndpointSelection 의 scope/entry field) | 수정 ~50 | 50 |
| **합계** | | **~1180 줄** |

§ 3.6 (~1090 줄) / § 3.5 (~1070 줄) 와 비슷한 분량.

---

## § 12 Phase 2 부채

| 부채 | 출처 | 우선순위 |
|---|---|---|
| entry list 입력 (현 single only) + entry 별 분리 산출물 (W12 답습) | D157 / D158 | ⭐⭐ (운영 가치 검증 후) |
| `asyncio.gather` entry 동시 처리 + SSE progressive | D158 | ⭐ (Ollama NUM_PARALLEL 박힌 후) |
| (B) domain prefix 시작점 / (C) entity FQN / (D) 사용자 정의 그룹 | D152 | ⭐⭐ (검수자 도메인 지식 친화) |
| MyBatis dynamic SQL 의 unresolved_tables 자동 보강 (LLM fallback?) | D154 | ⭐ (정확도 ↑) |
| 다국적/legacy `@Table(name=...)` 없는 entity 의 default naming convention 식별 | D154 | ⭐ (운영 corpus 진입 시) |
| W11 CRUD 의 *역방향* discovery — entity 시작점 → 사용 controller methods 발견 | D152 | ⭐⭐ (검수자 mental model — "이 entity 가 사용되는 곳") |
| § 3.5 묶음 picker UI 의 functional scope picker (entry method + depth picker) | D156 | ⭐⭐ (UI 통합) |
| § 3.7 D86 archive 의 scope 메타 박음 (`scope=full|functional` + target_method_fq_id) | D156 | ⭐⭐ (versioning 일관) |
| W14/W15 의 `TargetMethodRequest` base class 추출 (DRY refactor) | D159 | ⭐ (cosmetic) |

---

## § 13 평가 metric

| metric | 의미 | 측정 |
|---|---|---|
| discover_entities 정확도 | sample corpus 의 expected entity vs actual entity 매칭률 | 단위 테스트 (PetClinic sample) |
| unresolved_tables 빈도 | MyBatis dynamic SQL 등 미해결 table 비율 | 운영 corpus (Phase 7) |
| functional scope 응답 시간 | discover_entities + 기존 W9~W13 layer 누적 | sample 측정 |
| scope=full vs scope=functional 검수자 가치 비교 | 같은 corpus 의 통합 ERD vs 기능별 ERD 검수 TTC | manual sample (검수자 1명 × 시나리오 5) |
| backward compat | 기존 호출자 (`?scope=full`) 응답 동일성 | 회귀 테스트 |

---

## § 14 외부 자산 / 참조

- **W4 call-graph 자산** (`feat/w4-multifile-callgraph`) — backend `/api/analyze/call-graph` multi-file resolve. BFS traverse 토대
- **W5 MyBatis 자산** (`feat/w5-mybatis-analyzer`) — backend `/api/analyze/mybatis` namespace + SQL affected_tables
- **W3 file 자산** — backend `/api/analyze/file` (`JavaSourceAnalysis`) interface extends 정보
- **W9 entities 자산** — backend `/api/analyze/entities` (`EntityAnalysis`) table_name 매핑
- **W14/W15 target_method_fq_id 패턴** — 본 매듭 schema 답습 base
- **W12 entry_points 패턴** — entry list 미래 박힘 시 (Phase 2 부채) 답습
- **§ 3.5 묶음 매듭** (`7ef9e5e`) — BundleEndpointSelection 의 scope 확장 input
- **§ 3.7 D86 매듭 (다음)** — archive 메타 의 scope 박힘

---

## § 15 다음 매듭

본 매듭 종료 후 platform 매듭 진행 — 5/7 sub-section 박힘 그대로, 본 매듭 = platform 외 별 분류.

| 매듭 | 의존 input | 우선순위 |
|---|---|---|
| § 3.7 D86 버전 관리 | § 3.5 의 `run_id` + filesystem 자산 + § 3.6 의 confidence_summary + **본 매듭의 scope 메타** → archive | ⭐⭐⭐ 다음 |
| § 3.1 8 endpoint view UI 통합 | § 3.2~§ 3.7 모든 매듭 박힌 후 + 본 매듭의 scope picker | ⭐ (마지막) |

**본 매듭 구현 = 1차 design 박힌 후 별 매듭 진행** — § 3.7 D86 + § 3.1 platform 매듭 마무리 후 일괄.
