from fastapi import FastAPI

from ai_helper_ai.errors import install_exception_handlers
from ai_helper_ai.logging_config import configure_logging
from ai_helper_ai.middleware import RequestContextMiddleware
from ai_helper_ai.routers import chat, embedding, health, sql_inference
from ai_helper_ai.telemetry import setup_telemetry


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="ai-helper AI Service", version="0.1.0")
    app.add_middleware(RequestContextMiddleware)
    install_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(sql_inference.router)
    app.include_router(embedding.router)
    setup_telemetry(app)
    return app


app = create_app()
