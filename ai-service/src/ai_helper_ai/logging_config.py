import logging

from opentelemetry import trace
from opentelemetry.trace import format_span_id, format_trace_id

from ai_helper_ai.context import request_id_var, user_id_var


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.user_id = user_id_var.get() or "?"
        record.request_id = request_id_var.get() or "?"

        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        if ctx is not None and ctx.is_valid:
            record.trace_id = format_trace_id(ctx.trace_id)
            record.span_id = format_span_id(ctx.span_id)
        else:
            record.trace_id = "?"
            record.span_id = "?"
        return True


def configure_logging(level: int = logging.INFO) -> None:
    fmt = (
        "%(asctime)s %(levelname)-5s "
        "[user=%(user_id)s req=%(request_id)s trace=%(trace_id)s span=%(span_id)s] "
        "%(name)s - %(message)s"
    )
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(fmt))
    handler.addFilter(_ContextFilter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
