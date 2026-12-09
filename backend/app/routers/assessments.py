import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..deps import db_error, get_pool, require_user
from ..services.assessments import LEVEL_MAX, LEVEL_MIN, NoDirection, UnknownSkill, get_current, save_answer

log = logging.getLogger("skillpath.api")
router = APIRouter(prefix="/api/assessments/current")

NO_DIRECTION = "Сначала выберите направление"


class AnswerIn(BaseModel):
    level: int = Field(ge=LEVEL_MIN, le=LEVEL_MAX)


@router.get("")
def current(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return get_current(conn, user["id"])
    except NoDirection:
        raise HTTPException(status_code=409, detail=NO_DIRECTION)
    except Exception:
        log.exception("Database error")
        raise db_error()


@router.put("/answers/{skill_code}")
def answer(
    skill_code: str, body: AnswerIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return save_answer(conn, user["id"], skill_code, body.level)
    except NoDirection:
        raise HTTPException(status_code=409, detail=NO_DIRECTION)
    except UnknownSkill:
        raise HTTPException(status_code=422, detail="Навык не входит в целевое направление")
    except Exception:
        log.exception("Database error")
        raise db_error()
