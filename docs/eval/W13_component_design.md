# W13 — 컴포넌트 설계서 디자인 결정

작성: 2026-05-14
상태: 사전 디자인, 구현 진입 직전
관련: memory D60~D65, `src/ai_helper_ai/{routers,services,schemas}/component*` + W3/W4/W5 정형 truth 누적 자산

## 1. 배경 / 본질 — Phase 5 종료점

가이드 W13: "**컴포넌트 설계서**". Phase 5 마지막 — 시스템 책임 + 의존성 시각화 (정적 구조).

### 마일스톤 비교 — Phase 4/5 전체

| 마일스톤 | 본질 | 매트릭스 축 | 정형 truth | LLM 영역 | Mermaid |
|---|---|---|---|---|---|
| W8 | 정적 구조 | (1축) controllers | annotations | description | ❌ |
| W9 | 정적 구조 | (1축) entities | @Entity + relations | description | erDiagram |
| W10 | 정적 구조 | (1축) tables/columns | JPA 정형 | description | ❌ |
| W11 | 정적 매핑 | **entity × CRUD** | (없음) | 매핑 자체 | ❌ |
| W12 | 동적 흐름 | (시간축) entry → chain | W4 call_edges | message label | sequenceDiagram |
| **W13** | **정적 구조** | **domain × layer** | **W3 package + W4 call_edges + W5 annotations** | **component description** | **graph LR/TD** |

### W13 = Phase 5 매트릭스 패턴 일관

W11 (entity × CRUD) 와 W13 (domain × layer) 는 같은 매트릭스 본질 — Phase 5 안에서 시너지.

### 누적 자산 풀 활용

W13 가 Phase 5 마지막인 이유 = 누적 자산 3개 활용:

| 축 | 자산 | 정형 truth 영역 |
|---|---|---|
| **domain** (가로) | W3 JavaSourceAnalysis 의 package | package prefix 휴리스틱 |
| **layer** (세로) | W5 ControllerApi/JpaEntity annotations | @RestController/@Entity/... + suffix fallback |
| **dependency** (화살표) | W4 call_edges (multi-file resolve) | method-level → component-level aggregation |

(a) package only / (b) layer only / (c) domain 만 — 셋 중 하나 자산만 활용. (d) 하이브리드는 셋 다 활용 → Phase 5 마지막 매듭의 의미.

## 2. D60 컴포넌트 단위 — (d) 하이브리드 (domain × layer)

**결정: 노드 = `{domain}.{layer}` 매트릭스. 시스템 책임 + 비즈니스 도메인 동시 표현.**

### 분기 분석

| | 시스템 구조 표현력 | 자산 활용 | 결정성 |
|---|---|---|---|
| (a) package | 약 — 너무 거친 단위 | W3 만 | 100% |
| (b) layer | 약 — 모든 시스템 동일 4개 | W5 만 | 100% |
| (c) domain | 강 — 비즈니스 의미 ✓ | LLM 추론 | 약 |
| **(d) 하이브리드** | **강 — 책임 + 도메인** | **W3+W4+W5 셋 다** | **80% (휴리스틱)** |

### D60-a: Domain 추출 휴리스틱

```python
def extract_domain(fq_id: str) -> str:
    """com.example.{domain}.* → {domain}. 1차 hardcoded prefix.

    Phase 2 부채: 운영 시 다양한 package prefix (TLD 기반 자동 추출 등).
    """
    parts = fq_id.split(".")
    if len(parts) >= 4 and parts[0] == "com" and parts[1] == "example":
        return parts[2]
    if len(parts) >= 2:
        return parts[1]  # fallback: 2번째 segment
    return "unknown"
```

w7+w9 corpus 검증 (5 domain 컨벤션 일관):

| package | domain |
|---|---|
| `com.example.user.*` | user |
| `com.example.order.*` | order |
| `com.example.cart.*` | cart |
| `com.example.product.*` | product |
| `com.example.payment.*` | payment |
| `com.example.notification.*` | notification |

### D60-b: Layer 추출 (annotation + suffix 휴리스틱)

```python
def extract_layer(class_info: ClassInfo) -> str:
    """Annotation 우선, 없으면 클래스명 suffix.

    W5 정형 truth (@Controller/@Service/...) 가 1차. 단 w7 corpus 의
    UserService/UserRepository 등은 annotation 없으므로 suffix fallback.
    """
    # 1. Annotation 정형 truth
    if class_info.has_annotation("@RestController", "@Controller"):
        return "Controller"
    if class_info.has_annotation("@Service"):
        return "Service"
    if class_info.has_annotation("@Repository", "@Mapper"):
        return "Repository"
    if class_info.has_annotation("@Entity"):
        return "Entity"

    # 2. 클래스명 suffix fallback
    name = class_info.name
    if name.endswith("Controller"):
        return "Controller"
    if name.endswith("Service") or name.endswith("ServiceImpl"):
        return "Service"
    if name.endswith("Repository") or name.endswith("Mapper") or name.endswith("Dao"):
        return "Repository"

    # 3. Interface + Spring Data 관용
    if class_info.is_interface:
        return "Repository"

    return "Other"  # Validator/Dto/Util 등
```

### D60-c: 노드 ID 생성

```
{domain}.{layer}
  ├─ User.Controller, User.Service, User.Repository, User.Entity
  ├─ Order.Controller, Order.Service, Order.Repository, Order.Entity
  ├─ Cart.Entity (Cart 는 entity 만 — 빈 row 의도적)
  ├─ Product.Entity
  ├─ Payment.Entity
  ├─ Notification.Service (EmailService → notification 도메인)
  └─ ...
```

20개 미만 노드 (5 domain × 4 layer 안) — Mermaid 시각화 안전선.

### D60-d: 빈 셀 처리 — W11 패턴 일관

```
        Controller  Service  Repository  Entity
User    ✓           ✓        ✓           ✓
Order   ✓           ✓        ✓           ✓
Cart    ∅           ∅        ∅           ✓    ← entity 만
Product ∅           ∅        ∅           ✓    ← entity 만
Payment ∅           ∅        ∅           ✓    ← entity 만
Notification ∅      ✓        ∅           ∅    ← EmailService 만
```

W11 의 "빈 row 의도적 유지" 정신 그대로 — 빈 셀은 컴포넌트 그래프에 노드 미생성 (false positive 검증용).

## 3. D61 의존성 추출 — call_edges aggregation

**결정: method-level call_edges → component-level dependency edge aggregation.**

### Aggregation rule

```python
def aggregate_to_component_edges(call_edges: list[CallEdge]) -> list[DependencyEdge]:
    """각 method 호출 → (from_component, to_component) 매핑. 동일 컴포넌트 쌍 중복 제거.

    예: UserController.signUp → UserService.createUser (method edge)
        → ("User.Controller", "User.Service") (component edge)

    cross-domain 자동 추출:
        OrderService.placeOrder → UserService.findByEmail
        → ("Order.Service", "User.Service") (cross-domain dependency)
    """
    seen: set[tuple[str, str]] = set()
    edges = []
    for ce in call_edges:
        if not ce.resolved:
            continue  # unresolved (외부 dependency) 무시
        from_comp = (extract_domain(ce.caller_fq_id), extract_layer_from_fq(ce.caller_fq_id))
        to_comp = (extract_domain(ce.callee_fq_id), extract_layer_from_fq(ce.callee_fq_id))
        if from_comp == to_comp:
            continue  # self-edge (같은 컴포넌트 내부 호출) 무시
        key = (f"{from_comp[0]}.{from_comp[1]}", f"{to_comp[0]}.{to_comp[1]}")
        if key not in seen:
            seen.add(key)
            edges.append(DependencyEdge(from_component=key[0], to_component=key[1]))
    return edges
```

### 자기 의존 제외 (self-edge)

Controller → Service / Service → Repository 같은 layer 간 자연 의존만 박음. 같은 컴포넌트 내부 호출 (`UserService` 가 `UserService.helper` 호출) 은 매트릭스 노이즈라 제외.

### Unresolved edge 처리

`resolved=False` (외부 dependency, W4 hint `?.X.method`) 는 컴포넌트 추출 불가 → 무시.

### Layer 추출 from fqId

`extract_layer` 가 ClassInfo (annotation) 필요 — 단 fqId 만 가지고 layer 추출 시 suffix 휴리스틱 fallback:

```python
def extract_layer_from_fq(fq_id: str) -> str:
    """fqId 의 type segment 만으로 layer 추측 (annotation 정보 없음). suffix only."""
    parts = fq_id.rsplit(".", 1)
    if len(parts) != 2:
        return "Other"
    type_short = parts[0].rsplit(".", 1)[-1]
    if type_short.endswith("Controller"):
        return "Controller"
    if type_short.endswith("Service") or type_short.endswith("ServiceImpl"):
        return "Service"
    if type_short.endswith("Repository") or type_short.endswith("Mapper") or type_short.endswith("Dao"):
        return "Repository"
    return "Other"  # Entity 는 fqId 만으론 모름 — annotation 필요. Phase 2 정밀화.
```

**Entity 추출 한계**: fqId 만으로 entity 인지 모름 (W9 entity 분석 결과 따로 사용 필요). 1차는 layer="Other" 떨어짐. **Phase 2 부채**: backend `/api/analyze/entities` 결과 합쳐서 entity layer 정확히 박기.

## 4. D62 Mermaid syntax — graph LR/TD

**결정: `graph LR` (left-to-right) — 보편적, 간단, 가독성.**

### 분기 분석

| | 표현력 | 보편성 | 적합성 |
|---|---|---|---|
| (a) **graph LR/TD** | 컴포넌트 + 화살표 | ✅ 최대 보편 | ✅ |
| (b) C4 component | 표준 (C4 model) | 덜 보편 | △ |
| (c) classDiagram | 메서드까지 (과함) | 보편 | ❌ (W13 본질과 격차) |

### graph LR 예시

```mermaid
graph LR
    subgraph user[User domain]
        UserCtrl[User.Controller]
        UserSvc[User.Service]
        UserRepo[User.Repository]
        UserEnt[User.Entity]
    end

    subgraph order[Order domain]
        OrderCtrl[Order.Controller]
        OrderSvc[Order.Service]
        OrderRepo[Order.Repository]
        OrderEnt[Order.Entity]
    end

    UserCtrl --> UserSvc
    UserSvc --> UserRepo
    UserSvc --> UserEnt
    OrderCtrl --> OrderSvc
    OrderSvc --> OrderRepo
    OrderSvc --> OrderEnt
    OrderSvc -.->|cross-domain| UserSvc
```

`subgraph` 으로 domain grouping — 시각 분리. cross-domain edge 는 점선 (`-.->`).

## 5. D63 산출물 단위 — 통합 1개 markdown

**결정: 한 시스템 = 한 다이어그램. W8/W9/W10/W11 통합 패턴 일관.**

Mermaid graph 은 정적 구조 통합 view 자연 (W12 의 시간축 본질과 달리, 한 다이어그램에 전체 시스템 표현 가능).

### Markdown 구조

```markdown
# 컴포넌트 설계서

## 시스템 컴포넌트 다이어그램

```mermaid
graph LR
    ...
```

## 컴포넌트 매트릭스

| domain | Controller | Service | Repository | Entity |
|---|---|---|---|---|
| User | UserController | UserService | UserRepository | User |
| Order | OrderController | OrderService | OrderRepository | Order |
| Cart | ∅ | ∅ | ∅ | Cart |
| ...

## 컴포넌트 상세 (per-component description)

### User.Controller
- classes: UserController
- description: (LLM 보강) 사용자 REST API 진입점

### User.Service
- classes: UserService
- description: (LLM 보강) 사용자 비즈니스 로직
...

## Cross-domain dependencies

| from | to | 설명 |
|---|---|---|
| Order.Service | User.Service | (LLM 보강) 주문 시 사용자 조회 |
```

## 6. D64 LLM 보강 스코프 — component description only

**결정: component description (max 50자, 명사구) 만. dependency description Phase 2 부채.**

### Phase 4 정신 일관

W8/W9/W10 의 description 화이트리스트 정신:
- W8: description (메서드 의미)
- W9: relationship description
- W10: column/table description
- **W13: component description**

### Phase 2 부채

- **dependency description** — "A → B 의 의존 이유" 자연어. 환각 위험 ↑ (W12 alt/loop 정신 일관). 정형 truth = "호출했다" 만, 의도/이유는 LLM 추론.
- **architecture style 자동 검출** — Layered / Hexagonal / DDD 분류. 운영 데이터 후.
- **anti-pattern 검출** — circular dependency / God class. 환각 영역.

### validate_llm_output

```python
def validate_component_description(desc: str) -> tuple[bool, str | None]:
    if len(desc) > 50:
        return False, "description_too_long"
    # 동사 시작 차단 (명사구 강제)
    if re.match(r"^\s*[가-힣a-zA-Z]+(?:다|함|는|이다)\s*", desc):
        return False, "verb_form_detected"
    return True, None
```

W9/W10 validate 패턴 일관.

## 7. D65 평가 metric

**결정: component 추출 정확성 + dependency edge 정확성 + f1 (1차).**

```python
class ComponentEvalMetrics:
    component_recall: float       # 정답 component 회수율 (sparse 매트릭스의 비-빈 cell)
    component_precision: float    # 추출 component 중 정답 비율 (false positive)
    dependency_edge_recall: float # 정답 dependency edge 회수
    dependency_edge_precision: float
    f1: float
    mermaid_syntax_valid: bool
    empty_cell_handling: bool     # Cart/Product/Payment 빈 row 정확 (W11 false positive 패턴)
```

### Phase 2 평가

- `domain_extraction_accuracy` (휴리스틱 vs 정답) — 비표준 prefix 다양화 시
- `layer_extraction_accuracy` (annotation/suffix 휴리스틱 정확성)
- `description_quality` 정성 평가

## 8. 진행 체크리스트 (Task #8~#12 매핑)

### Task #8 — Design 문서 (현재, in_progress)

- [x] D60 (d) 하이브리드 + D60-a/b/c/d 박음
- [x] D61~D65 자연 좁힘
- [x] § 1 본질 비교 표 (Phase 4/5 전체)
- [x] 부록 A 충돌 해소 (branch 전략 — W4 의존성)

### Task #9 — Corpus 점검

- [ ] w7+w9 의 domain (com.example.user/order/cart/product/payment/notification) 매핑 검증
- [ ] layer 휴리스틱 (annotation + suffix) 분류 검증
- [ ] 보강 필요 시 추가 (현재 보강 불필요 예상 — Phase 2 부채 만)
- [ ] 회귀 게이트 133/133 PASS 유지

### Task #10 — Schema + Service + Router

- [ ] `schemas/component.py`:
  - [ ] `Component` (id, domain, layer, classes, description)
  - [ ] `DependencyEdge` (from_component, to_component, cross_domain, edge_count)
  - [ ] `ComponentMatrixCell` (operation = layer)
  - [ ] `SpecComponentRequest` (java_sources)
  - [ ] `SpecComponentResponse` (components, dependencies, matrix, mermaid, markdown, metadata)
  - [ ] `GenerationMetadata` (llm_calls, backend_calls, description_fallback_count, ...)
- [ ] `services/spec/component_spec.py`:
  - [ ] backend `/call-graph` 호출 (multi-file resolve)
  - [ ] domain 추출 (package prefix 휴리스틱)
  - [ ] layer 추출 (annotation + suffix, fqId only fallback)
  - [ ] component aggregation (fqId set per component)
  - [ ] dependency edge aggregation (call_edges → DependencyEdge, self-edge 제외)
  - [ ] LLM component description 보강 (per component)
  - [ ] validate_llm_output
  - [ ] Mermaid graph LR 렌더 (subgraph + 점선 cross-domain)
  - [ ] 통합 markdown (mermaid + 매트릭스 + 상세 + cross-domain 표)
- [ ] `routers/spec.py` /component 추가

### Task #11 — Dataset + 테스트

- [ ] `tests/eval/w13_dataset.json` — 정답 component 매트릭스 + dependency edges
- [ ] `tests/test_component_service_unit.py` — 휴리스틱 / aggregation / render
- [ ] `tests/test_component.py` — e2e backend monkey-patch

### Task #12 — Memory + Commit + Push

- [ ] `project_outstanding_work.md` — D60~D65 박음, "다음 시작점" W14, W13 Phase 2 부채
- [ ] `project_ai_helper.md` — Phase 5 종료, 13/17 (~76%)
- [ ] `MEMORY.md` 인덱스
- [ ] 단일 commit + push `feat/w13-component-design`

## 9. 후속 진입

- **Phase 5 종료** — Phase 6 (W14 개발 보조 — 테스트 자동 생성, JavaDoc, 코드 리뷰) 진입
- **W13 Phase 2 부채**:
  - dependency description LLM 보강 (운영 데이터 후 환각률 측정)
  - architecture style 자동 검출 (Layered/Hexagonal/DDD)
  - anti-pattern 검출 (circular dependency, God class)
  - Entity layer 정확성 — backend `/entities` 합치기 (현재 fqId only fallback 한계)
  - 비표준 package prefix 자동 추출

## 부록 A — 충돌 해소 기록 / Branch 전략

### A.1 Branch 분기 위치

- **사용자 짚음**: W13 D61 = call_edges aggregation → W4 multi-file resolve 의존
- **W12 패턴 답습**: unit/구현은 monkey-patch (W4 미의존), e2e 실측은 W4 PR 머지 후
- **결정**: `feat/phase5-w11` 위에서 분기 (W12 와 동일 위치). W7~W11 자산 ✅, W4/W12 변경 ❌
- **근거**:
  - W12 PR review 충돌 회피 (W13 branch 안에 W12 commit 포함되지 않음)
  - unit test 는 backend monkey-patch 가능
  - e2e 실측은 W4 PR + W12 PR 머지된 main 에서 rebase 또는 cherry-pick

### A.2 D60 결정 — (a) package vs (d) 하이브리드

- **사전 박음**: 1차 권장 (a) package 단위 (단순, 결정성 100%)
- **사용자 결정**: (d) 하이브리드 — domain × layer 매트릭스
- **근거**:
  - W11 매트릭스 패턴 일관 (Phase 5 안에서 시너지)
  - 누적 자산 풀 활용 (W3/W4/W5 셋 다)
  - 시스템 표현력 ↑ (책임 + 비즈니스 도메인 동시)
  - 휴리스틱 깨져도 부분 파손 (전체 fail X)

### A.3 Layer 추출 — annotation only vs annotation + suffix

- **W5 정형 truth (annotation only)**: 안전, 결정성 100%
- **단점**: w7 corpus 의 UserService/UserRepository 등은 annotation 없음 → "Other" 다 떨어짐 → 매트릭스 무용
- **결정**: **annotation + suffix 휴리스틱**. annotation 우선, suffix fallback
- **근거**: 운영 코드 패턴 — Spring Boot 의 `@Service`/`@Repository` 권장이지만 강제 X. suffix 가 보편 컨벤션

## 부록 B — 산출물 예시 (w7+w9 corpus 기준)

```markdown
# 컴포넌트 설계서

## 시스템 컴포넌트 다이어그램

```mermaid
graph LR
    subgraph user[User domain]
        UC[User.Controller]
        US[User.Service]
        UR[User.Repository]
        UE[User.Entity]
    end

    subgraph order[Order domain]
        OC[Order.Controller]
        OS[Order.Service]
        OR[Order.Repository]
        OE[Order.Entity]
    end

    subgraph notif[Notification domain]
        NS[Notification.Service]
    end

    subgraph cart[Cart domain]
        CE[Cart.Entity]
    end

    UC --> US
    US --> UR
    US --> UE
    US --> NS
    OC --> OS
    OS --> OR
    OS --> OE
    OS -.->|cross| US
```

## 컴포넌트 매트릭스

| domain | Controller | Service | Repository | Entity |
|---|---|---|---|---|
| **User** | UserController | UserService | UserRepository | User |
| **Order** | OrderController | OrderService | OrderRepository | Order |
| **Cart** | ∅ | ∅ | ∅ | Cart |
| **Product** | ∅ | ∅ | ∅ | Category |
| **Payment** | ∅ | ∅ | ∅ | Payment |
| **Notification** | ∅ | EmailService | ∅ | ∅ |

## Cross-domain dependencies

| from | to |
|---|---|
| Order.Service | User.Service |
| User.Service | Notification.Service |
```

W13 = Phase 5 종료. 다음 Phase 6 W14 개발 보조 (테스트 자동 생성, JavaDoc, 코드 리뷰).
