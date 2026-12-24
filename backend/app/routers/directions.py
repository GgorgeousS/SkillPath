import logging
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..deps import db_error, get_pool, require_user
from ..services.direction_matcher import DirectionMatcher, MatchError, load_candidates

log = logging.getLogger("skillpath.api")
router = APIRouter()


# Несколько одинаковых ID считаются одним интересом при подборе.
class MatchIn(BaseModel):
    area_ids: List[int] = Field(max_length=50)


@router.post("/api/directions/match")
def match(
    body: MatchIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            directions = load_candidates(conn)
            areas = [r[0] for r in conn.execute("SELECT id FROM interest_areas").fetchall()]
    except Exception:
        log.exception("Database error")
        raise db_error()
    try:
        return {"directions": DirectionMatcher(directions, areas).match(body.area_ids)}
    except MatchError as e:
        raise HTTPException(status_code=422, detail=str(e))
