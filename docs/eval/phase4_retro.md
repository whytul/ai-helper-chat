# Phase 4 회고 — W8/W9/W10 정착 패턴 + 누적 부채

작성: 2026-05-14
범위: Phase 4 산출물 1차 (W8 API 명세 / W9 ERD / W10 테이블 정의서) 완료 시점.

## 1. 정착된 패턴 — "정형 truth + LLM 보강 + 추적성"

W8 에서 처음 정립, W9/W10 에서 두 번 재사용으로 *안정 패턴* 으로 검증됨. 향후 W11+ 산출물에서도 기준으로 적용.

### 1.1 정형 추출 = absolute truth (W5 정신 일관)

- backend `/api/analyze/{controllers,entities}` 의 AST 정형 결과를 *그대로* schema 의 정형 필드로 매핑.
- LLM 은 정형 필드 *건드릴 수 없음* (LLM 입력 schema 가 보강 필드만 받음).
- 정형 vs LLM 모순 시 `validate_llm_output` 으로 LLM 부분 *통째* 무시 — 부분 합성 X.

### 1.2 LLM 보강 = 화이트리스트 스코프

| 산출물 | 보강 영역 | 제외 (환각 위험) |
|---|---|---|
| W8 | endpoint description / param_purpose | use_case / response_example / error_cases |
| W9 | entity description / relationship description | business_context |
| W10 | table description / column description | index_purpose / retention_policy |

원칙: **메서드명·필드명·어노테이션에서 추론 가능한 *명사구* 만**. 코드에 없는 정보(use case, 비즈니스 룰)는 환각 위험으로 미포함.

### 1.3 GenerationMetadata = 추적성 (W7 stopped_reason 패턴 확장)

3 산출물 모두 동일 구조:
- `backend_calls` / `llm_calls` (비용 추적)
- `llm_fallback_used: bool` (운영 health)
- `per_{controller,entity,table}_fallback: dict[str, str]` (어디서 왜 fallback)
- reason 표준값: `timeout / json_parse_error / inconsistent_with_struct / description_too_long / llm_error`

### 1.4 Markdown anchor 목차 (큰 산출물 네비게이션)

- ToC + 섹션별 anchor (GitHub auto-anchor 호환)
- W9 는 추가로 Mermaid (전체 시각) + relationship 의 anchor link (양방향 탐색)

### 1.5 내부 chaining (W10 신규)

- W10 이 W9 의 service 함수를 **모듈 속성 접근** (`erd_spec._call_backend_entities`) 으로 재사용 → monkey-patch 자동 반영. import alias 함정 회피.
- 산출물 간 의존성이 있을 때 (한 산출물의 정형 결과가 다른 산출물 입력) 자연스러운 패턴 — W11+ 의 매트릭스/시퀀스 등 *교차 정보* 산출물에서 재사용 예상.

## 2. 누적 부채 (Phase 7 직전 일괄 측정 계획)

### 2.1 운영 검증 부채 — **Phase 7 직전 일괄 측정 마일스톤 등록**

Phase 4 의 3 endpoint 모두 *통제된 가상 corpus* 로만 e2e 검증:
- W8: w7_corpus (controller 다양성 약함 — POST 만)
- W9: w9_corpus (5 entity, Tier 1~5 통제)
- W10: w9_corpus 재사용

**미검증 항목**:
- 실운영 Java project (1000+ entity / 100+ controller) scaling
- Markdown 산출물 크기 (수십 KB ↑ 가능성)
- LLM 비용 / 응답 시간 운영 실측
- 동시 요청 처리 (controller·entity 별 LLM 호출 fan-out)

**계획**: **Phase 7 (W16-17) 운영 진입 직전 일괄 측정 마일스톤**. Phase 5/6 산출물도 같은 부채 누적 예상 — 한 번에 측정해 운영 setup 결정 (LLM 모델 선택 / num_ctx / 동시성 한도 / 캐싱 도입 D12 여부).

측정 항목 (Phase 7 직전):
- 실 Java project (1~3개) 입력 → 응답 시간 p50/p95
- 산출물 크기 분포 (markdown 길이 / token 수)
- LLM fallback 비율 (per_*_fallback 분포)
- 동시 호출 시 latency
- num_ctx 충분성

### 2.2 Dataset 다양성 부채

- W7 corpus: multi-hop chain 위주 (Phase 5 W11 에서 controller × entity 매핑에 부분 활용 가능)
- W8 corpus: endpoint 다양성 부족 (POST 만)
- W9 corpus: Tier 1~5 통제 — column 다양성 약함 (대부분 String/Long)
- W10: w9_corpus 한계 그대로 상속

**W11 corpus 결정 (D44 영역)**: W7 corpus + W9 corpus *조합* 활용 — controller (W7) 가 entity (W9) 의 CRUD 호출 매핑. 새 corpus 신설은 W11 D44 결정 시 검토.

### 2.3 W7 캐리오버 부채 — W11 진입 전 부분 정리

W11 의 **Agentic RAG 적극 활용** 이 W7 의 부채 영향 표면화 가능:
- **Ollama num_ctx (운영 차단)** — W11 multi-tool 시나리오 컨텍스트 ↑ → 진입 전 점검 권장 (D58 작업)
- `asyncio.gather` (성능) — W11 에서 더 빈번한 tool 호출 시 직렬화 부담 ↑
- stopped_reason 모니터링 (가시성) — W11 운영 시 분포 추적 필요

→ **W11 진입 전 num_ctx 만 정리**. asyncio·모니터링은 Phase 7 일괄.

## 3. W11 진입 시 기준 (Phase 4 → Phase 5 변환점)

Phase 4 와 W11 의 본질 차이:

| | Phase 4 (W8~W10) | W11 (CRUD 매트릭스) |
|---|---|---|
| 입력 → 출력 | 결정적 변환 (정형 truth + 보강) | 추론적 매핑 (controller ↔ entity 의미 매칭) |
| 정답 | annotation 기반 명확 | 사람 판단 필요 (CRUD 의미 매핑 일관성 ↓) |
| LLM 역할 | description 보강 (환각 가드 강함) | 동적 매핑 추론 (환각 가능성 ↑) |
| 패턴 재사용 | chaining + 정형+보강 | agent 호출 (W7 재사용) 또는 정형 추출 (W8 패턴 확장) |

Phase 4 의 W8/W9/W10 패턴은 *그대로 적용 어려움*. W11 의 D43 (agent vs 정형 vs 하이브리드) 가 첫 분기점.

## 4. 향후 산출물 의사결정 가이드

향후 Phase 5/6 산출물 진입 시 빠른 결정 위한 기준:

1. **정형 추출 가능한가?** (backend annotation/AST 정형 데이터 충분)
   - 가능 → Phase 4 패턴 (정형 truth + LLM description 보강)
   - 부족 → Agent 활용 (W7 패턴) 또는 정형 추출 endpoint 신규 (backend 작업)
2. **다른 산출물 결과 활용?**
   - 활용 → 내부 chaining (W10 패턴)
   - 독립 → 신규 backend endpoint
3. **LLM 보강 스코프 화이트리스트** — description / purpose 만, 비즈니스 룰·use case 미포함
4. **Markdown 산출물 단위** — 통합 1개 + anchor ToC (W8/W9/W10 일관)
5. **GenerationMetadata 노출** — 추적성·운영 모니터링 결정적
