import logging
from typing import Dict

from fastapi import APIRouter, Depends
from psycopg_pool import ConnectionPool

from ..deps import db_error, get_pool

log = logging.getLogger("skillpath.api")
# Render проверяет и запуск API, и доступность базы простым запросом SELECT 1.
router = APIRouter()


@router.get("/health")
def health(pool: ConnectionPool = Depends(get_pool)) -> Dict[str, str]:
    try:
        with pool.connection(timeout=5) as conn:
            conn.execute("SELECT 1")
    except Exception:
        log.exception("Health check failed")
        raise db_error()
    return {"status": "ok"}
