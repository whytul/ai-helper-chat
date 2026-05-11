# W6-1D Baseline — bge-m3 dense+sparse hybrid (RRF, no reranker)

측정 일: 2026-05-11
데이터셋: `ai-service/tests/eval/dataset.json` (가상 SI 도메인 — 주문/사용자/상품)

## Setup

| 항목 | 값 |
|---|---|
| 임베딩 모델 | bge-m3 (FP16, dense 1024 + sparse) |
| 벡터 DB | Qdrant 1.12.0 (single binary, dev compose) |
| 검색 | Query API prefetch dense+sparse → Fusion.RRF |
| Prefetch limit | top_k × 4 |
| Top-K | 10 |
| Reranker | **없음** (W6-2 에서 bge-reranker-v2-m3 도입 후 비교) |
| corpus 크기 | 20 청크 (java_class 2, java_method 8, controller_mapping 4, mybatis_stmt 4, jpa_entity 3) |
| query 수 | 15 (한국어 자연어) |

## Aggregate

| Metric | Score |
|---|---|
| **Recall@10** | **0.9667** |
| **nDCG@10** | **0.8753** |
| **MRR** | **0.8467** |

## Per query

| Query | Recall@10 | nDCG@10 | MRR | 비고 |
|---|---|---|---|---|
| 주문을 생성하는 메서드 | 1.00 | 1.00 | 1.00 | |
| 주문 취소 처리 | 1.00 | 1.00 | 1.00 | |
| 주문 조회 endpoint | 0.50 | 0.24 | 0.20 | **부분 회수** — findById service method 미회수, controller mapping 만 회수 |
| 사용자 생성 API | 1.00 | 1.00 | 1.00 | |
| 이메일로 사용자 찾기 | 1.00 | 1.00 | 1.00 | |
| 상품 검색 키워드 | 1.00 | 1.00 | 1.00 | |
| 상품 가격 수정 | 1.00 | 1.00 | 1.00 | |
| 주문 테이블 INSERT SQL | 1.00 | 1.00 | 1.00 | |
| Order 엔티티 구조 | 1.00 | 1.00 | 1.00 | |
| User 엔티티의 컬럼 정의 | 1.00 | 1.00 | 1.00 | |
| 주문 할인 적용 로직 | 1.00 | 1.00 | 1.00 | |
| 사용자 클래스 서비스 | 1.00 | 0.63 | 0.50 | class 가 top 1 안 — method 가 먼저 회수 |
| 주문 서비스 클래스 | 1.00 | 0.63 | 0.50 | 위와 동일 |
| orders 테이블에서 id 로 조회 | 1.00 | 0.63 | 0.50 | mybatis stmt 가 top 1 안 — service method 가 먼저 |
| 상품 엔티티 정의 | 1.00 | 1.00 | 1.00 | |

## 관찰

- **15/15 query 중 14개 완전 회수** (Recall@10=1.0). 작은 corpus + 명확 한국어 query 조합이라 baseline 이 높게 나옴.
- **nDCG 가 Recall 보다 낮은 케이스 = top-K 안엔 들지만 1위 아님**. 사용자 의도가 class/stmt 인데 method 가 더 강하게 회수되는 패턴. reranker 가 정밀화할 영역.
- **유일한 부분 회수** ("주문 조회 endpoint"): 한 query 가 두 청크(controller + service)를 동시에 가리키는데 controller 만 회수되고 service method 가 top 10 밖. dense+sparse 만으로는 같은 의도의 2-hop 관계 회수가 약함 — reranker 또는 query expansion 영역.

## 한계

- **corpus 너무 작음** (20 청크). 실 운영 corpus 는 수만~수십만 청크 — 그땐 noise·confusable 청크가 많아 점수 자연히 떨어짐. 이 baseline 은 *방법론 검증* 용. 실 코드베이스 평가는 W6-2 또는 Phase 4 시점.
- **query 가 단순한 한국어 1-2 단어**. 실제 사용자 의도는 더 복잡 + 모호한 표현 다수. 노이즈 query 추가 검토.
- **정답이 binary relevance** (1 청크 = 정답 / 아님). graded relevance(완전 정답 / 부분 / 무관) 는 평가 정밀도 더 높음. W6-2 또는 W8 도입 검토.

## W6-2 Reranker A/B 시 비교 기준

이 baseline 점수와 같은 데이터셋·동일 설정에서 bge-reranker-v2-m3 통과 후 비교:

| Metric | Baseline (W6-1D) | W6-2 reranker | Δ |
|---|---|---|---|
| Recall@10 | 0.9667 | TBD | TBD |
| nDCG@10 | 0.8753 | TBD | TBD |
| MRR | 0.8467 | TBD | TBD |

reranker 의 가치는 특히 **nDCG / MRR 향상**에서 보일 것 — Recall@10 은 이미 높아 헤드룸 작음. "주문 조회 endpoint" 같은 2-hop 부분 회수가 reranker 로 회복되는지가 핵심.

## 재현

```bash
docker compose up -d qdrant
cd ai-service
uv run pytest -m eval -v -s tests/test_evaluation.py
```

bge-m3 모델 첫 실행 시 ~2GB 다운로드. 이후 캐시 (`~/.cache/huggingface`).
