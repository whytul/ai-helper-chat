"""bge-reranker-v2-m3 cross-encoder 재정렬 — transformers 직접 사용.

W6-2 결정사항 (D10 / docs/eval/W6-2_design.md):
- D4 의 페어 모델 — bge-m3 임베딩 → bge-reranker-v2-m3 재정렬. 같은 BGE 시리즈, 다국어.
- **FlagEmbedding 의 FlagReranker 우회** — transformers 5.x 에서 옛 API(``prepare_for_model``)
  제거 → FlagEmbedding 1.4.0 의 reranker 코드와 충돌. bge-reranker-v2-m3 는 일반 HF
  cross-encoder 라 transformers 직접 호출이 가볍고 의존성 깔끔(HF 모델 카드 권장 사용법).
- 디바이스: CUDA 있으면 GPU + FP16, 없으면 CPU + FP32 (FP16 CPU 는 비효율·일부 op 미지원).
- 첫 호출 시 HuggingFace Hub 다운로드 (~568M). 이후 ``~/.cache/huggingface`` 캐시.
- 망분리: ``BGE_RERANKER_MODEL_PATH`` env 로 사전 다운로드 디렉토리 지정 (W17).
- 점수: ``single-logit classifier``. ``logits.view(-1).float()`` 로 flatten. raw logit 그대로
  반환(``normalize=False`` default) — sigmoid 정규화는 호출 측 선택(FlagReranker 의
  ``compute_score(normalize=True)`` 와 의미 호환).
"""

from __future__ import annotations

import logging
import os
import threading
from typing import Any

import torch

logger = logging.getLogger(__name__)

_DEFAULT_MODEL_ID = "BAAI/bge-reranker-v2-m3"
# bge-reranker-v2-m3 의 컨텍스트 상한 — 모델 카드 기준 8192 까지 가능하나 cross-encoder 비용
# 페어당 토큰 수^2. 512 가 운영 합리선(reranker 관행). 청크가 길면 청크 추출 단계에서 분할.
_MAX_LENGTH = 512

_lock = threading.Lock()
_model: Any = None  # AutoModelForSequenceClassification 인스턴스
_tokenizer: Any = None  # AutoTokenizer 인스턴스
_device: torch.device | None = None
_use_fp16: bool = False


def _select_device_and_dtype() -> tuple[torch.device, bool]:
    """CUDA 있으면 GPU+FP16, 아니면 CPU+FP32.

    FP16 on CPU 는 ARM/x86 대부분에서 비효율(소프트웨어 emulation) 또는 일부 op 미지원.
    조용히 폴백 + info 로깅 — 운영 환경에서 GPU 도입 여부 추적용.
    """
    if torch.cuda.is_available():
        return torch.device("cuda"), True
    logger.info(
        "reranker: CUDA 미가용 — CPU + FP32 로 로드 (FP16 CPU 비효율 회피)"
    )
    return torch.device("cpu"), False


def _load() -> tuple[Any, Any, torch.device]:
    """싱글톤 lazy 로드 — 첫 호출이 무거움(다운로드 + 가중치 로드)."""
    global _model, _tokenizer, _device, _use_fp16
    if _model is not None:
        return _model, _tokenizer, _device  # type: ignore[return-value]
    with _lock:
        if _model is not None:  # double-checked locking
            return _model, _tokenizer, _device  # type: ignore[return-value]

        # transformers 임포트는 lazy — 모듈 import 만으로 torch 로딩 비용 회피.
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        model_id = os.getenv("BGE_RERANKER_MODEL_PATH", _DEFAULT_MODEL_ID)
        device, use_fp16 = _select_device_and_dtype()

        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForSequenceClassification.from_pretrained(model_id)
        if use_fp16:
            model = model.half()
        model = model.to(device).eval()

        _model, _tokenizer, _device, _use_fp16 = model, tokenizer, device, use_fp16
        return _model, _tokenizer, _device


def get_model_id() -> str:
    """현재 사용 중인 모델 id/path — telemetry/디버깅용."""
    return os.getenv("BGE_RERANKER_MODEL_PATH", _DEFAULT_MODEL_ID)


@torch.inference_mode()
def compute_scores(
    pairs: list[tuple[str, str]],
    normalize: bool = False,
) -> list[float]:
    """페어 cross-encoder 점수 — single-logit classifier.

    Args:
        pairs: ``(query, passage)`` 튜플 리스트.
        normalize: True 면 sigmoid 통과 후 [0,1] (FlagReranker ``compute_score(normalize=True)``
            와 의미 동일). False 면 raw logit — 양수가 양성, 음수가 음성 의미.

    Returns:
        각 페어 점수 list (float). 입력 순서 유지.
    """
    if not pairs:
        return []
    model, tokenizer, device = _load()

    inputs = tokenizer(
        pairs,
        padding=True,
        truncation=True,
        max_length=_MAX_LENGTH,
        return_tensors="pt",
    )
    inputs = {k: v.to(device) for k, v in inputs.items()}
    # single-logit head: logits shape == [batch, 1]. view(-1) 로 [batch] 평탄화.
    logits = model(**inputs, return_dict=True).logits
    scores = logits.view(-1).float()
    if normalize:
        scores = scores.sigmoid()
    return scores.cpu().tolist()


def reset_model_for_test() -> None:
    """테스트 격리용. 운영 코드는 호출하지 말 것."""
    global _model, _tokenizer, _device, _use_fp16
    with _lock:
        _model = None
        _tokenizer = None
        _device = None
        _use_fp16 = False
