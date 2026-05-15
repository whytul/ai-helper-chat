# W6-2 Design — bge-reranker-v2-m3 도입 디자인 결정

작성: 2026-05-12
상태: 사전 디자인 (구현·측정 전)

W6-1 retrieval-only baseline 완료(W6-1D, Recall@10=0.9667 / nDCG@10=0.8753 / MRR=0.8467) 후 reranker 도입 단계. 측정 결과는 `W6-2_reranker_ab.md` 에 별도 기록.

## 1. 모델

- **bge-reranker-v2-m3** (cross-encoder, 568M params, 다국어).
- D4 결정의 페어 모델 — 같은 BGE 시리즈, bge-m3 와 임베딩·재정렬 일관성.
- 망분리 대응: `BGE_RERANKER_MODEL_PATH` env 로 사전 다운로드 경로 가리킬 수 있게.

### 구현 결정 — transformers 직접 사용 (FlagEmbedding 의 FlagReranker 우회)

- 1차 후보였던 `FlagEmbedding.FlagReranker` 는 transformers 5.x 와 호환 ❌ — FlagEmbedding
  1.4.0 의 reranker 코드(`encoder_only/base.py:147`)가 transformers 5.x 에서 제거된
  옛 API(`tokenizer.prepare_for_model`)를 호출 → `AttributeError`. PyPI 최신이 1.4.0
  이고 다른 reranker 클래스(`FlagLLMReranker` 등)는 decoder-only LLM 용이라 부적합.
- 대신 `transformers.AutoModelForSequenceClassification` + `AutoTokenizer` 로 직접 호출.
  bge-reranker-v2-m3 는 일반 HF cross-encoder 라 HF 모델 카드의 권장 사용법이 transformers
  직접 호출 — ~30 줄로 가능. FlagEmbedding 의존도가 bge-m3 임베딩(`BGEM3FlagModel` —
  dense+sparse 동시 추출이 핵심 가치) 으로만 집중되어 부채 분산.

구현 포인트 (`src/ai_helper_ai/reranker/bge_reranker_v2_m3.py`):

- **lazy singleton** — `_load()` 가 double-checked locking 으로 모델·토크나이저·디바이스
  한 번만 로드. bge-m3 와 동일 패턴.
- **CPU/GPU 자동 분기** — CUDA 있으면 GPU+FP16, 없으면 조용히 CPU+FP32 폴백 + info 로그.
  FP16 on CPU 는 비효율·일부 op 미지원이라 회피.
- **`max_length=512`** 명시 — bge-reranker-v2-m3 의 모델 카드 상 8192 가능하나
  cross-encoder 비용이 토큰 수²라 512 가 운영 합리선(reranker 관행).
- **`@torch.inference_mode()`** — `no_grad` 의 상위 호환(약간 더 가벼움).
- **single-logit classifier** — `logits.view(-1).float()` 로 [batch, 1] → [batch] 평탄화.
- **`normalize: bool = False`** — raw logit default(양수=양성, 음수=음성).
  `True` 면 sigmoid 통과 [0,1]. FlagReranker 의 `compute_score(normalize=True)` 와 의미 동일.

## 2. API 설계

`SearchRequest` 확장:

| 필드 | 타입 | 기본값 | 의미 |
|---|---|---|---|
| `rerank` | `bool` | `False` | reranker 통과 여부 (opt-in) |
| `rerank_candidates` | `int \| None` | `None` (→ `top_k × 4`) | reranker 입력 풀 크기 (= fusion output 절단 limit). 상한은 service env (§3) |

`SearchHit` 확장:

| 필드 | 타입 | 의미 |
|---|---|---|
| `score` | `float` | rerank on: reranker confidence / rerank off: RRF score |
| `retrieval_score` | `float \| None` | rerank on: RRF 원본 / rerank off: `None` |

### 결정 — Rerank default = `False` (opt-in)

W6-2 는 A/B 비교 단계라 명시 호출이 자연스러움. 운영 비용/지연 결정 전까지 default off. W7+ 사용 패턴 굳혀지면 settings 의 `rerank_default_on` 으로 토글 가능하게 후속.

### 결정 — Score 노출 = `score=rerank, retrieval_score 신규 필드`

대안 비교:

| 안 | 장단 |
|---|---|
| **score=rerank + retrieval_score 별도 필드** (채택) | 디버깅·평가에서 "rerank 가 얼마나 끌어올렸나" 즉시 확인 가능. 스키마가 자명. |
| score 만 (덮어쓰기) | 스키마 단순. 평가/디버깅 시 retrieval score 손실 — 인프라 메인이라 부적합. |
| `payload._retrieval_score` 에 박기 | `_`-prefix payload 는 "인덱싱 시점 사실" 의미 — 검색 시점 스코어 끼우면 의미 혼탁. ❌ |

## 3. Fusion 풀 / Reranker 입력 풀 크기 — 핵심 결정

### 단일 식

```
N = rerank_candidates if rerank else top_k
query_points limit = N                  # fusion output 절단
prefetch_limit     = N × 4              # dense·sparse 각 갈래의 후보 풀
```

- `rerank=False`: `N=top_k=10` → `prefetch=40, limit=10` (= W6-1D baseline 동일)
- `rerank=True`: `N=40` → `prefetch=160, limit=40` → reranker → top_k=10

### 왜 `prefetch_limit = N × 4` 인가 (변경 금지선)

> **Fusion 풀 ≫ Fusion output 이어야 RRF 의 본질이 살아남는다.**

RRF(Reciprocal Rank Fusion)는 dense·sparse 두 ranking 의 *상호 보완*을 활용한다. 각 ranking 의 상위 풀이 충분히 커야 "양쪽 list 에 일관되게 상위" 인 항목이 살아남고, 그 신호가 fusion output 의 정렬에 반영된다.

- **풀 = output (×1)**: dense top-N + sparse top-N 의 합집합이 그대로 output. RRF 가 사실상 "두 list 합집합 + 단순 정렬" 수준으로 약화.
- **풀 ≫ output (×4)**: 각 list 의 상위 4N 중 RRF score 상위 N 만 살아남음. 양쪽에 등장하는 항목·각 list 의 상위 항목이 적절히 섞임 — 이게 RRF 의 본질.

### 비용 부담 없음 — `prefetch_limit` 키우는 게 안전한 이유

| 비용 항목 | top_k×4=40 | N×4=160 | 차이 |
|---|---|---|---|
| Qdrant dense (HNSW) | top-40 | top-160 | ms 단위 차이, 코퍼스 수만~수십만 규모에서 무시 가능 |
| Qdrant sparse (inverted index) | top-40 | top-160 | 위와 동일 |
| Reranker 입력 풀 | — | N=40 (변동 없음) | reranker 비용은 `N` 에만 의존 |

reranker 비용(CPU FP16 페어당 ~50-150ms, 40 페어 → 2-6초) 은 `N` 에만 묶여 있으므로 `prefetch_limit` 을 키워도 영향 없음. 즉 fusion 압축비를 올리는 건 "공짜로 fusion 품질을 끌어올림".

### A/B 공정성

- W6-1D baseline 의 prefetch 배수(`top_k × 4 = 40`)와 단일 식이 정확히 일치. rerank off 경로는 baseline 과 식 자체가 같음.
- rerank on 경로도 동일한 fusion 압축비(4:1) 를 유지 → "fusion 풀 차이" 가 reranker 효과를 오염시키지 않음. Δ 가 순수하게 reranker 기여.

### 상한 / 기본값 — pydantic vs service 단 역할 분담

```python
# schema
rerank_candidates: int | None = Field(default=None, ge=1)   # 절대선만 (음수/0 거부)

# service
MAX_RERANK_CANDIDATES = int(os.getenv("MAX_RERANK_CANDIDATES", "200"))

def resolve_n(rerank, rerank_candidates, top_k):
    if not rerank:
        return top_k
    n = rerank_candidates if rerank_candidates is not None else top_k * _PREFETCH_MULTIPLIER
    if n > MAX_RERANK_CANDIDATES:
        raise ValueError(f"rerank_candidates={n} > server max {MAX_RERANK_CANDIDATES}")
    return max(n, top_k)  # 하한 정상화 (silent)
```

역할 분리 원칙:

| 레이어 | 검증 종류 | 행위 |
|---|---|---|
| pydantic (`ge=1`) | API contract — 절대 받으면 안 되는 값 (음수, 0) | 400 즉시 거부 |
| service env (`MAX_RERANK_CANDIDATES`) | 운영 정책 — 환경(CPU/GPU)별 합리적 상한 | 초과 시 `ValueError` → FastAPI handler 400 |
| service 정상화 (`max(n, top_k)`) | 무의미 조합 보정 (값 조합 자체가 비논리) | silent — 클라 실수 아님 |

근거:

- **상한 200 은 환경 가정값** — CPU FP16 기준 ~30초 응답 가드. GPU 도입 시 500~1000 합리적. 스키마에 박으면 환경 변경 시 클라이언트 재배포 트리거 — 정책과 contract 가 섞임.
- **silent clamp (`min(n, MAX)`) 회피** — 클라가 `300` 보내도 응답엔 안 표시되면 디버깅 함정 ("왜 reranker 가 300 후보 안 봤지"). `raise` 가 명확.
- **하한 `max(n, top_k)` 는 silent OK** — `rerank_candidates=5, top_k=10` 같은 무의미한 조합은 클라 실수가 아니라 값 조합 자체가 의미 없음. 조용히 정상화 가능.

기본값:

- `None` → `top_k × 4 = 40` (W6-1D baseline 의 prefetch 배수 그대로 옮김 — A/B 비교의 의미 일관).
- `MAX_RERANK_CANDIDATES` default 200 — CPU dev 기준. GPU 운영 시 env 로 상향.

### 운영 default 후속 결정 (D10 후속)

CPU dev 가정에서 40 으로 시작. GPU 도입 후 운영 측정(latency p95, nDCG/MRR 추가 이득)으로 60~80 까지 끌어올릴지 결정. 이 단계에선 미해결로 둠.

## 4. 평가 인프라 — A/B 측정

- `evaluation/runner.py` 가 `rerank` 옵션을 받음.
- pytest 의 eval 마커 테스트 1개에서 `rerank=False` / `rerank=True` 두 번 실행, 한 결과 묶음으로 리턴.
- 동일 corpus / query / 인덱싱 상태에서 측정 → 공정한 A/B.
- 결과는 `W6-2_reranker_ab.md` 에 W6-1D baseline 표 옆에 rerank 열·Δ 채워 기록.

## 5. 코드 주석 트리거 (박힘 완료)

`src/ai_helper_ai/services/search_service.py:47-51` 에 "변경 금지선" 주석 박혀 있음. 다음 사람이 무심코 `_PREFETCH_MULTIPLIER` 를 줄이지 않게:

> fusion 풀 ≫ fusion output 이어야 RRF 의 본질(dense·sparse 상호 보완) 산다. 풀 = output 이면 두 list 합집합 정렬 수준으로 약화. ×4 는 W6-1D baseline 의 배수와 일치 — rerank on 경로도 동일 압축비 유지해 A/B 공정성 보존(reranker 효과를 fusion 풀 차이가 오염 X). 변경 시 `docs/eval/W6-2_design.md` §3 참조 후 baseline 재측정 필요.
