"""RAG 검색 평가 메트릭 (W6-1D).

평가 입력: 한 query 마다 정답 청크 id list (relevant) + 시스템이 회수한 hit id list (retrieved, 점수순).
모든 메트릭은 query 1개 단위로 계산, 평균은 호출 측에서 (run-level summary).
"""  # noqa: E501

from __future__ import annotations

import math


def recall_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    """Recall@K — top-k 안에 들어온 정답 비율.

    relevant 가 비면 None 대신 0.0 (정의 불가지만 평균 산출 흐름 유지). 호출 측에서 빈 query 미포함이 좋음.
    """  # noqa: E501
    if not relevant:
        return 0.0
    top = set(retrieved[:k])
    hit = sum(1 for r in relevant if r in top)
    return hit / len(relevant)


def reciprocal_rank(retrieved: list[str], relevant: list[str]) -> float:
    """MRR 의 query 단위 값 — 첫 정답이 등장한 rank 의 역수. 정답 미회수면 0.0."""
    rel = set(relevant)
    for i, rid in enumerate(retrieved, start=1):
        if rid in rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    """nDCG@K — 정답에 binary relevance(1) 가정. graded relevance 는 W6-2 또는 W8 시점.

    DCG = Σ rel_i / log2(i+1), i 는 1부터.
    IDCG = 같은 개수의 정답이 top 부터 박혔을 때의 DCG (이상치).
    nDCG = DCG / IDCG. relevant 비면 0.0.
    """
    if not relevant:
        return 0.0
    rel = set(relevant)
    dcg = 0.0
    for i, rid in enumerate(retrieved[:k], start=1):
        if rid in rel:
            dcg += 1.0 / math.log2(i + 1)
    # 이상치 — 정답 개수만큼 top 에 박혔다고 가정.
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0
