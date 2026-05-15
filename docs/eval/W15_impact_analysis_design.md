# W15 — 변경 영향 분석 디자인 결정

작성: 2026-05-15
상태: 사전 디자인, 구현 진입 직전
관련: memory D75~D83, `src/ai_helper_ai/{routers/dev,services/dev/impact_analysis,schemas/impact_analysis}` + W4 callers + W7 search_code + W11 confidence 휴리스틱

## 1. 배경 / 본질 — Phase 6 종료점

가이드 W15 = Phase 6 마지막. **Agentic 기능 (NEW)**:
- 자율 리팩토링 ("패키지 정리해줘" → 코드 변경 plan + patch)
- **변경 영향 분석** + 자동 테스트 수정
- 버그 자동 수정 (Multi-step)

W14 패턴 답습 — 1차 가치 명확한 1 sub-feature 만, 나머지 Phase 2.

### Phase 6 W14/W15 분할 정신 일관

| | W14 | W15 |
|---|---|---|
| 가이드 sub-feature | 3개 (test/JavaDoc/리뷰) | 3개 (refactor/impact/bug-fix) |
| 채택 1 sub-feature | 단위 테스트 (D66 b) | **변경 영향 분석** (D75 b) |
| 채택 근거 | 검증 명확 (parse), 가치 ↑ | 정형 truth 강 (W4 callers), 가치 ↑ |
| 환각 영역 | test body | risk_level 평가 |
| 검증 | backend parse | caller_recall (자동) + risk sample 정성 |
| Phase 2 부채 | JavaDoc / 코드 리뷰 | 자율 리팩토링 / 버그 수정 / 자동 patch |

Phase 6 일관 패턴 = **1차 매듭 = 가치 명확 + 환각 영역 좁음 + 운영 안전 + 검증 가능**.

## 2. D75 스코프 — (b) 변경 영향 분석만

**결정: W15 1차 = 변경 영향 분석. 자율 리팩토링 + 버그 수정 Phase 2.**

### 분기 분석

| | 환각 위험 | 가치 명확성 | 1차 검증 |
|---|---|---|---|
| (a) 3 통째 | 높/중/높 (편차 큼) | 통일성 약 | 분리 측정 어려움 |
| **(b) 변경 영향 분석** | **중** | **SI 도메인 즉시 가치** | **W4 callers 자동** |
| (c) 자율 리팩토링 | 매우 큼 (전 코드베이스) | 추상적 | 운영 위험 ↑ |
| (d) 버그 자동 수정 | 큼 (모호 input) | 데모 친화 | 신뢰성 약 |

### (b) 핵심 가치

"이 메서드 시그니처 바꾸면 어디 깨질까" — SI 운영 흐름의 즉각 가치. W4 정형 truth (callers) 가 답의 80%+. LLM 은 위험도 평가 보강만 — 환각 영역 좁음.

## 3. D76 매핑 방식 — 정형 + Agentic 하이브리드 (search_code 직접 호출)

**결정: W4 callers BFS 정형 truth 위주 + W7 search_code tool 직접 호출 (1~2회) 보강.**

### 활용 방식 분기

| | 방식 | 부담 | 결정성 |
|---|---|---|---|
| (i) `agent_service.run` 통째 (W11 패턴) | tool loop + max_iterations | 큼 (loop 부담) | 약 |
| **(ii) `search_code` 직접 호출** | tool wrap, loop 우회 | **작음** | **강** |

### (ii) 채택 — D80 max_iterations N/A

W15 본질 = **W4 callers BFS 가 정답 set 의 80%+**. agent loop 자유 선택 부담 X.

```python
# 흐름
1. W4 callers BFS — target method 의 직접/간접 caller (depth=N) 식별
2. search_code 1회 호출 — target method 의 자연어 쿼리 ("UserService.findByEmail similar usage")
3. search_code 결과 중 W4 callers 안 잡힌 추가 코드 식별 (reflection / dynamic dispatch 같은 W4 영역 밖)
4. LLM 위험도 평가 — 각 caller 별 high/medium/low + rationale
5. confidence 휴리스틱 (W11 패턴 재사용) — depth/annotation/edge_count 기반
```

### Agentic 활용의 명확한 가치

- W4 callers 만 = "직접 호출 caller" — symbol-solver 한계 (reflection, dynamic dispatch, Spring DI proxy 등 못 잡음)
- search_code = "의미적으로 비슷한 코드" 추가 발견
- 두 신호 합쳐서 영향 범위 완전성 ↑

## 4. D77 출력 단위 — 분석 리포트만 (Markdown)

**결정: 영향 받은 caller list + 위험도 + 근거 + Mermaid graph (옵션). 자동 patch X.**

### D77 (a) vs (b) patch 모순

자료가 정확히 짚음:
- D75 (c) 자율 리팩토링 = patch 적용. 환각 위험으로 미커버.
- D77 (b) 자동 patch 도입 = D75 (c) 와 본질 같음 → 모순.
- **(a) 리포트만 채택** — 1차 가치 검증 + 운영 안전성.

### 출력 markdown 구조

```markdown
# 변경 영향 분석: {target_method_fq_id}

## 영향 요약

- 영향 받은 caller 수: 12
- 위험도 분포: high 2 / medium 5 / low 5
- 추가 발견 (search_code): 2 (W4 정형 truth 밖)

## 영향 받은 caller list

| Caller | Depth | 위험도 | Confidence | Rationale |
|---|---|---|---|---|
| UserController.signUp | 1 | high | 0.92 | production REST endpoint, 직접 호출 |
| OrderService.placeOrder | 2 | medium | 0.78 | cross-domain, fallback 가능 |
| ... |

## 호출 chain (Mermaid)

```mermaid
graph LR
    target[UserService.findByEmail]
    target --> UserController_signUp[UserController.signUp]
    target --> OrderService_placeOrder[OrderService.placeOrder]
    OrderService_placeOrder --> OrderController_create[OrderController.createOrder]
```

## 추가 발견 (search_code)
- com.example.user.UserAuditor.logUser — reflection 사용 (W4 정형 밖)
```

## 5. D78 위험도 표현 — enum + rationale + confidence (W11 패턴)

**결정: `risk_level: Literal["high", "medium", "low"]` + `rationale: str (max 80자)` + `confidence: float` (W11 휴리스틱 재사용).**

### Schema

```python
class ImpactRiskAssessment(BaseModel):
    risk_level: Literal["high", "medium", "low"]
    rationale: str = Field(max_length=80)  # LLM (validate)
    confidence: float = Field(ge=0.0, le=1.0)  # 휴리스틱 (LLM self-rate X)


class AffectedCaller(BaseModel):
    caller_fq_id: str           # 정형 truth (W4 callers)
    caller_short: str           # display
    depth: int                  # BFS depth from target (1=direct caller)
    edge_count: int             # 호출 횟수 (정형 truth)
    discovered_via: Literal["w4_callers", "search_code"]  # 발견 경로
    impact: ImpactRiskAssessment
```

### Confidence 휴리스틱 (W11 D45 패턴 답습)

```python
def compute_impact_confidence(
    depth: int,
    edge_count: int,
    discovered_via: str,
    caller_annotation: str | None,
) -> float:
    """4 신호 가중합. risk_level (LLM) 와 분리 — calibration 분석용 메타.

    - depth: 얕을수록 (depth=1 직접 호출) confidence ↑
    - edge_count: 많을수록 (반복 호출) confidence ↑
    - discovered_via: w4_callers(정형 truth) > search_code(보강)
    - caller_annotation: @Controller (production critical) > @Service > 기타
    """
    depth_signal = max(0.0, 1.0 - (depth - 1) * 0.2)  # depth=1→1.0, depth=5→0.2
    edge_signal = min(1.0, edge_count / 5.0)
    via_signal = 1.0 if discovered_via == "w4_callers" else 0.5
    annotation_signal = (
        1.0 if caller_annotation == "Controller"
        else 0.7 if caller_annotation == "Service"
        else 0.4
    )
    confidence = (depth_signal * 0.4 + edge_signal * 0.2 + via_signal * 0.2 + annotation_signal * 0.2)
    return max(0.0, min(1.0, confidence))
```

가중치 시작값 — 운영 측정 후 조정.

### 핵심 규칙 (W11 D45 정신 답습)

```
risk_level = LLM 출력 (정성 평가)
confidence = 휴리스틱 (정형 신호)
caller_recall accuracy = W4 callers 정형 truth 매칭

→ confidence 가중치 조정이 평가 결과 영향 X (별 path)
```

## 6. D79 LLM 보강 스코프 — risk_level enum + rationale 한 줄

**결정: risk_level 은 enum 강제 (자유 텍스트 X), rationale 는 max 80자 한 줄.**

### 정형 truth 영역 (환각 0)

- W4 callers BFS — 직접/간접 caller (depth)
- 호출 횟수 (edge_count)
- caller annotation (@Controller/@Service 등 W5 자산)
- target method signature (W3)

### LLM 영역 (환각 통제)

- **risk_level enum** — high/medium/low 만. validate 가 enum 외 값 차단
- **rationale** — 한 줄 자연어. validate 가 max_length 80 + new caller 도입 차단

### validate_llm_output

```python
def validate_impact_assessment(
    affected_callers: list[AffectedCaller],
    raw: list[dict],
) -> tuple[dict[str, ImpactRiskAssessment], int]:
    """raw → {caller_fq_id: assessment} map + fallback_count."""
    valid_callers = {c.caller_fq_id for c in affected_callers}
    valid_levels = {"high", "medium", "low"}
    result: dict[str, ImpactRiskAssessment] = {}
    fallback = 0

    for item in raw:
        cid = item.get("caller_fq_id", "")
        level = item.get("risk_level", "")
        rationale = str(item.get("rationale", "") or "").strip()

        if cid not in valid_callers:
            fallback += 1
            continue
        if level not in valid_levels:
            fallback += 1
            continue
        if len(rationale) > 80:
            rationale = rationale[:80]
        result[cid] = ImpactRiskAssessment(
            risk_level=level,
            rationale=rationale,
            confidence=0.0,  # 휴리스틱 별 path 에서 박음
        )
    return result, fallback
```

## 7. D80 Agent 활용 깊이

**결정: search_code 직접 호출 1~2회 — agent loop 우회. max_iterations N/A.**

W7 의 agent_service.run 의 tool loop = 자유 선택. W15 본질 = 정형 truth 위주라 loop 불필요.

```python
async def _augment_with_search(target: str, w4_callers: set[str]) -> list[AffectedCaller]:
    """W4 callers 안 잡힌 추가 코드 발견. search_code 1회 호출."""
    query = f"{target.split('.')[-1]} usage"  # method 이름 + "usage"
    hits = await search_service.search(SearchRequest(
        collection="code_chunks",
        query=query,
        top_k=5,
        rerank=True,
    ))
    additional: list[AffectedCaller] = []
    for hit in hits.hits:
        # function_id 추출 → W4 callers 안 잡힌 것만 추가
        function_id = chunk_id_to_function_id(hit.id)
        caller_type = _fq_to_type(function_id)
        if caller_type not in w4_callers:
            additional.append(AffectedCaller(
                caller_fq_id=function_id,
                caller_short=function_id.rsplit(".", 1)[-1],
                depth=0,  # search_code 발견 = depth 추적 불가
                edge_count=0,
                discovered_via="search_code",
                impact=ImpactRiskAssessment(risk_level="medium", rationale="", confidence=0.0),
            ))
    return additional
```

### Phase 2 부채 — agent_service.run 통째 활용

- 복잡 시나리오 (multi-target 변경 영향, 의존성 중첩) 시 agent_service 패턴 도입 검토
- 1차는 단순 search_code 호출로 충분

## 8. D81 평가 metric

**결정: caller_recall (자동, W4 정형) + risk_level_accuracy (sample 정성, Phase 2).**

```python
class W15EvalMetrics:
    # 정형 영역 (자동, 환각 0)
    caller_recall: float        # 정답 caller / 추출 caller
    caller_precision: float     # 추출 caller 중 정답 비율
    f1: float

    # search_code 보강 효과 (자동)
    search_augment_count: int   # search_code 가 추가 발견한 caller 수
    search_augment_precision: float  # 추가 발견 중 의미 있는 비율 (Phase 2 정성)

    # LLM 영역 (calibration, sample 정성)
    risk_level_accuracy: float | None     # LLM 위험도 vs 정답 위험도 (Phase 2 sample)
    risk_calibration: dict | None         # 위험도별 confidence 분포 (Phase 2)
```

### 1차 측정 (자동)

- caller_recall / precision / f1 — w15_dataset.json 의 expected_callers 매칭
- search_augment_count — 단순 count

### Phase 2 측정 (정성, 라벨링 부담)

- risk_level_accuracy — 각 caller 의 정답 위험도 사람 라벨링 (sample 5~10개)
- 운영 데이터 후 — 실 변경 후 깨진 caller 의 위험도 distribution 측정

## 9. D82 Corpus — w7+w9 재사용 (W12 와 동일)

**결정: corpus 변경 X. w7+w9 의 caller chain (W12 의 callees 반대 방향) 활용.**

### Target method 후보 (Tier 별)

| Tier | target | 정답 callers (W4 multi-file resolve 가정) |
|---|---|---|
| 1 | UserValidator.validate | 1: UserService.createUser |
| 2 | UserService.createUser | 1: UserController.createUser |
| 3 | UserService.findByEmail | 2: UserController.findById, OrderService.createOrder (cross-domain) |

W12 의 fake_chains (callees BFS) 를 callers BFS 로 뒤집어 재사용 가능.

### W12 corpus 보강 자산 의존성

- UserRepository / OrderRepository / EmailService stub = W12 commit 5a929e8
- W15 branch (feat/phase5-w11 위) 에 미포함 → fake_callers 로 monkey-patch
- e2e 실측은 W4+W12 PR 머지 후

## 10. D83 Phase 2 부채

- (a) 자율 리팩토링 (`/api/dev/refactor`) — 환각 위험 매우 큼, 운영 검증 후
- (b) 버그 자동 수정 (`/api/dev/bug-fix`) — 모호 입력, 운영 데이터 후
- (c) 자동 patch 적용 — D77 (b) 모순 회피, 영구 보류
- (d) W14 test 수정 (변경 영향 받은 test 자동 수정) — W14 운영 검증 후
- (e) `agent_service.run` 통째 활용 (multi-target 변경 영향 등 복잡 시나리오)
- (f) risk_level 정답 라벨링 (sample → 풀세트)
- (g) 실 변경 후 깨진 caller 위험도 distribution 측정 (운영 데이터)

## 11. 진행 체크리스트 (Task #18~#22 매핑)

### 진입 직전 게이트

- [x] W4 부채 PR merged 검사 X (W12/W13/W14 패턴 — monkey-patch 우회)
- [x] `/api/analyze/callers/{fqId}` W4 자산 (W4 단계 박힘) — backend monkey-patch
- [x] W14 의존 X (D77 c 미커버 = test 수정 옵션 안 함)

### Task #18 — Design 문서 (현재, in_progress)

- [x] D75~D83 박음
- [x] § 1 Phase 6 W14/W15 분할 정신
- [x] 부록 A 충돌 해소 (D77 b patch 모순, D76 i vs ii)

### Task #19 — Corpus 점검

- [ ] target method 후보 (UserValidator.validate / UserService.createUser / UserService.findByEmail)
- [ ] caller chain 깊이 검증 (정답 set 추출)
- [ ] 보강 X 예상

### Task #20 — Schema + Service + Router

- [ ] `schemas/impact_analysis.py`:
  - [ ] `AffectedCaller` (caller_fq_id, depth, edge_count, discovered_via, impact)
  - [ ] `ImpactRiskAssessment` (risk_level enum, rationale, confidence)
  - [ ] `ImpactAnalysisRequest` (target_method_fq_id, java_sources, max_depth)
  - [ ] `ImpactAnalysisResponse` (target, affected_callers, markdown, metadata)
  - [ ] `GenerationMetadata` (llm_calls, backend_calls, search_calls, callers_w4, callers_search, llm_fallback_used)
- [ ] `services/dev/impact_analysis.py`:
  - [ ] backend `/api/analyze/call-graph` 호출 (multi-file resolve)
  - [ ] backend `/api/analyze/callers/{fqId}` BFS (visited+max_depth) — W12 BFS 반대 방향
  - [ ] caller annotation 추출 (정규식 — W13 패턴 재사용)
  - [ ] search_code 직접 호출 (1회) — W4 안 잡힌 코드 보강
  - [ ] LLM risk_level 평가 (caller list 한꺼번에 1회)
  - [ ] validate_llm_output (enum/rationale max_length/new caller 차단)
  - [ ] confidence 휴리스틱 (W11 D45 패턴)
  - [ ] Markdown 합성 (요약 + 표 + Mermaid graph)
- [ ] `routers/dev.py` /impact 추가 (W14 routers/dev.py 위)

### Task #21 — Dataset + 테스트

- [ ] `tests/eval/w15_dataset.json` — Tier 1/2/3 target + expected_callers
- [ ] `tests/test_impact_analysis_service_unit.py` — BFS / validate / confidence 휴리스틱 unit
- [ ] `tests/test_impact_analysis.py` — e2e backend+search+LLM monkey-patch

### Task #22 — Memory + Commit + Push

- [ ] D75~D83 박음, "다음 시작점" Phase 7 W16
- [ ] Phase 6 종료 명시, 15/17 (~88%)
- [ ] 단일 commit + push `feat/w15-impact-analysis`

## 12. 후속 진입

- **Phase 7 W16** — UI / Spring Security 풀세트 / 산출물 버전 관리. Phase 7 = 운영화 (코드 산출물 X)
- **Phase 7 W17** — 성능 최적화 / 모니터링 / 사용자 피드백 / Native 배포
- **W15 Phase 2 부채** (운영 데이터 후):
  - 자율 리팩토링 + 버그 자동 수정 (Agentic NEW 의 마지막 sub-feature)
  - W14 test 자동 수정 (변경 영향 분석 결과 → W14 활용)
  - risk_level 정답 라벨링 + calibration 분석
  - 실 변경 후 깨진 caller distribution 측정

## 부록 A — 충돌 해소 기록

### A.1 D77 — (a) 리포트만 vs (b) 자동 patch

- **자료 짚음**: D75 (c) 자율 리팩토링 미커버였는데 D77 (b) patch 도입은 모순
- **결정**: (a) 리포트만 채택
- **근거**:
  - 자동 patch = 자율 리팩토링과 본질 같음 (코드 변경)
  - 운영 위험 ↑ (잘못된 patch 적용 시 시스템 깨짐)
  - 1차 가치 검증 = 정보 제공 ("어디 영향 받나") 으로 충분
  - 사용자 review 후 수동 적용 = 운영 안전성 ↑

### A.2 D76 — (i) `agent_service.run` 통째 vs (ii) `search_code` 직접 호출

- **자료 권장**: (i) W11 패턴 일관성 측면
- **내 권장**: (ii) 부담 ↓, 결정성 ↑
- **결정**: (ii) 채택
- **근거**:
  - W4 callers BFS 가 정답 set 의 80%+ — agent loop 자유 선택 부담 X
  - search_code 는 reflection / dynamic dispatch 같은 W4 정형 truth 밖 영역 보강만
  - 결정성 ↑ (eval 측정 안정)
  - 분량 ↓ (~600줄 안)
  - W11 패턴은 D75 (a) Agent 옵션 채택 시 적합 — W15 (b) 정형 + Agentic 하이브리드 와 다른 본질

### A.3 진입 직전 게이트 — W4 PR merged 요구

- **자료 명시**: W4 부채 PR merged 확인 진입 직전 필수
- **내 정정**: W12/W13/W14 와 같은 패턴 — monkey-patch 우회 가능
- **결정**: W4 PR merged 검사 X. unit/구현 = monkey-patch, e2e 실측 = W4 머지 후
- **근거**: W12/W13/W14 모두 W4 미머지 상태에서 진입 + 회귀 PASS 검증

### A.4 Branch 전략

- 결정: feat/phase5-w11 위 6번째 sibling 분기 (`feat/w15-impact-analysis`)
- 근거: W12/W13/W14 패턴 일관, W4 변경 미포함, e2e 실측 W4 머지 후

## 부록 B — 산출물 예시 (Tier 3 UserService.findByEmail)

```markdown
# 변경 영향 분석: com.example.user.UserService.findByEmail

## 영향 요약

- 영향 받은 caller 수: 2 (직접 1 + 간접 1)
- 위험도 분포: high 1 / medium 1 / low 0
- search_code 추가 발견: 0

## 영향 받은 caller list

| Caller | Depth | Discovered | 위험도 | Confidence | Rationale |
|---|---|---|---|---|---|
| OrderService.createOrder | 1 | w4_callers | high | 0.85 | cross-domain 직접 호출, fallback 없음 |
| OrderController.createOrder | 2 | w4_callers | medium | 0.72 | REST endpoint 간접 호출, 프레임워크 보호 |

## 호출 chain

```mermaid
graph LR
    target[UserService.findByEmail]
    target --> OS[OrderService.createOrder]
    OS --> OC[OrderController.createOrder]
```

## 메타

- W4 callers: 2
- search_code 보강: 0
- LLM calls: 1
- Backend calls: 3
```

W15 = Phase 6 종료 → 다음 Phase 7 운영화 (W16 UI/보안, W17 성능/배포).
