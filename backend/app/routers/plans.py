import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..config import today
from ..deps import db_error, get_pool, require_user
from ..services import assessments as asm
from ..services import plans as svc
from ..services.notifier import EmailNotifier
from ..services.plan_builder import DependencyCycle, InvalidOrder, InvalidPace, PlanBuilder

log = logging.getLogger("skillpath.api")
router = APIRouter(prefix="/api/plans")


class PlanIn(BaseModel):
    pace: int
    position: Optional[str] = Field(default=None, max_length=50)
    order: Optional[List[str]] = Field(default=None, max_length=200)  # коды навыков всех шагов (А4)


# Предпросмотр ничего не заменяет. При сохранении нужна явная команда на замену плана.
class SaveIn(PlanIn):
    replace: bool = False


class StepIn(BaseModel):
    done: bool


class RecalculateIn(BaseModel):
    pace: Optional[int] = None
    order: Optional[List[str]] = Field(default=None, max_length=200)  # коды невыполненных шагов (А4)
    dry_run: bool = False


def _error(status: int, code: str, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def _known_errors(e: Exception) -> HTTPException:
    if isinstance(e, InvalidPace):
        return _error(422, "invalid_pace", "Темп - от %d до %d часов в неделю" % (PlanBuilder.MIN_PACE, PlanBuilder.MAX_PACE),
                      field="pace", min=PlanBuilder.MIN_PACE, max=PlanBuilder.MAX_PACE)
    if isinstance(e, asm.NoDirection):
        return HTTPException(status_code=409, detail="Сначала выберите направление")
    if isinstance(e, svc.NoAssessment):
        return _error(409, "assessment_required", "Сначала пройдите оценку навыков")
    if isinstance(e, svc.UnknownPosition):
        return _error(422, "unknown_position", "Такой позиции нет в выбранном направлении")
    if isinstance(e, svc.NoActivePlan):
        return _error(409, "no_active_plan", "Нет активного плана - отмечать шаги и менять темп можно только в нём")
    if isinstance(e, svc.UnknownStep):
        return _error(404, "unknown_step", "Такого шага нет в плане")
    if isinstance(e, InvalidOrder):
        return _error(422, "invalid_order", e.message, reason=e.reason, skill=e.skill, other=e.other)
    if isinstance(e, DependencyCycle):
        log.error("Plan build failed: %s", e)
        return _error(500, "dependency_cycle", "В справочнике цикл зависимостей навыков - план построить нельзя. Сообщите в поддержку")
    log.exception("Database error")
    return db_error()


@router.post("/preview")
def preview(body: PlanIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.preview(conn, user["id"], body.position, body.pace, today(), order=body.order)
    except Exception as e:
        raise _known_errors(e)


@router.post("", status_code=201)
def save(
    body: SaveIn, background: BackgroundTasks,
    user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool),
) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            result = svc.save(conn, user["id"], body.position, body.pace, body.replace, today(), order=body.order)
    except svc.ActivePlanExists as e:
        raise _error(409, "active_plan_exists", "У вас уже есть активный план. Заменить его новым?", active_plan=e.active)
    except svc.AlreadyReady as e:
        raise _error(409, "no_gaps", "Вы уже готовы к этой позиции", position=e.position, next_position=e.next_position)
    except Exception as e:
        raise _known_errors(e)
    # Письма после фиксации плана и без ожидания (F5): ошибка почты не отменяет сохранение.
    background.add_task(svc.send_letters, EmailNotifier(pool), result.letters)
    return result.plan


@router.get("/active")
def active(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.active_or_legacy(conn, user["id"])
    except Exception:
        log.exception("Database error")
        raise db_error()


@router.put("/active/steps/{skill}")
def mark_step(skill: str, body: StepIn, user: Dict[str, Any] = Depends(require_user),
              pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.mark_step(conn, user["id"], skill, body.done, today())
    except Exception as e:
        raise _known_errors(e)


@router.patch("/active")
def recalculate(body: RecalculateIn, user: Dict[str, Any] = Depends(require_user),
                pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            return svc.recalculate(conn, user["id"], body.pace, body.order, today(), body.dry_run)
    except Exception as e:
        raise _known_errors(e)


@router.put("/active/tasks/{task_id}")
def mark_task(body: StepIn, task_id: int = Path(gt=0, le=9223372036854775807), user=Depends(require_user), pool=Depends(get_pool)):
    try:
        with pool.connection(timeout=5) as conn:
            return svc.mark_task(conn, user["id"], task_id, body.done, today())
    except Exception as e:
        raise _known_errors(e)
