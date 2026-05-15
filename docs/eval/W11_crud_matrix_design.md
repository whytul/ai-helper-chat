# W11 — CRUD 매트릭스 디자인 결정

작성: 2026-05-14
상태: 사전 디자인, 구현 진입 직전
관련: memory D43~D50, `src/ai_helper_ai/{routers,services,schemas}/crud_matrix*` + W7 agent 재사용

## 배경 / 본질 — Phase 4 와 다른 도전

가이드 W11: "**Agentic RAG 적극 활용**". Phase 4 (정형 추출 + LLM description 보강) 와 본질 다름:

| | Phase 4 (W8~W10) | W11 |
|---|---|---|
| 입력 → 출력 | 결정적 변환 (정형 truth + 보강) | **추론적 매핑** (controller method ↔ entity CRUD 의미) |
| 정답 | annotation 명확 | 사람 판단 필요 (CRUD 의미 매핑) |
| LLM 역할 | description 보강 (환각 가드 강함) | **동적 매핑 추론** (환각 가능성 ↑) |

W11 핵심 가치 측정 어려움 — 정답 라벨링 비용 + 매핑 일관성 ↓. 휴리스틱 + 측정 기반 confidence + 4분면 분석으로 보완.

## 1. 매핑 방식 — D43

**결정: 순수 Agent — W7 `/api/agent` 재사용**

`agent_service.run` 호출. tool 흐름:
1. `search_code` — entity 별로 관련 controller method 검색
2. `get_call_chain` — method body 의 entity/repository 참조 추적
3. LLM 이 CREATE/READ/UPDATE/DELETE 분류 응답 (JSON)

**temperature=0** 결정성 보강 (chat_service 또는 agent loop 에서 별 호출 시 설정).

**대안 비교**:
- (b) 정형 추출 — controller AST + entity 참조 분석 backend endpoint 신규 필요, 표현 한계
- (c) 하이브리드 — 정형 base + agent 보강. 복잡도 ↑

→ 가이드 정신 일관 + W7 자산 재사용 측면에서 (a).

## 2. Corpus + 빈 row 의도적 유지 — D44

### W7 + W9 조합 + 보강

w7_corpus 의 UserController/OrderController 에 **GET/PUT/DELETE 추가** (CRUD 다양성). Package 통일:

```
W7 corpus (controller)             W9 corpus (entity)
com.example.user.UserController    com.example.user.User         ← 매핑 ✓
com.example.order.OrderController  com.example.order.Order       ← 매핑 ✓
                                   com.example.cart.Cart         ← 빈 row
                                   com.example.product.Category  ← 빈 row
                                   com.example.payment.Payment   ← 빈 row
```

### 빈 row 의도적 유지 (운영 reality 반영)

```
              Create     Read       Update     Delete
User          ✓          ✓ (×2)     ✓          ✓        ← 풀세트
Order         ✓          ✓ (×2)     ✓          ✓        ← 풀세트
Cart          ∅          ∅          ∅          ∅        ← 빈 row 의도적
Category      ∅          ∅          ∅          ∅        ← 빈 row 의도적
Payment       ∅          ∅          ∅          ∅        ← 빈 row 의도적
```

**왜 의도적?**
- 실운영도 모든 entity 가 controller 노출 X (내부 도메인 객체, 정적 데이터 등)
- 빈 row 의 false positive 검증 — agent 가 "Cart controller 없음" 을 false 매핑 만들지 않는지 검증 (precision 측면)
- Dataset 작성 비용 vs 가치 균형

Phase 2 부채 등록: Cart/Category/Payment controller 추가.

## 3. 산출물 단위 + Cell schema — D45

```python
class ControllerMethodRef(BaseModel):
    controller_class: str    # "UserController"
    method_name: str         # "createUser"
    http_method: str         # "POST"
    path: str                # "/users"
    confidence: float        # 0~1, 휴리스틱 계산 (LLM self-rate X)

class CrudMatrixCell(BaseModel):
    operation: Literal["create", "read", "update", "delete"]
    controller_methods: list[ControllerMethodRef]  # 빈 list = 미발견

class CrudMatrixResponse(BaseModel):
    matrix: dict[str, dict[str, CrudMatrixCell]]  # entity → operation → cell
    markdown: str
    generation_metadata: GenerationMetadata
```

### confidence 휴리스틱 (시작값 — 측정 후 조정)

```python
def compute_confidence(
    search_top1_score: float,
    call_chain_resolved: bool,
    tool_call_count: int,
    method_name_label: str,  # auto_label 결과
) -> float:
    score_signal = max(0.0, search_top1_score - 0.5) * 2  # 0~1 정규화
    chain_signal = 0.3 if call_chain_resolved else 0.0
    label_signal = 0.2 if method_name_label != "unknown" else 0.0
    iter_penalty = -0.1 if tool_call_count > 3 else 0.0
    confidence = score_signal * 0.4 + chain_signal + label_signal + iter_penalty
    return max(0.0, min(1.0, confidence))
```

가중치는 시작값 — 측정 후 정답 cell의 평균 confidence vs 오답 cell의 평균 confidence 비교로 조정.

### 🚦 confidence 는 평가 metric 영향 X (핵심 규칙)

```python
# accuracy 계산은 binary (매핑 있음/없음)
def compute_crud_accuracy(predicted, ground_truth) -> float:
    correct = sum(1 for cell in cells if predicted[cell] == truth[cell])
    return correct / total

# confidence 는 calibration 분석 (별 path)
def confidence_analysis(predictions, truths) -> dict:
    return {
        "avg_confidence_correct": ...,
        "avg_confidence_wrong": ...,
        "calibration": ...,  # 높은 confidence 가 실제 정확한지
    }
```

confidence 휴리스틱 가중치 조정이 *평가 결과 흔들지 않게* 분리. confidence 는 디버깅·UI·calibration 분석용 메타.

## 4. 정답 라벨링 — D46

### 자동 휴리스틱

```python
def auto_label(method_name: str) -> Literal["create", "read", "update", "delete", "unknown"]:
    if re.match(r"^(create|add|register|insert|save)", method_name, re.I):
        return "create"
    elif re.match(r"^(find|get|list|search|fetch|retrieve)", method_name, re.I):
        return "read"
    elif re.match(r"^(update|modify|edit|change)", method_name, re.I):
        return "update"
    elif re.match(r"^(delete|remove|destroy)", method_name, re.I):
        return "delete"
    return "unknown"
```

### 비표준 명명 1-2 케이스 의도적 포함

휴리스틱 한계 측정: agent 가 비표준 명명(예: `cancelOrder`, `processCheckout`) 을 어떻게 분류하는지 stress test. Phase 2 부채: 더 많은 비표준 명명 다양성.

### 절차

1. corpus 의 모든 method → 휴리스틱 자동 라벨
2. unknown / 의심 케이스 수동 검토
3. 최종 정답 매트릭스 저장 (`w11_dataset.json`)

## 5. 평가 metric — D47 (4분면 분석)

```python
metrics = {
    "crud_accuracy":           float,  # binary 매핑 일치율
    "matrix_recall_strict":    float,  # 빈 row false positive 페널티 포함
    "matrix_recall_lenient":   float,  # 매핑 가능 cell 만 (User/Order)
    "false_positive_rate":     float,  # 빈 row 에 매핑 만든 비율
    "f1":                      float,  # 2 × (P × R) / (P + R)
}
```

### strict vs lenient 의미 차이

- **strict**: User(4) + Order(4) + Cart(4 빈) + Category(4 빈) + Payment(4 빈) = 20 cell. 정답 cell 회수율.
- **lenient**: User(4) + Order(4) = 8 cell 만. 빈 row 무시.
- **false_positive_rate**: 빈 row 12 cell 중 agent 가 매핑 만든 비율.

### 4분면 분석 (W7 (b2) 패턴 일관)

| | accuracy 높 | accuracy 낮 |
|---|---|---|
| **recall 높** | 이상적 (✓) | 적극적, false positive ↑ |
| **recall 낮** | 보수적, 일부 누락 | W11 시나리오 약함 (agent 부적합) |

## 6. W7 부채 정리 시점 + 조기 발견 trigger — D48

Phase 7 일괄 (운영 검증 마일스톤) — C 결정 일관.

**조기 발견 trigger**:
```
W11 측정 중 stopped_reason 분포 확인:
  token_budget 비율 ≥ 20% → 즉시 num_ctx hotfix
                              (Modelfile gemma4-e4b-16k 등록 + LLM_MODEL 변경)
  token_budget 비율 < 20% → Phase 7 일괄 (그대로)
```

`asyncio.gather`·stopped_reason 모니터링은 Phase 7.

## 7. 평가 캐싱 — D49

```python
# tests/conftest.py 또는 W11 fixture
@pytest.fixture(scope="module")
def cached_agent_response(...):
    # 같은 입력 → 같은 응답
    ...
```

운영 캐싱(D12) 와 별개. e2e LLM 호출 다수 부담 회피.

옵션:
- pytest fixture-scoped (한 세션 안 캐시)
- LLM response golden replay (영구 fixture)

→ **session scope (1차)** — 측정 일관성 + 작은 부담.

## 8. Corpus 보강 + W8 회귀 — D50 (🚦 critical gate)

### W7 (b2) 영향 검토

w7_corpus 의 UserController/OrderController 에 GET/PUT/DELETE 추가 → **W7 (b2) relevant_ids 가 createUser 만이라 영향 X**. 회귀 통과 가능성 ↑.

### W8 e2e 영향 ⚠️

W8 e2e (`test_api_spec.py`) 의 `_fake_backend_for_user_controller` 가 **hardcoded** 1 endpoint 반환:

옵션:
- (a) hardcoded 유지 — 회귀 영향 0, but corpus ↔ fixture drift
- **(b) fake_backend 4 endpoint 반영 + assertion 갱신** — corpus 와 일관 (채택)

### 회귀 게이트

```
1. corpus 보강 (GET/PUT/DELETE 추가)
2. W8 fake_backend 갱신 + assertion
3. `pytest -m "not embedding and not qdrant and not eval"` → 96+/96+ PASS
4. 회귀 깨지면 즉시 fix, 통과 후 W11 schema/service 진입
```

회귀 통과 = W11 본격 진입의 critical gate.

## 9. 진행 체크리스트

- [ ] D43~D50 결정 모두 design 문서·memory 박힘
- [ ] D45 confidence 휴리스틱 공식 (시작값) 명시
- [ ] **confidence 가 accuracy 계산 영향 X** (별 path 분리)
- [ ] Cart/Category/Payment 빈 row 의도적 유지 + Phase 2 부채
- [ ] strict/lenient/false_positive_rate/F1 4가지 metric 모두 계산
- [ ] token_budget 20% trigger 명시
- [ ] pytest fixture 캐시 (e2e 안정 측정)
- [ ] corpus 보강 + W8 fake_backend 갱신 + 회귀 96+/96+ PASS (critical gate)
- [ ] 비표준 명명 1-2 케이스 의도적 포함

## 10. 후속 진입

- **W12 시퀀스 다이어그램** — agent 호출 체인 깊이 ↑ (W11 보다 multi-hop ↑)
- **W13 컴포넌트 설계서**
- **W11 Phase 2** — Cart/Category/Payment controller, 비표준 명명 다양성, confidence 가중치 측정 기반 조정
