"""Общие зависимости маршрутов: пул БД и текущий пользователь."""

import logging
from typing import Any, Callable, Dict, Optional, Tuple

from fastapi import Depends, Header, HTTPException, Request
from psycopg_pool import ConnectionPool

from .security import bearer_token, token_hash

log = logging.getLogger("skillpath.api")


def db_error() -> HTTPException:
    return HTTPException(status_code=503, detail="База данных недоступна")


def get_pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


def user_json(row: Tuple[Any, ...]) -> Dict[str, Any]:
    return {"id": row[0], "email": row[1], "name": row[2], "role": row[3]}


def user_by_token(pool: ConnectionPool, token: str) -> Optional[Tuple[Any, ...]]:
    with pool.connection(timeout=5) as conn:
        return conn.execute(
            """
            SELECT u.id, u.email, u.name, u.role, st.code
            FROM sessions s JOIN accounts u ON u.id = s.account_id JOIN statuses st ON st.id = u.status_id
            WHERE s.token_hash = %s AND s.expires_at > now()
            """,
            (token_hash(token),),
        ).fetchone()


# Берём аккаунт из сессии, чтобы клиент не мог выбрать чужой профиль по ID.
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
    if not row or row[4] == "deleted":
        raise HTTPException(status_code=401, detail="Сессия истекла, войдите снова")
    if row[4] == "blocked":
        raise HTTPException(status_code=403, detail="Учётная запись заблокирована")
    user = user_json(row)
    user["token"] = token
    return user


def require_role(*roles: str) -> Callable[..., Dict[str, Any]]:
    """Пускает только перечисленные роли: администратор в разделы контент-менеджера не проходит (ПР3)."""

    def check(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="Недостаточно прав")
        return user

    return check
