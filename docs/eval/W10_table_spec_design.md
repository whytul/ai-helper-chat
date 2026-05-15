# W10 — 테이블 정의서 디자인 결정

작성: 2026-05-14
상태: 사전 디자인, 구현 진입 직전
관련: memory D36~D42, `src/ai_helper_ai/{routers,services,schemas}/table*` + W9 service 재사용

## 배경 / 본질

Phase 4 세 번째(마지막) 산출물. **W10 의 본질은 *W9 의 view 확장***:

- W9 의 `EntitySpec` 이 이미 테이블 정의 정형 정보의 ~80% 제공 (tableName/columnName/type/PK/nullable/length).
- W10 의 추가 가치는 **column 단위 LLM description 보강** + **column 위주 Markdown 표** (ERD 의 관계 시각화와 다른 *DB 물리 구조* 관점).
- 인덱스/UNIQUE/DEFAULT/코멘트 등 DDL-only 정보는 Phase 2 부채 (W9 와 묶임).

W8/W9 패턴(정형 truth + LLM 보강 + GenerationMetadata) 그대로 재사용. W10 만의 새 결정은 *입력 chaining* 과 *LLM 보강 스코프 확장(column 단위)* 두 가지.

## 1. 입력 — D36 (W10 의 첫 분기점)

### 결정: (c) 내부 chaining — W9 service 재사용

```python
# W10 service flow
from ai_helper_ai.services.spec.erd_spec import (
    _call_backend_entities,
    _dedup_bidirectional,
)

async def generate_table_spec(req):
    # W9 backend 호출 + dedup 그대로
    entities = []
    for src in req.java_sources:
        entities.extend(await _call_backend_entities(src))
    deduped = _dedup_bidirectional(entities)
    # W10 만의 LLM 보강 — column description / table description
    ...
```

**왜 (c)?**:
- backend 에 `/api/analyze/tables` 미존재 — (b) 신규 endpoint 추가 부담
- W9 의 EntitySpec 이 이미 정형 80% — 별도 backend 호출 X
- (a) 클라가 W9 결과 전달은 클라 부담 ↑
- service 간 의존성 추가되지만, 같은 산출물 단계 안에서의 chaining 이라 자연스러움

### 컬럼 메타 정형 깊이 — D37

JPA 만 (1차). W9 의 `FieldSpec` 그대로:

```python
class FieldSpec:
    fieldName: str
    columnName: str
    type: str
    primaryKey: bool
    generated: bool
    nullable: bool | None
    length: int | None
    description: str = ""  # ← W10 신규 (옵션 3 — FieldSpec 직접 확장)
```

**Phase 2 부채** (W9 와 묶임):
- DDL 파싱 (CREATE TABLE → 인덱스/UNIQUE/DEFAULT/CHECK)
- DB INFORMATION_SCHEMA 직접 조회
- 컬럼 코멘트 (`COMMENT ON COLUMN`)

## 2. 산출물 형식 — D38

Markdown 표 only (Mermaid 없음). ERD 의 시각 영역과 분리.

```markdown
# Table Definitions

## Table of Contents
- [users](#users)
- [orders](#orders)
- [carts](#carts)
- [categories](#categories)
- [payments](#payments)

## users
*사용자 계정 정보*

**Entity FQN**: `com.example.user.User`

| Column | Field | Type | Constraint | Description |
|---|---|---|---|---|
| `id` | `id` | `Long` | PK, auto | - |
| `email` | `email` | `String(200)` | NOT NULL | 로그인 ID |
| `name` | `name` | `String(100)` | NOT NULL | 사용자 이름 |

**Relationships** (W9 재인용):
- → [orders](#orders) (has_many, 1..*): 주문 소유

## orders
...
```

## 3. 산출물 단위 — D39

통합 1개. W8/W9 일관.

## 4. LLM 보강 스코프 — D40

화이트리스트:
- `table_description` (max 80자, 명사구) — 테이블 한 줄 요약
- `column_description` (max 50자, 명사구) — 컬럼 의미

제외 (환각 위험):
- use_case, business_rule, index_purpose, retention_policy

LLM 호출 단위: **table 별 1회** (W8/W9 controller 별/entity 별 패턴 일관). 한 table 의 모든 column description 한 번에 받음.

## 5. `@Inheritance` / `@SecondaryTable` — D41

1차 미커버. entity ↔ table 1:1 가정 (W9 부채 그대로). Phase 2.

## 6. 평가 corpus — D42

w9_corpus 그대로 재사용 (5 entity → 5 table 가정).

**한계**: w9_corpus 의 column 다양성 약함 (대부분 String/Long, length 한 가지). 컬럼 메타 다양성 측정엔 부족 — Phase 2 의 W10 전용 dataset 확장 부채 (`tests/eval/w10_corpus/` 신규, NUMERIC/DECIMAL/TIMESTAMP/JSON column 포함).

## 7. 진입 체크리스트 (W8/W9 패턴 일관)

- [ ] `FieldSpec.description` 추가 (W9 확장 옵션 3)
- [ ] `TableSpec` (W9 EntitySpec 재사용 가능 — 또는 별 모델)
- [ ] LLM 보강 스코프 `table_description` + `column_description` 만
- [ ] description max_length 가드 (table 80, column 50)
- [ ] `validate_llm_output` — column name 매칭 + 길이 가드
- [ ] `GenerationMetadata` (backend_calls / llm_calls / llm_fallback_used / per_table_fallback)
- [ ] Markdown anchor sanity
- [ ] W9 corpus 재사용 + 정답 set 매칭 (table_count=5)

## 8. 테스트 커버리지

### Unit (`test_table_service.py`)

- happy path — column description / table description 채움
- timeout / json parse / inconsistent / description_too_long / llm_error → fallback
- W9 chaining 동작 — `_call_backend_entities` / `_dedup_bidirectional` 재사용 검증 (monkey-patch)
- Markdown anchor / table 별 column 표 형식

### E2E (`test_table.py`)

- w9_corpus 의 5 entity → 5 table 정의서. column description 채워짐 sanity.
- 정답 set — table_count=5, column_count_total = 14 (W9 corpus 합산).

## 9. 후속 진입

- **Phase 5 W11 CRUD 매트릭스** — Agentic RAG 적극 활용 (W7 agent 재사용).
- **W10 Phase 2** — DDL 통합, 인덱스/UNIQUE, w10_corpus 확장.
