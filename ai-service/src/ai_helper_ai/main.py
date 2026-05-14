from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from ai_helper_ai.config import settings
from ai_helper_ai.errors import install_exception_handlers
from ai_helper_ai.logging_config import configure_logging
from ai_helper_ai.middleware import RequestContextMiddleware
from ai_helper_ai.routers import (
    agent,
    ask,
    chat,
    dev,
    embedding,
    health,
    index,
    search,
    spec,
    sql_inference,
)
from ai_helper_ai.telemetry import setup_telemetry


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # startup — Qdrant 컬렉션 ensure (Flyway 패턴: 시작 시 코드 spec 적용).
    # 테스트나 Qdrant 가 미가용한 환경에서는 QDRANT_AUTO_ENSURE=false 로 우회.
    if settings.qdrant_auto_ensure:
        from ai_helper_ai.vectorstore.qdrant import ensure_collections

        ensure_collections()
    yield
    # shutdown — 별도 작업 없음.


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(title="ai-helper AI Service", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestContextMiddleware)
    install_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(sql_inference.router)
    app.include_router(embedding.router)
    app.include_router(index.router)
    app.include_router(search.router)
    app.include_router(ask.router)
    app.include_router(agent.router)
    app.include_router(spec.router)
    app.include_router(dev.router)
    setup_telemetry(app)
    return app


app = create_app()
