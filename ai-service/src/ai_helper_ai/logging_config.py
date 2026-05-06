import logging

from ai_helper_ai.context import request_id_var, user_id_var


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.user_id = user_id_var.get() or "?"
        record.request_id = request_id_var.get() or "?"
        return True


def configure_logging(level: int = logging.INFO) -> None:
    fmt = "%(asctime)s %(levelname)-5s [user=%(user_id)s req=%(request_id)s] %(name)s - %(message)s"
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(fmt))
    handler.addFilter(_ContextFilter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
