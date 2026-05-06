from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ai_helper_ai.context import REQUEST_ID_HEADER, request_id_var


def install_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = request_id_var.get() or ""
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": "request validation failed",
                "detail": exc.errors(),
                "request_id": request_id,
            },
            headers={REQUEST_ID_HEADER: request_id} if request_id else None,
        )
