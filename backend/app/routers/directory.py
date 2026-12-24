import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, Response
from psycopg_pool import ConnectionPool

from ..deps import db_error, get_pool
from ..services.directory import load_directory

log = logging.getLogger("skillpath.api")
# Каталог общий для гостей и пользователей. Ответы ученика загружаются отдельно.
router = APIRouter()


@router.get("/api/directory")
def directory(response: Response, pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    # Доступен гостю (ГС3): каталог открыт без входа.
    try:
        with pool.connection(timeout=5) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            data = load_directory(conn)
    except Exception:
        log.exception("Database error")
        raise db_error()
    response.headers["Cache-Control"] = "public, no-cache"
    return data
