import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from psycopg_pool import ConnectionPool

from ..deps import db_error, get_pool, require_user
from ..services import assessments as asm
from ..services import skill_map as svc

log = logging.getLogger("skillpath.api")
# Карта строится по данным текущего пользователя и его целевой позиции.
router = APIRouter()


@router.get("/api/skill-map")
def skill_map(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.build(conn, user["id"])
    except asm.NoDirection:
        raise HTTPException(status_code=409, detail="Сначала выберите направление")
    except Exception:
        log.exception("Database error")
        raise db_error()
