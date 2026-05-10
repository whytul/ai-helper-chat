"""ai-service ↔ backend 공유 골든 픽스처 계약 테스트.

repo 루트 ``contracts/sql_inference/`` 의 JSON 파일을 pydantic 모델로
round-trip 시켜 스키마 drift 를 감지한다. 같은 파일을 backend 측
``SqlInferenceContractTest`` 가 Jackson 으로 검증 → 양방향 drift 차단.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_helper_ai.schemas.sql_inference import SqlInferenceRequest, SqlInferenceResult

# repo 루트 = .../ai-helper, 이 파일 = .../ai-helper/ai-service/tests/test_*.py
_CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts" / "sql_inference"


def _load(name: str) -> dict:
    return json.loads((_CONTRACTS_DIR / name).read_text(encoding="utf-8"))


def test_request_golden_round_trips_through_pydantic() -> None:
    golden = _load("request.golden.json")
    # validate → dump 라운드트립이 정확히 일치해야 함.
    # 골든에 없는 필드를 모델이 갖고 있으면 dump 결과에 추가 키가 생겨 mismatch.
    # 골든에 있는데 모델에 없으면(extra) pydantic 기본 ignore — 하지만 dump 에 안 나와 mismatch.
    parsed = SqlInferenceRequest.model_validate(golden)
    assert parsed.model_dump() == golden


def test_response_golden_round_trips_through_pydantic() -> None:
    golden = _load("response.golden.json")
    parsed = SqlInferenceResult.model_validate(golden)
    assert parsed.model_dump() == golden


@pytest.mark.parametrize("name", ["request.golden.json", "response.golden.json"])
def test_golden_file_present(name: str) -> None:
    # 파일 누락 시 명확한 에러 메시지를 위해 별도 가드.
    assert (_CONTRACTS_DIR / name).is_file(), f"missing golden fixture: {name}"
