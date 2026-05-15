 from fastapi import APIRouter, HTTPException

  from ai_helper_ai.schemas.component import SpecComponentRequest, SpecComponentResponse
  from ai_helper_ai.schemas.crud_matrix import SpecCrudMatrixRequest, SpecCrudMatrixResponse
  from ai_helper_ai.schemas.erd import SpecErdRequest, SpecErdResponse
  from ai_helper_ai.schemas.sequence import SpecSequenceRequest, SpecSequenceResponse
  from ai_helper_ai.schemas.spec import SpecApiRequest, SpecApiResponse
  from ai_helper_ai.schemas.table import SpecTableRequest, SpecTableResponse
  from ai_helper_ai.services.spec import (
      api_spec,
      component_spec,
      crud_matrix,
      erd_spec,
      sequence_spec,
      table_spec,
  )

  router = APIRouter(prefix="/api/spec", tags=["artifact"])


  @router.post("/api", response_model=SpecApiResponse)
  async def generate_api(req: SpecApiRequest) -> SpecApiResponse:
      try:
          return await api_spec.generate_api_spec(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e


  @router.post("/erd", response_model=SpecErdResponse)
  async def generate_erd(req: SpecErdRequest) -> SpecErdResponse:
      try:
          return await erd_spec.generate_erd(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e


  @router.post("/table", response_model=SpecTableResponse)
  async def generate_table(req: SpecTableRequest) -> SpecTableResponse:
      try:
          return await table_spec.generate_table_spec(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e


  @router.post("/crud-matrix", response_model=SpecCrudMatrixResponse)
  async def generate_crud_matrix(req: SpecCrudMatrixRequest) -> SpecCrudMatrixResponse:
      try:
          return await crud_matrix.generate_crud_matrix(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e


  @router.post("/sequence", response_model=SpecSequenceResponse)
  async def generate_sequence(req: SpecSequenceRequest) -> SpecSequenceResponse:
      """W12 — entry_points 별 시퀀스 다이어그램 (Mermaid sequenceDiagram + LLM label)."""
      try:
          return await sequence_spec.generate_sequence_diagram(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e


  @router.post("/component", response_model=SpecComponentResponse)
  async def generate_component(req: SpecComponentRequest) -> SpecComponentResponse:
      """W13 — 컴포넌트 설계서 (domain × layer 매트릭스 + Mermaid graph LR + cross-domain)."""
      try:
          return await component_spec.generate_component_design(req)
      except ValueError as e:
          raise HTTPException(status_code=400, detail=str(e)) from e