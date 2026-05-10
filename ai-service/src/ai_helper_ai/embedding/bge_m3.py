"""bge-m3 임베딩 모델 lazy loader (싱글톤).

W6-1A 결정사항:
- dense + sparse 2 mode 사용. ColBERT(multi-vec)는 영구 미채택 (비용 부담 + reranker 가 동일 역할 대체).
- 첫 호출 시 HuggingFace Hub 에서 모델 다운로드 (~2GB). 이후 ``~/.cache/huggingface`` 에 캐시.
- FP16 사용 — 메모리 절약, 임베딩 품질 영향 무시 가능 수준.
- 망분리 환경에서는 사전 다운로드된 모델 디렉토리를 ``BGE_M3_MODEL_PATH`` env 로 가리킬 것 (W17 영역).
"""

from __future__ import annotations

import os
import threading
from typing import Any

_DEFAULT_MODEL_ID = "BAAI/bge-m3"

_lock = threading.Lock()
_model: Any = None  # type: BGEM3FlagModel — 임포트 비용 회피용 Any


def get_model() -> Any:
    """싱글톤 lazy 로드. 첫 호출이 무거움(다운로드 + FP16 가중치 로드)."""
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is not None:  # double-checked locking
            return _model
        # FlagEmbedding 임포트는 lazy 로 — 모듈 import 만으로 torch 로딩 비용 회피.
        from FlagEmbedding import BGEM3FlagModel

        model_id_or_path = os.getenv("BGE_M3_MODEL_PATH", _DEFAULT_MODEL_ID)
        _model = BGEM3FlagModel(model_id_or_path, use_fp16=True)
        return _model


def reset_model_for_test() -> None:
    """테스트 격리용. 운영 코드는 호출하지 말 것."""
    global _model
    with _lock:
        _model = None
