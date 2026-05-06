import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from ai_helper_ai.context import (
    DEV_DEFAULT_USER,
    REQUEST_ID_HEADER,
    USER_ID_HEADER,
    request_id_var,
    user_id_var,
)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        user_id = request.headers.get(USER_ID_HEADER) or DEV_DEFAULT_USER
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())

        user_token = user_id_var.set(user_id)
        request_token = request_id_var.set(request_id)
        try:
            response = await call_next(request)
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            user_id_var.reset(user_token)
            request_id_var.reset(request_token)
