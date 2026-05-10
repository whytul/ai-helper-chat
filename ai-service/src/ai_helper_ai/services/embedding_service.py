"""bge-m3 임베딩 서비스 — dense + sparse 2 mode.

ColBERT(multi-vec) 는 영구 미채택 (D4 결정 2026-05-11).
"""

from __future__ import annotations

import asyncio

from ai_helper_ai.embedding.bge_m3 import get_model
from ai_helper_ai.schemas.embedding import EmbedRequest, EmbedResult


def _encode_sync(texts: list[str]) -> EmbedResult:
    model = get_model()
    # FlagEmbedding 의 encode 는 synchronous + GIL 오래 잡음 → 호출 측에서 to_thread.
    output = model.encode(
        texts,
        return_dense=True,
        return_sparse=True,
        return_colbert_vecs=False,  # ColBERT 미채택 (D4)
    )
    # output["dense_vecs"]: numpy.ndarray[batch, 1024]
    # output["lexical_weights"]: list[dict[str, float]] — key 는 token_id 의 str
    dense_list: list[list[float]] = output["dense_vecs"].astype(float).tolist()
    sparse_list: list[dict[int, float]] = [
        {int(tid): float(w) for tid, w in lex.items()} for lex in output["lexical_weights"]
    ]
    return EmbedResult(dense=dense_list, sparse=sparse_list)


async def embed(req: EmbedRequest) -> EmbedResult:
    # 모델 추론은 CPU/GPU bound 이고 GIL 점유 → asyncio event loop 막지 않게 별 스레드.
    return await asyncio.to_thread(_encode_sync, req.texts)
