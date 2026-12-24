import logging
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..deps import db_error, get_pool, require_user
from ..services import assessments as svc
from ..services.readiness import NoRequirements

log = logging.getLogger("skillpath.api")
# Текущая оценка хранит черновик ответов. Завершённые оценки доступны в истории.
router = APIRouter(prefix="/api/assessments")

NO_DIRECTION = "Сначала выберите направление"


class AnswerIn(BaseModel):
    level: int = Field(ge=svc.LEVEL_MIN, le=svc.LEVEL_MAX)


@router.get("/current")
def current(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.get_current(conn, user["id"])
    except svc.NoDirection:
        raise HTTPException(status_code=409, detail=NO_DIRECTION)
    except Exception:
        log.exception("Database error")
        raise db_error()


@router.put("/current/answers/{skill_code}")
def answer(
    skill_code: str, body: AnswerIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.save_answer(conn, user["id"], skill_code, body.level)
    except svc.NoDirection:
        raise HTTPException(status_code=409, detail=NO_DIRECTION)
    except svc.UnknownSkill:
        raise HTTPException(status_code=422, detail="Навык не входит в целевое направление")
    except Exception:
        log.exception("Database error")
        raise db_error()


@router.post("/current/complete")
def complete(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    # Любая ошибка откатывает транзакцию: ответы целы, оценка остаётся «Заполняется» (А4).
    try:
        with pool.connection(timeout=5) as conn:
            return svc.complete(conn, user["id"])
    except svc.NoDirection:
        raise HTTPException(status_code=409, detail=NO_DIRECTION)
    except svc.NoCurrent:
        raise HTTPException(status_code=409, detail="Нет незавершённой оценки")
    except NoRequirements:
        raise HTTPException(status_code=409, detail="Для позиции не заданы требования, обратитесь в поддержку")
    except svc.MissingMandatory as e:
        raise HTTPException(
            status_code=422,
            detail={"message": "Не заполнены обязательные навыки: %d" % len(e.codes), "missing": e.codes},
        )
    except Exception:
        log.exception("Readiness calculation failed")
        raise HTTPException(status_code=503, detail="Временная ошибка расчёта, ответы сохранены. Повторите расчёт")


@router.get("")
def history(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, List[Dict[str, Any]]]:
    try:
        with pool.connection(timeout=5) as conn:
            return {"assessments": svc.list_completed(conn, user["id"])}
    except Exception:
        log.exception("Database error")
        raise db_error()


@router.get("/{assessment_id}")
def one(assessment_id: int, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            data = svc.get_assessment(conn, user["id"], assessment_id)
    except Exception:
        log.exception("Database error")
        raise db_error()
    if data is None:
        raise HTTPException(status_code=404, detail="Оценка не найдена")
    return data
