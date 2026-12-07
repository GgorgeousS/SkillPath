"""Общие зависимости маршрутов: пул БД и текущий пользователь."""

import logging
from typing import Any, Dict, Optional, Tuple

from fastapi import Depends, Header, HTTPException, Request
from psycopg_pool import ConnectionPool

from .security import bearer_token, token_hash

log = logging.getLogger("skillpath.api")


def db_error() -> HTTPException:
    return HTTPException(status_code=503, detail="База данных недоступна")


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


def user_json(row: Tuple[Any, ...]) -> Dict[str, Any]:
    return {"id": row[0], "email": row[1], "name": row[2]}


def user_by_token(pool: ConnectionPool, token: str) -> Optional[Tuple[Any, ...]]:
    with pool.connection(timeout=5) as conn:
        return conn.execute(
            """
            SELECT u.id, u.email, u.name
            FROM sessions s JOIN accounts u ON u.id = s.account_id
            WHERE s.token_hash = %s AND s.expires_at > now()
            """,
            (token_hash(token),),
        ).fetchone()


def require_user(
    authorization: Optional[str] = Header(default=None),
    pool: ConnectionPool = Depends(get_pool),
) -> Dict[str, Any]:
    token = bearer_token(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Требуется вход в аккаунт")
    try:
        row = user_by_token(pool, token)
    except Exception:
        log.exception("Database error")
        raise db_error()
    if not row:
        raise HTTPException(status_code=401, detail="Сессия истекла, войдите снова")
    user = user_json(row)
    user["token"] = token
    return user
