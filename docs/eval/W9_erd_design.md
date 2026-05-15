# W9 — ERD 산출물 디자인 결정

작성: 2026-05-14
상태: 사전 디자인 + backend 응답 형식 확인 완료, 구현 진입 직전
관련: memory D29~D35, `src/ai_helper_ai/{routers,services,schemas}/erd*`, backend `/api/analyze/entities`

## 배경

Phase 4 두 번째 산출물 — JPA `@Entity` 의 ERD. W8 (API 명세서) 의 정형+LLM 보강 패턴 그대로 재사용. ERD 의 핵심 가치는 *시각화 + 관계 명료성* — Mermaid + Markdown 표 하이브리드로 두 가치 동시 충족.

## 1. 출력 형식 — D29

### 결정: Mermaid + Markdown 표 하이브리드 (구조 (c) — 양방향 탐색)

```markdown
# ERD

## 전체 다이어그램
```mermaid
erDiagram
    USER ||--o{ ORDER : "has_many: 주문 소유"
    ORDER }o--|| PAYMENT : "belongs_to: 결제"
    CATEGORY ||--o{ CATEGORY : "self_reference: 하위 카테고리"
```

## Table of Contents
- [User](#user)
- [Order](#order)
- [Category](#category)

## User
| Field | Type | Constraint | Description |
|-------|------|-----------|-------------|
| id | Long | PK | - |
| email | String | unique | 로그인 ID |

**Relationships:**
- [Order](#order) (has_many, 1..*): 주문 소유

## Order
...
```

**왜 이 구조?**:
- Mermaid (위) — 전체 ERD 시각, GitHub 자동 렌더링
- ToC (중간) — 큰 ERD 도 entity 탐색 가능
- entity 별 표 (아래) — field 상세
- Relationships 의 anchor link — 다른 entity 로 점프 (큰 ERD 의 양방향 탐색)

## 2. 입력 소스 — D30

### 결정: JPA `@Entity` 만 (1차)

backend `/api/analyze/entities` 직접 호출 → `EntityAnalysis` 정형 truth.

```python
# backend 응답 (확인됨):
EntityAnalysis(typeFqn, tableName, columns[], relations[])
EntityColumn(fieldName, columnName, type, primaryKey, generated, nullable, length)
EntityRelation(fieldName, kind, targetType, mappedBy, joinColumn)
```

`kind` 표준 값: `OneToMany` / `ManyToOne` / `OneToOne` / `ManyToMany` / `Embedded`.

**Phase 2 부채** (1차 미커버):
- MyBatis SQL JOIN → 관계 회수 (entity ↔ SQL 매칭 비자명)
- DDL 파싱 (legacy schema-first)
- 컬럼·FK 이름 휴리스틱 (`user_id` → User 참조)
- `@Inheritance` 어노테이션

## 3. 정형 vs LLM — D31

W5/W8 패턴 그대로:
- **정형 = absolute truth** — typeFqn / fieldName / type / kind / mappedBy 는 backend 응답 그대로
- **LLM = description 만** 보강 (entity description / relationship description)
- `validate_llm_output` 으로 LLM 부분이 정형과 모순 시 fallback

## 4. 산출물 단위 — D32

통합 ERD 1개. 전체 entity 한 Mermaid + entity 별 섹션. anchor ToC 네비게이션.

## 5. 관계 추출 source — D33

JPA annotation 만(1차). 정확성 truth 명확.

## 6. 관계 verb 표현 — D34

### 결정: 하이브리드 (`relationship_type` enum base + LLM description 보강)

```python
class RelationshipType(StrEnum):
    has_many = "has_many"        # @OneToMany
    belongs_to = "belongs_to"    # @ManyToOne
    has_one = "has_one"          # @OneToOne (owning)
    shares = "shares"            # @ManyToMany

class RelationshipSpec(BaseModel):
    # 정형 truth (backend EntityRelation)
    source_entity: str           # "User"
    target_entity: str           # "Order"
    relationship_type: RelationshipType
    source_field: str            # "orders"
    mapped_by: str | None        # bidirectional dedup 키
    join_column: str | None
    cardinality: str             # "1..*", "0..1", "*..*" 등
    is_self_reference: bool      # source_entity == target_entity
    is_embedded: bool            # @Embedded — 별 entity 아니라 합쳐서 표시
    # LLM 보강 (스코프 제한)
    description: str = ""        # max_length=30, 명사구. fallback 시 빈 문자열.
```

**LLM description 가드**:
- `max_length=30` — 너무 길면 Mermaid label 깨짐
- 명사구 강제 — LLM 프롬프트 "동사 X, 명사구만 (예: '주문 소유', '결제 정보 참조')"
- validate — length 초과 또는 한국어/명사 아니면 fallback

## 7. Cardinality 표시 — D35

| 형식 | 표기 | 예 |
|---|---|---|
| Mermaid (Crow's foot) | `||--o{` / `}o--||` / `||--||` / `}o--o{` | `USER ||--o{ ORDER` |
| Markdown 표 | 자연어 | `(has_many, 1..*)` |

JPA `kind` → Mermaid + cardinality 매핑:
- `OneToMany` → `||--o{`, "1..*"
- `ManyToOne` → `}o--||`, "*..1"
- `OneToOne` → `||--||`, "1..1"
- `ManyToMany` → `}o--o{`, "*..*"

## 8. Bidirectional 중복 회피

JPA bidirectional 관계는 양쪽 entity 가 서로 참조. 한 쪽이 *owning side* (DB FK 보유), 다른 쪽이 *inverse side* (`mappedBy`).

```java
class User {
    @OneToMany(mappedBy = "user")  // inverse — 표시 제외
    private List<Order> orders;
}
class Order {
    @ManyToOne                      // owning — 이쪽만 표시
    @JoinColumn(name = "user_id")
    private User user;
}
```

**Dedup rule**: `mappedBy is not None` → inverse side → 제외. owning side 만 ERD 에 그림. 단, owning side 의 cardinality 는 inverse 정보로 보강 가능 (Order → User 는 belongs_to but User → Orders 는 has_many — owning side 의 cardinality 표시 시 inverse 알아야 정확).

→ **단순화 (1차)**: owning side 만 표시, cardinality 는 `kind` 에서 직접 매핑 (ManyToOne → "*..1"). 양방향 정밀화는 Phase 2.

## 9. 자기참조 / `@Embedded`

- **자기참조** (`Category → Category parent`): `is_self_reference=True`. Mermaid self-loop (`CATEGORY ||--o{ CATEGORY`). Markdown 표 relationships 에 표시.
- **`@Embedded`**: 별 entity 아님. 1차에선 column 처럼 평탄화 또는 표시 안 함. `is_embedded=True` 플래그만 박음.

## 10. 진입 체크리스트 (구현 중 잊기 쉬운 디테일)

- [ ] `relationship_type` enum 4종 + `is_self_reference`/`is_embedded` 플래그
- [ ] `description max_length=30` 가드 (LLM 프롬프트 + validate)
- [ ] `validate_llm_output` — relationship_type ↔ description 모순 차단 (W8 path 재사용)
- [ ] `GenerationMetadata` W8 동일 구조 (backend_calls/llm_calls/llm_fallback_used/per_entity_fallback)
- [ ] Mermaid syntax sanity test — erDiagram 헤더 + cardinality 기호 grep
- [ ] Markdown anchor 검증 (W8 패턴) — relationships 의 다른 entity link 동작
- [ ] bidirectional dedup — mappedBy 있는 inverse side 제외, owning side 만 표시
- [ ] w9_corpus Tier 1~5 entity .java + 정답 set 명시
- [ ] Phase 2 부채 등록 — B FK 휴리스틱 / C SQL JOIN / `@Inheritance` / MyBatis 통합

## 11. w9_corpus Tier 분포 (정답 set 미리 정의)

`tests/eval/w9_corpus/` 에 가상 SI 도메인 entity 5개 — 각 tier 가 어느 결정 검증하는지 명시:

| Tier | Entity | 검증 결정 |
|---|---|---|
| 1 | `User` — PK + 기본 컬럼만 (id/email/name) | 기본 EntitySpec / FieldSpec 정확성 |
| 2 | `Order` ↔ `User` — `Order @ManyToOne(user)` + `User @OneToMany(mappedBy="user")` | bidirectional dedup (owning Order 쪽만 표시) |
| 3 | `Order` 다중 관계 — `belongs_to(User)` + `has_one(Cart)` + `has_many(Payment)` | 복합 관계 Mermaid 가독성 |
| 4 | `Category` 자기참조 — `@ManyToOne Category parent` | `is_self_reference=True`, Mermaid self-loop |
| 5 (선택) | `User ↔ Role` `@ManyToMany(joinTable=user_role)` | `*..*`, join table 처리 |

**정답 set** (e2e 검증용):

```python
W9_TRUTH = {
    "entity_count": 5,
    "relationship_count_after_dedup": 5,  # 8 - 3 inverse
    "self_reference_count": 1,  # Category
    "many_to_many_count": 1,  # User↔Role (선택)
    "tier_coverage": {
        "T1_basic": "User",
        "T2_bidirectional": ("Order", "User"),
        "T3_multi": "Order",
        "T4_self_ref": "Category",
        "T5_many_to_many": ("User", "Role"),
    },
}
```

## 12. 운영 source 저장소 — D26 일관

`SpecErdRequest(java_sources: list[str])` — raw source. 운영 path = backend 인덱싱된 entity 자동 발견. W17 결정 (W8 D26 일관).

## 13. 테스트 커버리지 계획

### Unit (`test_erd_service.py`) — backend/chat 모킹

- happy path — entity description / relationship description 채움
- timeout / JSON parse fail / inconsistent_with_struct / llm_error → fallback
- bidirectional dedup — `mappedBy` 있는 entity 표시 제외 검증
- 자기참조 `is_self_reference=True` Mermaid self-loop 합성
- LLM description 길이 초과(>30 chars) → fallback
- Mermaid syntax sanity — `erDiagram`, `||--o{` 등 기호 존재

### Contract (`test_erd_contract.py`)

backend `/api/analyze/entities` 응답 sample → parse 통과.

### E2E (`test_erd.py`)

w9_corpus 의 Tier 1~5 entity 입력 → ERD 생성. 정답 set (W9_TRUTH) 매칭:
- entity_count, relationship_count_after_dedup, self_reference_count 검증
- Markdown 의 각 entity anchor 존재
- Mermaid 의 cardinality 기호 존재

## 14. 후속 진입

- **W10 테이블 정의서** — ERD 기반 + 추가 컬럼 메타 (제약·인덱스).
- **W9 Phase 2** — MyBatis SQL JOIN 통합 / `@Inheritance` / 컬럼 휴리스틱 / 양방향 cardinality 정밀화.
