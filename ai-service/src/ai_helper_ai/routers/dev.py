"""Phase 6 — 개발 보조 endpoint group (`/api/dev/*`).

W15 변경 영향 분석 (현재 branch). W14 단위 테스트 자동 생성 (별 branch
feat/w14-test-generation) — main rebase 시 routers/dev.py 합쳐 둘 다 활성. 후속
(Phase 2): /javadoc, /review, /refactor, /bug-fix.
"""

from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.impact_analysis import (
    ImpactAnalysisRequest,
    ImpactAnalysisResponse,
)
from ai_helper_ai.services.dev import impact_analysis

router = APIRouter(prefix="/api/dev", tags=["dev-assist"])


@router.post("/impact", response_model=ImpactAnalysisResponse)
async def analyze_impact(req: ImpactAnalysisRequest) -> ImpactAnalysisResponse:
    """W15 — 변경 영향 분석 (W4 callers BFS + search_code 보강 + LLM 위험도).

    target_method_fq_id 와 java_sources 입력 → 영향 받은 caller list + 위험도(enum) +
    rationale + confidence(휴리스틱) + Markdown 리포트 (Mermaid graph 포함).
    자동 patch X (D77 a — 사용자 review 후 적용).
    """
    try:
        return await impact_analysis.analyze_impact(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
