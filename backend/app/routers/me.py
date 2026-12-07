import json
import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Response
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from ..config import MAX_STATE_BYTES
from ..deps import db_error, get_pool, require_user

log = logging.getLogger("skillpath.api")
router = APIRouter(prefix="/api/me")


class StateIn(BaseModel):
    state: Dict[str, Any]


@router.get("")
def me(user: Dict[str, Any] = Depends(require_user)) -> Dict[str, Any]:
    return {"id": user["id"], "email": user["email"], "name": user["name"]}


@router.get("/state")
def get_state(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute("SELECT state, updated_at FROM user_state WHERE account_id = %s", (user["id"],)).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    if not row:
        return {"state": None, "updated_at": None}
    return {"state": row[0], "updated_at": row[1].isoformat()}


@router.put("/state")
def put_state(
    body: StateIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    if len(json.dumps(body.state, ensure_ascii=False)) > MAX_STATE_BYTES:
        raise HTTPException(status_code=413, detail="Слишком большой объём данных")
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                """
                INSERT INTO user_state (account_id, state, updated_at) VALUES (%s, %s, now())
                ON CONFLICT (account_id) DO UPDATE SET state = EXCLUDED.state, updated_at = now()
                RETURNING updated_at
                """,
                (user["id"], Jsonb(body.state)),
            ).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"updated_at": row[0].isoformat()}


@router.delete("", status_code=204, response_class=Response, response_model=None)
def delete_me(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> None:
    # Сессии и состояние удаляются каскадом; в обратной связи account_id обнуляется.
    with pool.connection(timeout=5) as conn:
        conn.execute("DELETE FROM accounts WHERE id = %s", (user["id"],))
