from fastapi import APIRouter, HTTPException

from ai_helper_ai.schemas.sql_inference import SqlInferenceRequest, SqlInferenceResult
from ai_helper_ai.services import sql_inference_service

router = APIRouter(prefix="/api/infer", tags=["inference"])


@router.post("/sql", response_model=SqlInferenceResult)
async def infer_sql(req: SqlInferenceRequest) -> SqlInferenceResult:
    try:
        return await sql_inference_service.infer(req)
    except sql_inference_service.SqlInferenceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
