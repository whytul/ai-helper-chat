from contextvars import ContextVar

USER_ID_HEADER = "X-User-Id"
REQUEST_ID_HEADER = "X-Request-Id"

# TODO(security): remove DEV_DEFAULT_USER fallback when real authentication lands.
# See SECURITY_TODO.md at repo root. Intentionally insecure for early development only.
DEV_DEFAULT_USER = "dev"

user_id_var: ContextVar[str] = ContextVar("user_id", default=DEV_DEFAULT_USER)
request_id_var: ContextVar[str] = ContextVar("request_id", default="")


def get_user_id() -> str:
    return user_id_var.get()


def get_request_id() -> str:
    return request_id_var.get()
