# W12 — 시퀀스 다이어그램 디자인 결정

작성: 2026-05-14
상태: 사전 디자인, corpus 보강 완료, 구현 진입 직전
관련: memory D51~D59, `src/ai_helper_ai/{routers,services,schemas}/sequence*` + W4 부채 PR (`feat/w4-multifile-callgraph`) + W7 agent 자산 일부

## 1. 배경 / 본질 — Phase 4 · W11 와 다른 도전

가이드 W12: "**시퀀스 다이어그램 — 호출 체인 깊이 ↑**". Phase 4 (정형 추출 + LLM description 보강) 와 W11 (순수 Agent 추론적 매핑) 둘 다와 본질 다름.

### 마일스톤 비교 — 한눈에

| 마일스톤 | 본질 | 정형 truth 영역 | LLM 영역 | Mermaid 출력 |
|---|---|---|---|---|
| W8/W9/W10 | **정적 구조** 산출물 | controllers/entities 전체 | description 보강 (화이트리스트) | ❌ (W9 만 ERD) |
| W11 | **정적 매핑** | (없음 — 추론) | CRUD 매핑 자체 | ❌ |
| **W12** | **동적 흐름** | **W4 call_edges (cross-file resolve)** | **message label only** | ✅ sequenceDiagram |

### W12 고유 도전

1. **호출 체인 깊이 ↑** — Phase 4/W11 보다 multi-hop ↑. W4 부채 #13 (D3-c) closed 가 이 전제 (cross-file resolve).
2. **시간 축 표현** — Mermaid sequenceDiagram 의 본질. 한 다이어그램 = 한 흐름.
3. **chain truth (정형) vs label (LLM) 분리** — 환각 영역 엄격 통제. validate_llm_output 가드 확장.

### Phase 5 안에서 W11 vs W12 다양성

- W11 = 순수 Agent (가이드 명시 "Agentic RAG 적극 활용")
- W12 = 하이브리드 (정형 + LLM 보강) — Phase 4 정신 일관, Phase 5 안 매핑 방식 다양성 확보

## 2. D51 매핑 방식 — (c) 하이브리드

**결정: 정형 chain + LLM label only**

### 분기 분석

| | 결정성 | 환각 가드 | 자연어 가치 | 채택 |
|---|---|---|---|---|
| (a) 정형 only — fqId 나열만 | 100% | ✅ | ❌ ("회원가입" 같은 의미 미회수) | ❌ |
| (b) 순수 Agent — W11 패턴 | 낮음 | ❌ (multi-hop ↑ 환각 ↑) | ✅ | ❌ |
| **(c) 하이브리드** | 정형 100% + LLM 일부 | ✅ (validate) | ✅ | **✅** |

### (c) 가 맞는 이유

- W4 call_edges = 호출 사실 정형 truth (cross-file resolved). chain 자체 환각 0
- LLM = message label + (Phase 2: alt/loop). 정형 데이터에서 자연스럽게 추론 가능한 자연어만 — 환각 영역 좁음
- W11 차별화: Phase 5 안 매핑 방식 다양성

## 3. D52 Entry point — `entry_points: list[str]`

**결정: list 입력 지원 (N=1 가능), 본질은 entry 별 분리 다이어그램**

```python
class SequenceDiagramRequest(BaseModel):
    entry_points: list[str] = Field(min_length=1)  # fqId, 예: "com.example.user.UserController.createUser"
    max_depth: int = Field(default=5, ge=1, le=10)
    java_sources: list[str]  # corpus (w7+w9 합쳐 분석 시 사용)
```

### 분기 분석

| | request | 산출물 | 채택 |
|---|---|---|---|
| (A) `list[fqId]` + 통합 markdown | N개 | 한 markdown 에 N 다이어그램 섞임 | ❌ (Mermaid 한 흐름 본질 위반) |
| (B) `entry_point: str` 1개 | 1개 | 1 다이어그램 | ⚠️ (N 요청 시 N 호출) |
| **(C) list 입력 + entry 별 분리** | N개 | 1 호출 N 다이어그램 (각 코드 블록 + anchor ToC) | **✅** |

### N=1 도 자연

C 가 B 의 일반화. N=1 시 anchor ToC 한 entry 만. Phase 4 통합 markdown 패턴 부분 재사용.

### Phase 2 부채

- Use case 자유 입력 (`use_case: "회원가입 흐름"` → agent 가 entry method 추론) — 1차 미커버. 운영 데이터 확보 후.

## 4. D53 호출 깊이 + 가드 — `max_depth=5`

**결정: 시작값 5, env `SEQUENCE_MAX_DEPTH` (ge=1 le=10), cycle 차단, truncated 메타**

### 근거

- SI 프로젝트 typical depth = 3~5 hop (Controller → Service → Repo/Mapper → SQL/JPA)
- 5 hop 까지 Mermaid 시각화 가독성 적정. 그 이상은 사람이 읽기 어려움
- W4 traversal 비용도 5 hop 까지 안전
- W11 max_iterations 5 일관

### Cycle 차단

```python
visited: set[str] = set()

def traverse(fq_id: str, depth: int, edges: list[ChainEdge]):
    if depth > max_depth or fq_id in visited:
        return
    visited.add(fq_id)
    callees = backend_client.callees(fq_id)
    for callee in callees:
        edges.append(ChainEdge(from_=fq_id, to=callee.calleeFqId, ...))
        traverse(callee.calleeFqId, depth + 1, edges)
```

`visited` set 으로 self-recursion / mutual recursion 모두 안전. 반복 호출은 첫 발견 만 박음.

### Truncated 메타

```python
class GenerationMetadata(BaseModel):
    actual_depth: int          # 실제 도달한 max depth
    truncated: bool            # max_depth 초과로 잘림
    truncation_reasons: list[str]  # ["depth_exceeded", "cycle_detected", ...]
```

W11 token_budget 패턴 일관 — 잘림 사실 응답 메타에 노출. UI 가 "더 깊이 보기" 버튼 등 활용.

## 5. D54 산출물 단위 — 다이어그램 1개 = 한 흐름, markdown anchor 통합

**결정: entry 별 분리 다이어그램, markdown 1개에 N개 코드 블록 + anchor ToC**

### W8/W9/W10/W11 통합 markdown 패턴 부분 재사용

```markdown
# 시퀀스 다이어그램

## 목차

- [UserController.createUser](#usercontroller-createuser)
- [OrderController.createOrder](#ordercontroller-createorder)
- ...

## UserController.createUser

```mermaid
sequenceDiagram
    UserController->>UserService: createUser(dto) [회원가입 요청]
    UserService->>UserValidator: validate(dto) [입력 검증]
    UserService->>UserRepository: save(user) [사용자 영속화]
    UserService->>EmailService: sendWelcome(email) [환영 메일]
```

## OrderController.createOrder

```mermaid
...
```
```

### 한 다이어그램 = 한 흐름 본질

- Mermaid sequenceDiagram 은 본질적으로 한 시나리오용 — 통합 시 시간 축 깨짐
- 평가 단위 명확 (정답 chain 1개 = 측정 단위 1개)
- W11 매트릭스가 "한눈에 보기" 였다면 W12 는 "하나를 깊이 보기"

## 6. D55 LLM 보강 스코프 — message label only

**결정: message label only. alt/loop/notes/use_case/error_path Phase 2 부채.**

### 정형 truth 영역 vs 환각 영역

```
✅ 정형 truth 영역 (W4 call_edges):
  - 호출 사실 (A → B)
  - 호출 순서 (caller body 의 statement 순서)
  - 메서드 시그니처 (fqId)
  - 참여자 (caller/callee type)

❌ 정형 truth 에 없는 것 (LLM 추론 필요 = 환각 영역):
  - 제어 흐름 (for/if/while/try) — caller body AST 필요
  - 분기 조건 ("user 가 null 이면")
  - 반복 횟수
  - 에러 처리 path
```

LLM 이 message label ("createUser" → "회원가입 요청") 추론은 정형 데이터 (메서드명/참여자) 에서 자연스러움 — Phase 4 의 description 화이트리스트 정신 일관.

alt/loop 보강은 정형 truth 영역 밖 = 환각 영역, validate 불가.

### 검증 가능성 (Phase 4 validate_llm_output 정신)

| Phase 4 단계 | validate 영역 |
|---|---|
| W8 description | httpMethod/path 정형 일치 |
| W9 relationship description | relationship_type enum 정형 일치 |
| W10 column description | column type 정형 일치 |
| **W12 message label** | **새 참여자/메서드 도입 차단** (validate_llm_output 확장) |

alt/loop 은 validate 불가 — Phase 2 부채로.

### Phase 2 부채 (1차 미커버)

- alt/loop/par group hint (제어 흐름)
- notes (참여자 간 메모)
- use_case label (다이어그램 자체 의미)
- error path (try/catch)

도입 조건: AST 기반 제어 흐름 추출 backend 확장 (W4 후속) 또는 운영 데이터 확보 후 환각률 측정.

## 7. D56 평가 metric — chain_accuracy + chain_recall (1차)

**결정: chain 정확성 위주 metric. message label 정성 평가 Phase 2.**

### W7 (b2) multi_hop_recall 패턴 확장

```python
class SequenceEvalMetrics:
    chain_edge_accuracy: float       # 정답 edge set 일치율 (참여자 + 메서드 순서)
    chain_edge_recall: float         # 정답 edge 중 추출된 비율
    chain_edge_precision: float      # 추출 edge 중 정답인 비율 (false positive)
    f1: float                        # 2 × (P × R) / (P + R)
    mermaid_syntax_valid: bool       # 단순 sanity (mermaid CLI 또는 regex)
    avg_actual_depth: float          # 평균 실제 chain depth (truncated 비율 계산)
```

### Phase 2 평가 (운영 데이터 후)

- `message_label_quality` — 정성 평가, 수동 sample 검토
- `participant_naming_consistency` — 참여자 이름 일관성

### 1차 Tier 분포

| Tier | depth | 시나리오 |
|---|---|---|
| 1 | 2 | UserController.findById → UserService.findById → UserRepository.findById (3 hop, 단순) |
| 2 | 3 | UserController.createUser → UserService.createUser → {validate, save, sendWelcome} (분기) |
| 3 | 4 | OrderController.createOrder → OrderService.createOrder → UserService.findByEmail → UserRepository.findByEmail (cross-domain, 깊은 chain) |

## 8. D57 chain/label 분리 + validate_llm_output 확장

**결정: 정형 chain truth + LLM label only. validate 가 새 참여자/메서드 도입 차단 + alt/loop syntax 제거.**

### 데이터 모델

```python
class ChainEdge(BaseModel):
    """정형 truth — W4 call_edges 에서 직접 추출."""
    from_fq_id: str           # "com.example.user.UserController.createUser"
    to_fq_id: str             # "com.example.user.UserService.createUser"
    from_participant: str     # "UserController" (display name, short)
    to_participant: str       # "UserService"
    method_name: str          # "createUser"
    kind: Literal["method", "constructor"]
    resolved: bool

class MessageLabel(BaseModel):
    """LLM 보강 — label only. validate 통과 후 박힘."""
    edge_index: int           # ChainEdge list 의 index
    label: str                # "회원가입 요청" (max 30자, 명사구)

class SingleDiagram(BaseModel):
    entry_point: str
    chain: list[ChainEdge]    # 정형 truth
    labels: list[MessageLabel]  # LLM 보강 (정형 chain 의 edge_index 만 참조)
    mermaid: str              # 합성 결과
    actual_depth: int
    truncated: bool

class SequenceDiagramResponse(BaseModel):
    diagrams: list[SingleDiagram]
    markdown: str             # ToC + 모든 다이어그램 합성
    generation_metadata: GenerationMetadata
```

### validate_llm_output 확장 (W8/W9 패턴)

LLM 응답 → label JSON → validate:

1. **edge_index 범위** — `0 ≤ edge_index < len(chain)`. 범위 밖이면 fallback (해당 edge label="" 처리)
2. **new participant 차단** — label 안에 chain 에 없는 type 이름 (`UserManager` 등) 포함 시 fallback
3. **alt/loop syntax 제거** — label 안에 `alt`/`loop`/`opt`/`par`/`note` 같은 Mermaid 키워드 → 제거 (1차 미커버)
4. **max_length 30자** — 명사구 강제 (description 화이트리스트 정신)

```python
def validate_llm_output(chain: list[ChainEdge], labels_raw: list[dict]) -> list[MessageLabel]:
    valid_participants = {e.from_participant for e in chain} | {e.to_participant for e in chain}
    valid_methods = {e.method_name for e in chain}
    valid_labels = []
    fallback_count = 0

    for raw in labels_raw:
        idx = raw.get("edge_index", -1)
        label = (raw.get("label", "") or "").strip()
        if not (0 <= idx < len(chain)):
            fallback_count += 1
            continue
        # Mermaid syntax 키워드 제거
        for kw in ["alt", "loop", "opt", "par", "note", "rect"]:
            label = label.replace(kw, "")
        label = label.strip()[:30]
        # new participant/method 도입 차단 (간단 휴리스틱: capital word 가 chain 밖이면 의심)
        suspicious_tokens = [tok for tok in label.split() if tok and tok[0].isupper()
                              and tok not in valid_participants and tok not in valid_methods]
        if suspicious_tokens:
            fallback_count += 1
            label = ""  # fallback: 라벨 없음, fqId 만 표시
        valid_labels.append(MessageLabel(edge_index=idx, label=label))

    return valid_labels, fallback_count
```

`fallback_count` 가 D59 trigger 의 측정값.

## 9. D58 Corpus — w7+w9 재사용 + Repository/EmailService stub 보강 (✅ 완료)

**결정: w7_corpus 보강 + w7+w9 합쳐 backend 호출 (W12 service 책임).**

### 보강 완료 (2026-05-14)

w7_corpus 신규 5 files:
- `UserRepository.java` — interface, save/findById/findByEmail/findAll/deleteById
- `OrderRepository.java` — interface, save/findById/findAll/deleteById
- `EmailService.java` — class, sendWelcome 빈 body
- `UserDto.java` — stub (toEntity/getEmail/getName — overload 매칭용)
- `OrderDto.java` — stub (toEntity/getUserEmail)

JpaRepository 안 extend (외부 dependency 회피, ReflectionTypeSolver 영역 밖). 명시적 메서드 박아 `declaringType = com.example.user.UserRepository` 로 resolved leaf.

### Resolved chain depth (보강 후)

```
Tier 2 (createUser, depth 3):
  UserController.createUser
    → UserService.createUser
        → UserValidator.validate          (depth 3 leaf, w7)
        → UserRepository.save             (depth 3 leaf, w7 stub)
        → EmailService.sendWelcome        (depth 3 leaf, w7 stub)

Tier 3 (createOrder, depth 4):
  OrderController.createOrder
    → OrderService.createOrder
        → UserService.findByEmail         (cross-domain, depth 3)
            → UserRepository.findByEmail  (depth 4 leaf, w7 stub)
        → OrderRepository.save            (depth 3 leaf, w7 stub)
```

### Cross-corpus 의존 — W12 service 책임

w7 의 Repository signature 가 w9 entity (User/Order) 참조 → symbol-solver 의 overload 매칭 시 w9 entity 필요. **W12 service 가 java_sources 받을 때 w7+w9 합쳐 backend `/api/analyze/call-graph` 에 전달**.

```python
# services/spec/sequence_spec.py (예시)
def _collect_all_sources(request_sources: list[str]) -> list[str]:
    """request 의 java_sources 가 w7 + w9 둘 다 포함하는지 검증.
    또는 corpus dir 자동 합치기 — design 결정."""
    return request_sources  # 1차는 호출자 책임
```

### 회귀 게이트 통과 (✅)

`pytest -m "not embedding and not qdrant and not eval"` — **111/111 PASS** (29 deselected). corpus 보강 영향 0.

### Phase 2 부채

- Cart/Category/Payment controller 보강 (W11 의도적 빈 row 외 추가 시나리오)
- 비표준 명명 다양성 (cancelOrder, processCheckout 등)
- PaymentService / PaymentGateway 같은 더 깊은 chain (depth 5+)

## 10. D59 W7 부채 trigger — LLM label fallback 비율 ≥ 20% → num_ctx hotfix

**결정: validate_llm_output 의 fallback_count / total_labels 비율 모니터링. ≥ 20% 시 num_ctx 16K Modelfile (D17 가이드) 적용.**

### W11 token_budget trigger 패턴 확장

W11: `stopped_reason: token_budget ≥ 20%` → num_ctx hotfix
W12: `LLM label fallback ≥ 20%` → num_ctx hotfix

근거: chain 전체를 LLM 컨텍스트로 전달 → context 크기 chain 길이 비례. num_ctx 부족 시 label 잘림/환각 ↑ → fallback 비율 ↑.

```python
class GenerationMetadata(BaseModel):
    llm_calls: int
    backend_calls: int            # /callees traversal 횟수
    label_fallback_count: int     # validate 에서 fallback 처리된 label 수
    label_total_count: int        # LLM 보강 시도한 label 총 수
    label_fallback_rate: float    # fallback_count / total
    actual_max_depth: int
    truncated: bool
```

### 운영 모니터링

eval 측정 중 `label_fallback_rate` 분포 보고 ≥ 20% 발동 시:
1. ai-service `OLLAMA_CONTEXT_LENGTH=16384` env 박음
2. 또는 Modelfile `gemma4-e4b-16k` (D17 가이드 박힘) 적용
3. 재측정

## 11. 진행 체크리스트 (Task #1~#6 매핑)

### 진입 직전 게이트 (Task #3, ✅ 완료)

- [x] W4 backend interface 처리 확인 — JpaRepository 자체 resolve OK, but single-file 한계 발견 → W4 부채 PR 분리

### Task #2 — Corpus 보강 (✅ 완료)

- [x] w7_corpus 에 UserRepository/OrderRepository/EmailService stub 추가
- [x] UserDto/OrderDto stub (overload 매칭용)
- [x] 회귀 게이트 PASS (111/111)

### Task #1 — Design 문서 (현재, in_progress)

- [x] D51~D59 박음
- [x] § 1 본질 비교 표 (Phase 4 vs W11 vs W12)
- [x] 부록 A 충돌 해소 기록 (entry list, alt/loop)
- [x] § 11 진행 체크리스트 + 진입 직전 게이트

### Task #4 — Schema + Service + Router

- [ ] `schemas/sequence.py` — Request/Response + ChainEdge/MessageLabel/SingleDiagram/GenerationMetadata
- [ ] `services/spec/sequence_spec.py`:
  - [ ] backend `/call-graph` 호출 (multi-file resolve, W4 PR 의존)
  - [ ] backend `/callees/{fqId}` traversal (cycle 차단 + max_depth)
  - [ ] LLM label 생성 (chain context → message labels)
  - [ ] validate_llm_output (new participant/alt-loop 차단)
  - [ ] mermaid 합성 + markdown anchor
- [ ] `routers/spec.py` — `/api/spec/sequence` 추가

### Task #5 — Dataset + 테스트 + 측정

- [ ] `tests/eval/w12_dataset.json` — Tier 1/2/3 entry_points + 정답 chain edge set
- [ ] `tests/test_sequence_service_unit.py` — traverse/validate/render unit
- [ ] `tests/test_sequence_contract.py` — backend `/callees` 응답 contract
- [ ] `tests/test_sequence.py` — e2e (W4 PR 머지 후 실 backend)
- [ ] eval: chain_accuracy + chain_recall + label_fallback_rate 측정

### Task #6 — Memory + 운영 부채

- [ ] `project_outstanding_work.md` — D51~D59 박음 + "다음 시작점" W13 갱신
- [ ] `project_ai_helper.md` — Phase 5 W12 완료 (12/17 ~71%)
- [ ] 캐리오버 부채: alt/loop Phase 2, 자유 entry Phase 2, label_quality 정성 운영 데이터 후

### W4 의존성 (Task #5 e2e)

W12 e2e 측정은 backend multi-file resolve (W4 PR) 가 머지된 main 또는 W4 변경 cherry-pick 한 W12 branch 에서. unit 단계 (Task #4 schema/service traverse 로직) 는 W4 미의존.

## 12. 후속 진입

- **W13 컴포넌트 설계서** — Phase 5 종료. 시퀀스 (W12) 와 다른 정적 구조 산출물. 패키지/모듈 의존성 시각화.
- **W12 Phase 2 부채** (운영 데이터 후):
  - alt/loop/제어 흐름 (AST 기반 backend 확장)
  - Use case 자유 입력 (`use_case: str` → agent 가 entry 추론)
  - label_quality 정성 평가
  - PaymentService 같은 더 깊은 chain corpus

## 부록 A — 충돌 해소 기록

### A.1 Entry point 갯수 + 산출물 단위

- **사전 박음** (첫 turn 답변): `list[fqId]` N개 + 통합 markdown
- **자료 결론** (병행 review): `entry_point: str` 1개 + 다이어그램 1개
- **충돌 해소**: **request 는 list 지원 (N=1 가능), 산출물 본질은 entry 별 분리** (자료의 일반화)
- **근거**:
  - 자료 결론 본질 맞음 — Mermaid sequenceDiagram 은 한 흐름용 도구, 통합 시 시간 축 깨짐
  - 단 request 가 list 면 N=1 도 자연, N개 시 1 호출 (UX 친화)
  - 산출물은 entry 별 분리 — markdown 안에 N 코드 블록 + anchor (W8/W9/W10/W11 통합 패턴 부분 재사용)

### A.2 LLM 보강 스코프 (alt/loop)

- **사전 박음**: message label + alt/loop group hint
- **자료 결론**: message label only, alt/loop Phase 2 부채
- **충돌 해소**: **자료 결론 채택 — message label only**
- **근거**:
  - alt/loop 은 W4 call_edges 정형 truth 밖 (caller body AST 필요) → 환각 영역
  - validate_llm_output 가능 영역 (Phase 4 화이트리스트 정신) 위반 — alt/loop 은 validate 불가
  - W8 D25 정신 일관 ("use_case/business_rule 환각 위험으로 제외")
  - 1차 가치 검증은 호출 순서 시각화로 충분, alt/loop 은 한 단계 더

### A.3 W4 부채 처리 시점

- **사전 박음**: W4 multi-file 미지원이 W12 game gate 일 줄 모름
- **진입 직전 게이트 결과**: W4 single-file 한계 발견 → cross-file 호출 unresolved → chain depth ≤ 1 → W12 본질 검증 실패
- **충돌 해소**: **W4 부채 PR 별 분리** (옵션 C — 기존 `/call-graph` 입력 sources: List<String> 으로 교체, breaking)
- **근거**:
  - W12 본질 = chain depth ↑, multi-file resolve 의존
  - W4 부채 #13 (D3-c) 가 결국 풀려야 — W12 진입이 자연 trigger
  - W12 진입과 별 PR 로 분리 = 관심사 분리, review 명확
- **결과**: branch `feat/w4-multifile-callgraph` (commit 38d39e7) push. unit 18/18 + IT 3/3 + spotless PASS.

## 부록 B — 산출물 예시 (Tier 3, createOrder)

```markdown
# 시퀀스 다이어그램

## 목차
- [OrderController.createOrder](#ordercontroller-createorder)

## OrderController.createOrder

```mermaid
sequenceDiagram
    participant OrderController
    participant OrderService
    participant UserService
    participant UserRepository
    participant OrderRepository

    OrderController->>OrderService: createOrder(dto) [주문 생성 요청]
    OrderService->>UserService: findByEmail(email) [사용자 조회]
    UserService->>UserRepository: findByEmail(email) [DB 조회]
    OrderService->>OrderRepository: save(order) [주문 영속화]
```

### 메타데이터

- actual_depth: 4
- truncated: false
- LLM label fallback rate: 0.0% (4/4 통과)
```
