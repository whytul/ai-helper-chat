# D9 — `/api/ask` 단순 RAG Prototype 디자인 결정

작성: 2026-05-12
상태: 완료 (코드·테스트 박힘)
관련: memory D9, `src/ai_helper_ai/{schemas,services,routers}/ask*`, `tests/test_ask*`

## 배경

W6-2 까지 인프라(인덱싱·검색·rerank·chat)가 갖춰진 시점. **W7 Agentic RAG 직전 단순 RAG endpoint** 를 두는 목적:

1. **이해관계자 가치 가시화** — 검색+LLM 답변 데모.
2. **A/B baseline** — W7 Agentic 효과를 단순 RAG 대비 측정 가능.
3. **인프라 wiring 검증** — 모든 서브시스템 한 endpoint 에서 연결 확인.

비용 작음 (~150줄). W7 늦춤 1일 수준.

## 1. API 설계

### `AskRequest`

| 필드 | 타입 | 기본값 | 의미 / 결정 근거 |
|---|---|---|---|
| `collection` | `str` | — | min_length=1 |
| `query` | `str` | — | min_length=1 |
| `top_k` | `int` | 5 | `ge=1, le=20`. LLM 컨텍스트 stuff 수 — 'lost in the middle' 회피 + 토큰 예산 안전선 |
| `rerank` | `bool` | `False` | W6-2 opt-in 원칙 일관 (아래 §2) |
| `filter` | `list[FilterCondition]` | `[]` | search endpoint 와 동일 시그니처 — API 일관성 (옵션 비교는 §6) |

### `Citation`

```python
class Citation(BaseModel):
    id: str
    text: str
    score: float
    retrieval_score: float | None = None  # W6-2 일관 — rerank on 시 RRF 원본, off 시 None
    payload: dict[str, Any] = Field(default_factory=dict)
```

### `AskResponse` — 6개 메타 **모두 항상 존재** (Optional 회피)

| 필드 | 타입 | 의미 |
|---|---|---|
| `answer` | `str` | LLM 원본 그대로 (환각 인용 포함 — 메타로 경고만, 본문 변경 X) |
| `citations` | `list[Citation]` | 검색된 전체 hits (reranker 통과 후 순서) |
| `chunks_in_context` | `list[str]` | LLM 이 실제로 본 청크 id (`citations` 의 정렬된 *prefix*) |
| `context_token_count` | `int` | 청크 본문 토큰 합 (system 프롬프트·query 제외) |
| `truncated` | `bool` | token budget 초과로 잘렸나 |
| `hallucinated_citations` | `list[int]` | 답변 본문의 `[N]` 인용 중 `1..len(chunks_in_context)` 범위 밖 인덱스 |

**왜 Optional 회피?** 클라이언트가 "키 부재" vs "빈 배열" 헷갈리지 않게 — 키는 항상 존재, 빈 값도 명시.

## 2. Rerank Default = `False` (W6-2 일관)

W6-2 design §2 의 opt-in 결정과 동일 이유:

1. **CPU 비용** — 매번 LLM 호출에 reranker 통과 시 추가 ~2초 (CPU FP32).
2. **안전한 롤아웃** — `/api/ask` 자체가 새 surface. rerank 와 동시 출시는 검증 분리 안 됨.
3. **A/B 자연성** — W7 Agentic vs 단순 RAG 비교 외에 D9 안에서도 rerank on/off 비교 가능.

→ 호출자 명시적 `rerank=True` 만 통과. settings 의 `rerank_default_on` 토글은 W7+ 사용 패턴 굳혀진 후.

## 3. top_k 설계 — Schema Sanity Bound vs Service Token Budget (두 레이어)

| 레이어 | 무엇 | 행위 |
|---|---|---|
| pydantic `ge=1, le=20` | API contract — 클라 비논리적 입력 차단 (예: `top_k=1000`) | 422 즉시 거부 |
| service token budget (env `ASK_CONTEXT_TOKEN_BUDGET`, default 8000) | 운영 정책 — LLM 컨텍스트 실제 한계 | 뒤쪽 청크 silently dropping + warning log |

W6-2 의 `rerank_candidates` 와 동일 패턴 (pydantic 절대선 vs service 운영 정책 분리). 차이점:
- `rerank_candidates`: 상한이 환경(CPU/GPU)별로 변함 → env-driven
- `top_k`: 상한이 LLM 컨텍스트 의미 한계라 환경 무관 → schema 박는 게 자연

### top_k=5 default 근거

- 청크 평균 200~500 토큰 → 5개 = 1~2.5K 토큰. system 프롬프트 + query + 응답 여유 충분.
- 'lost in the middle' 회피 — 너무 많은 청크는 LLM 답변 품질 ↓.
- search endpoint default 10 과 다른 이유: search 는 "탐색용 결과", ask 는 "답변 컨텍스트". 용도 다름.

## 4. Truncation = 단순 Prefix Slice

대안 비교:

| 안 | 동작 | 채택 |
|---|---|---|
| **A. 단순 prefix slice** | 정렬 순서대로 채우다 한도 도달 시점 자르고 그 이후 다 drop | ✅ |
| B. Greedy bin-packing | 한도 안에서 점수 순으로 보되 큰 청크는 skip, 작은 청크로 채움 | ❌ |

**A 채택 이유**:
- `chunks_in_context = citations[:N]` 패턴 자연 — 클라가 prefix 라고 가정 가능.
- ranking 순서 유지 — 디버깅 명확("N 이전은 들어감, 이후는 안 들어감").
- W6-2 의 단일 식·변경 금지선과 정신 일관(단순함이 운영 강점).
- B 는 reranker 점수 순서 깸 → "왜 4위가 누락?" 디버깅 부담.

**한계**: 큰 청크 1개 때문에 뒤쪽 작은 청크까지 다 잘림. 운영 측정 후 빈도 문제면 B 검토.

## 5. System 프롬프트 — Footnote Citation + "모른다" 지시

### 인용 형식

- **footnote `[1], [2]`** (사용자 옵션 b) — 청크 ID 미노출, 짧은 인덱스 사용.
- 인덱스 → ID 매핑: `chunks_in_context` 순서로 자연 매핑 (`[1] ↔ chunks_in_context[0]`).

**왜 청크 ID 미노출?**
- 자연 키 ID 예: `java_method:com.example.OrderService.createOrder(OrderDto)` — 매우 길고 콜론·괄호 포함.
- 작은 모델(`gemma4:e4b`) 이 긴 ID 재현 어려움 → 환각 위험 ↑.
- 토큰 비용 ↑.
- 짧은 footnote 인덱스가 환각 최소화·가독성·비용 모두 우수.

### 환각 검증 정책

`_validate_citations(answer, len(chunks_in_context))`:
- 답변에서 `\[(\d+)\]` 추출.
- `1..N` 범위 밖이면 환각 → `hallucinated_citations` 메타에 노출.
- **답변 본문은 LLM 원본 그대로** (투명성). 답변 제거 안 함 — 클라가 표시 정책 결정.

### "모른다" 지시 필수

system 프롬프트에 "주어진 청크에 없는 정보는 추측하지 말고 '주어진 문서에서 확인할 수 없습니다' 라고 답하세요" 박음. 빠지면 작은 모델이 일반 지식으로 답함 → 환각.

### 운영 튜닝

`ASK_SYSTEM_PROMPT` env 로 override 가능 (default 는 service 모듈 상수). W7 LangGraph 진입 시 분리 필요한지 재검토.

## 6. 빈 검색 결과 — LLM 호출 회피 + 고정 응답

```python
if not citations:
    return AskResponse(answer="주어진 문서에서 관련 내용을 찾을 수 없습니다.")
    # 다른 메타 필드는 default(빈 list / 0 / False) — Optional 회피 원칙 유지.
```

**이유**:
- LLM 비용·지연 0.
- 작은 모델이 system 의 "모른다" 지시 어겨 일반 지식으로 답할 위험 차단 — 환각 방어 결정적.
- 답변 톤 일관성: system 프롬프트의 "주어진 문서에서 확인할 수 없습니다" 와 *동일 문구* 사용.

## 7. 오픈 결정 (D11 / D12)

W6-2 와 동일하게 prototype 스코프 밖의 미래 결정은 결정 큐에 오픈 상태로 박음.

### D11 — 비동기/스트리밍 (오픈)

- prototype 은 동기 `AskResponse` buffered.
- v2 마이그레이션 시 **SSE + citations-first event 패턴** — 메타 이벤트로 citations·chunks_in_context 먼저 보내고 그 후 answer 토큰 스트림. UI 가 답변 본문 시작 전에 출처 표시 가능.
- 두 endpoint 분리(`/api/ask` 동기 / `/api/ask/stream` SSE) 또는 `?stream=true` 결정은 W7 진입 또는 실측정 후.

### D12 — 답변 캐싱 (오픈)

- prototype 미도입. schema 에도 `cache` 옵션 *미리 안 박음* — 미사용 옵션 사전 노출 회피 (CLAUDE.md 의 "기능 미리 박지 말 것" 원칙).
- 캐싱 도입 시 결정: 키(`collection, query, filter, top_k, rerank, system_prompt_version` 모든 변수), 저장소(Redis vs in-memory LRU), 만료, invalidation.
- 결정 시점: 운영 corpus 진입 + 반복 query 패턴 데이터 확보 시.

## 8. 운영 부채 — Ollama `num_ctx` 정합

`ASK_CONTEXT_TOKEN_BUDGET` default 8000 은 모델 카드 컨텍스트(gemma4:e4b 128K) 와 정합 ✅. 단:

- **Ollama 의 OpenAI 호환 API(`/v1/chat/completions`) 는 `num_ctx` 옵션 미지원.**
- Modelfile/env 미설정 시 Ollama default `num_ctx` (보통 2048~4096) 에 의해 LLM 측에서 컨텍스트 잘림.
- budget 8000 stuff 했는데 Ollama 가 2048 에서 자르면 system 프롬프트 손상 위험.

**운영 fix**: `OLLAMA_CONTEXT_LENGTH=16384` env 또는 Modelfile `PARAMETER num_ctx 16384`. docker-compose / 운영 setup 문서 진입 시점에 박을 것. 캐리오버 부채 목록 참조.

## 9. 테스트 커버리지

- **Unit** (`test_ask_service.py`, 7개): happy path / 빈 검색 LLM 회피 / truncation prefix slice / 환각 인덱스 추출 / rerank 플래그 전달 / [0] 환각 / 중복 정렬.
- **E2E** (`test_ask.py`, 3개): 실 인덱싱 + ask (citations·chunks_in_context·메타 형식 sanity) / unknown collection 400 / top_k 22 schema 422.
- chat·search·tokenizer 모킹 — 모델 없이 로직 검증.

## 10. 후속 진입

- **W7 Agentic RAG** — LangGraph + LLM tools (D7-A 결정대로 ai-service Python 측).
- 그 시점에 D11(스트리밍) 결정 + D9 prototype 의 답변 품질을 W7 Agentic 와 A/B 측정.
