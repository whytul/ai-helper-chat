"""재정렬 서비스 — bge-reranker-v2-m3 cross-encoder 점수 산출.

설계 (docs/eval/W6-2_design.md):
- 입력: query 1개 + candidates list[(id, text)]. retrieval_score 는 호출 측에서 별도 관리.
- 출력: list[float] — 입력 순서 보존(정렬은 호출 측에서).
- reranker 비용은 candidate 수(N)에만 의존. cross-encoder 라 페어당 forward pass.
- ``compute_scores`` 는 sync (torch.inference_mode + 모델 forward). 이벤트 루프 차단 회피용
  ``asyncio.to_thread`` 로 위임.
"""

from __future__ import annotations

import asyncio

from ai_helper_ai.reranker.bge_reranker_v2_m3 import compute_scores


async def rerank(query: str, candidates: list[tuple[str, str]]) -> list[float]:
    """후보 페어 점수 list 반환 — 입력 순서 그대로.

    Args:
        query: 검색 쿼리.
        candidates: ``(id, text)`` 튜플 리스트.

    Returns:
        각 후보의 reranker score (raw logit). 입력 candidates 순서 유지.
    """
    if not candidates:
        return []
    pairs = [(query, text) for _id, text in candidates]
    # compute_scores 는 sync — 모델 forward 비용이 가장 큼.
    return await asyncio.to_thread(compute_scores, pairs)
