# W6-2 Reranker A/B — bge-reranker-v2-m3 도입 효과

측정 일: 2026-05-12
데이터셋: `ai-service/tests/eval/dataset.json` (W6-1D 와 동일 — 20 청크 / 15 query)
디자인 결정: `docs/eval/W6-2_design.md`

## Setup

| 항목 | 값 |
|---|---|
| 임베딩 모델 | bge-m3 (FP16, dense 1024 + sparse) |
| Reranker | **bge-reranker-v2-m3** (cross-encoder, ~568M) |
| Reranker 구현 | transformers 직접 (`AutoModelForSequenceClassification` + `AutoTokenizer`) — FlagEmbedding 의 `FlagReranker` 는 transformers 5.x 호환 ❌ |
| 디바이스 | CPU + FP32 (macOS dev, CUDA 미가용 → 자동 폴백) |
| 벡터 DB | Qdrant 1.12.0 |
| 검색 | Query API prefetch dense+sparse → Fusion.RRF → reranker |
| `N` (reranker 입력 풀) | 40 = `top_k × 4` (default) |
| `prefetch_limit` | 160 = `N × 4` (fusion 압축비 4:1 유지) |
| Top-K | 10 |
| corpus 크기 | 20 청크 |
| query 수 | 15 (한국어 자연어) |

## Aggregate — baseline vs rerank

| Metric | Baseline (W6-1D) | W6-2 rerank | Δ |
|---|---|---|---|
| **Recall@10** | 0.9667 | **1.0000** | **+0.0333** |
| **nDCG@10**   | 0.8753 | **0.9404** | **+0.0650** |
| **MRR**       | 0.8467 | **0.9222** | **+0.0756** |

- **Recall@10 만점** — W6-1D 의 유일한 부분 회수("주문 조회 endpoint", 2-hop) 가 완전 회수로 회복.
- **MRR 가장 큰 폭 상승** (+0.0756) — top-1 정확도 개선이 reranker 의 핵심 가치.
- **nDCG 도 의미 있는 폭** (+0.0650) — 순서 정밀화 효과.

## Per query

`↑` rerank 가 개선 / `=` 동일 / `↓` 약한 회귀.

| Δ | Query | Recall | nDCG | MRR |
|---|---|---|---|---|
| = | 주문을 생성하는 메서드 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 주문 취소 처리 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| ↑ | **주문 조회 endpoint** | **0.50→1.00 (+0.50)** | **0.24→0.61 (+0.37)** | **0.20→0.50 (+0.30)** |
| = | 사용자 생성 API | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 이메일로 사용자 찾기 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 상품 검색 키워드 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 상품 가격 수정 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 주문 테이블 INSERT SQL | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | Order 엔티티 구조 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | User 엔티티의 컬럼 정의 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| = | 주문 할인 적용 로직 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |
| ↑ | 사용자 클래스 서비스 | 1.00→1.00 | 0.63→1.00 (+0.37) | 0.50→1.00 (+0.50) |
| ↑ | 주문 서비스 클래스 | 1.00→1.00 | 0.63→1.00 (+0.37) | 0.50→1.00 (+0.50) |
| ↓ | orders 테이블에서 id 로 조회 | 1.00→1.00 | 0.63→0.50 (-0.13) | 0.50→0.33 (-0.17) |
| = | 상품 엔티티 정의 | 1.00→1.00 | 1.00→1.00 | 1.00→1.00 |

## 관찰

### 어디서 가장 가치가 컸나

1. **2-hop 부분 회수 회복** ("주문 조회 endpoint") — W6-1D 에서 dense+sparse hybrid 만으로
   는 controller mapping 만 회수하고 같은 의도의 service method 청크를 top-10 밖으로 떨궜
   던 케이스. reranker 가 두 청크를 모두 top-10 으로 끌어올림. **운영 RAG 의 핵심 가치**:
   "사용자가 한 질문에 답하기 위해 필요한 여러 청크 모두 회수".
2. **의도 일치 top-1 정정** ("사용자 클래스 서비스" / "주문 서비스 클래스") — 사용자가
   class 청크를 찾는데 hybrid 가 method 를 먼저 회수하던 패턴이 reranker 로 class top-1
   로 교체. 코드 탐색 UX 직접 개선 영역.

### 회귀 케이스 1건 분석

"orders 테이블에서 id 로 조회" — mybatis stmt 가 top-1 이어야 하는데 reranker 가 service
method 쪽 선호 (nDCG -0.13). 가능한 원인:

- mybatis stmt 텍스트("SELECT ... FROM orders WHERE id = ?")가 SQL syntax 라 자연어 query
  와 어휘 일치도 낮음. reranker 가 자연어-자연어 매칭에 더 강함.
- 실 운영 코퍼스는 mybatis 청크에 XML 주변 컨텍스트(`<select id=... resultType=...>`)를
  같이 포함하면 매칭 좋아질 여지. 청크 추출 전략 영역.

dataset 가 20 청크 / 15 query 로 작아 통계적 신뢰 작음 — 실 코드베이스 평가는 Phase 4
시점 또는 운영 corpus 확보 후.

### 비용 / 지연

- 측정 환경: macOS dev, CPU + FP32 (M-series chip).
- 15 query × 40 후보 페어 × 모델 forward → 약 **40초 총** (모델 로드 ~5초 포함).
- query 당 평균 **~2초** (CPU). GPU 도입 시 십수 ms/페어 → 한 자릿수 ms 가능.
- 운영 가정: CPU 만으로는 사용자 대면 latency 부담. GPU 또는 lighter reranker(예:
  bge-reranker-base) 검토는 운영 진입 시점.

## 결론

- **reranker 도입 효과 분명** — 세 메트릭 모두 의미 있는 폭 상승. 특히 2-hop 회수와
  top-1 정밀화에서 큰 가치.
- **opt-in default 유지가 합리적** — 효과가 검증됐지만 비용/지연 영향은 GPU 결정 후. W7+
  에서 사용 패턴 굳히고 settings `rerank_default_on` 도입 검토 (D10 후속).
- **MAX_RERANK_CANDIDATES = 40 적정** — 본 측정에서 후보 풀 부족 신호 없음. GPU 도입 시
  60~80 으로 상향 검토 (지연 헤드룸 생기면 nDCG@10 추가 이득 가능성).

## 재현

```bash
docker compose up -d qdrant
cd ai-service
uv run pytest -m eval -v -s tests/test_evaluation.py
```

bge-m3 (~2GB) + bge-reranker-v2-m3 (~568M) 모델 첫 실행 시 다운로드. 이후 캐시
(`~/.cache/huggingface`).
