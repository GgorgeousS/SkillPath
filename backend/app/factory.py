"""Сборка приложения FastAPI: пул БД, миграции, CORS, маршруты."""

from contextlib import ExitStack, asynccontextmanager
from typing import Optional

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from psycopg_pool import ConnectionPool

from . import config
from .migrate import apply_migrations
from .routers import admin, manage, assessments, auth, directions, directory, feedback, health, me, plans, skill_map
from .security import RateLimiter
from .services.resend import ResendSender


def create_app(database_url: Optional[str] = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Проверяем почтовые настройки один раз при старте, до обработки запросов.
        resend = config.resend_settings()
        # check: Neon закрывает соединения во время простоя
        pool = ConnectionPool(
            database_url or config.database_url(), min_size=1, max_size=5, open=False, check=ConnectionPool.check_connection
        )
        with ExitStack() as stack:
            stack.callback(pool.close)
            pool.open(wait=True, timeout=15)
            with pool.connection() as conn:
                apply_migrations(conn)
            app.state.pool = pool
            app.state.auth_mailer = None
            if resend:
                mail_client = stack.enter_context(httpx.Client(timeout=4.0, follow_redirects=False))
                app.state.auth_mailer = ResendSender(mail_client, resend)
            yield

    app = FastAPI(title="SkillPath API", version="3.0.0", lifespan=lifespan)
    app.state.limiter = RateLimiter()

    app.add_middleware(
        CORSMiddleware,
        # Без ALLOWED_ORIGINS разрешаем всё (удобно для разработки); в production задайте список.
        allow_origins=config.allowed_origins() or ["*"],
        allow_credentials=False,  # токен передаётся заголовком Authorization, куки не используются
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    for module in (health, auth, admin, manage, me, feedback, directory, directions, assessments, skill_map, plans):
        app.include_router(module.router)
    app.include_router(admin.jobs)
    return app
