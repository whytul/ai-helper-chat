"""Phase 6 — 개발 보조 endpoint group (`/api/dev/*`).

W14 단위 테스트 자동 생성 (현재). 후속 (Phase 2 또는 다음 매듭): /javadoc, /review.
W15: /refactor, /impact.
"""

from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.test_generation import TestGenerationRequest, TestGenerationResponse
from ai_helper_ai.services.dev import test_generation

router = APIRouter(prefix="/api/dev", tags=["dev-assist"])


@router.post("/test-gen", response_model=TestGenerationResponse)
async def generate_test(req: TestGenerationRequest) -> TestGenerationResponse:
    """W14 — 단위 테스트 자동 생성 (JUnit 5 + AssertJ + Mockito).

    target_method_fq_id 와 java_sources 입력 → Mockito @Mock setup 자동 + LLM 시나리오 +
    backend parse 검증 (D70 d) 통과한 Java test source 응답.
    """
    try:
        return await test_generation.generate_unit_test(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
