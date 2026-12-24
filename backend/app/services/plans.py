"""Карьерный план (ПЛ5, ПЛ6): данные для PlanBuilder из БД, показ, сохранение (А5), отметка шагов и пересчёт."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence

from .. import config
from . import daily_tasks
from .curriculum import material as topic_material
from .curriculum import section as topic_section
from . import assessments as asm
from .notifier import Account
from .plan_builder import (
    CareerPlan, Material, NoGaps, PlanBuilder, Position, SavedStep, Skill, SkillAssessment, SkillRequirement,
    forecast_date, is_lagging, lag_days,
)
from .skill_map import LAST_COMPLETED, readiness_for

MISSING_MATERIALS_KIND = "missing_materials"
PLAN_ACTIVATED_KIND = "plan_activated"


class NoAssessment(Exception):
    """Нет завершённой оценки по целевому направлению (предусловие ПЛ5)."""


class UnknownPosition(Exception):
    pass


class ActivePlanExists(Exception):
    """ПЛ5 А5: активный план уже есть, замена не подтверждена."""

    def __init__(self, active: Dict[str, Any]):
        super().__init__()
        self.active = active


class NoActivePlan(Exception):
    """ПЛ6: отмечать шаги и пересчитывать можно только активный план."""


class UnknownStep(Exception):
    pass


class AlreadyReady(Exception):
    """ПЛ5 А2 при сохранении: пробелов нет."""

    def __init__(self, position: Dict[str, Any], next_position: Optional[Dict[str, Any]]):
        super().__init__()
        self.position = position
        self.next_position = next_position


@dataclass
class Letter:
    to: Account
    subject: str
    text: str
    kind: str
    dedup_key: Optional[str] = None


@dataclass
class SaveResult:
    plan: Dict[str, Any]
    letters: List[Letter] = field(default_factory=list)


@dataclass
class Context:
    direction: Dict[str, Any]
    direction_id: int
    position: Position
    assessment: SkillAssessment


POSITION_BY_CODE = "SELECT id, code, title FROM positions WHERE direction_id = %s AND code = %s"
NEXT_POSITION = "SELECT id, code, title FROM positions WHERE direction_id = %s AND id > %s ORDER BY id LIMIT 1"

REQUIREMENTS = """
    SELECT k.id, k.code, k.title, k.section, k.weight, k.hours_per_level, r.required_level, r.mandatory
    FROM skill_requirements r
    JOIN skills k ON k.id = r.skill_id
    JOIN direction_skill ds ON ds.skill_id = k.id AND ds.direction_id = %s
    WHERE r.position_id = %s AND r.required_level > 0
    ORDER BY k.id
"""

PREREQUISITES = "SELECT skill_id, prerequisite_id FROM skill_prerequisite WHERE skill_id = ANY(%s)"

MATERIALS = """
    SELECT sm.skill_id, m.id, m.title, m.type, m.url, m.difficulty
    FROM skill_material sm
    JOIN materials m ON m.id = sm.material_id
    JOIN statuses s ON s.id = m.status_id
    WHERE sm.skill_id = ANY(%s) AND s.entity_type = 'material' AND s.code = 'published'
"""

# Активный план, а если его нет - последний выполненный (ПЛ6: выполненный план остаётся на экране прогресса).
PLAN = """
    SELECT p.id, p.created_at, p.assessment_id, p.pace, p.target_date, pos.code, pos.title, d.code, d.title,
           s.code, p.completed_at, pos.id, d.id
    FROM career_plans p
    JOIN statuses s ON s.id = p.status_id
    JOIN positions pos ON pos.id = p.position_id
    JOIN directions d ON d.id = pos.direction_id
    WHERE p.account_id = %s AND s.entity_type = 'plan' AND s.code = ANY(%s)
    ORDER BY s.code = 'active' DESC, p.created_at DESC, p.id DESC
    LIMIT 1
"""

LOCK_ACTIVE = """
    SELECT p.id, p.pace FROM career_plans p JOIN statuses s ON s.id = p.status_id
    WHERE p.account_id = %s AND s.entity_type = 'plan' AND s.code = 'active'
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT 1
    FOR UPDATE OF p
"""

PLAN_STEPS = """
    SELECT ps.id, ps.step_order, k.code, k.title, k.section, COALESCE(x.level, 0), ps.target_level, ps.labor_hours,
           ps.optional, ps.expected_result, ps.due_date, ps.done, ps.done_at, k.id
    FROM plan_steps ps
    JOIN skills k ON k.id = ps.skill_id
    LEFT JOIN assessment_answers x ON x.assessment_id = %s AND x.skill_id = ps.skill_id
    WHERE ps.plan_id = %s
    ORDER BY ps.step_order
"""

STEP_MATERIALS = """
    SELECT psm.plan_step_id, m.title, m.type, m.url, m.difficulty
    FROM plan_step_material psm JOIN materials m ON m.id = psm.material_id
    WHERE psm.plan_step_id = ANY(%s)
    ORDER BY m.difficulty, m.id
"""

CONTENT_MANAGERS = """
    SELECT a.id, a.email, a.name FROM accounts a JOIN statuses s ON s.id = a.status_id
    WHERE a.role = 'content_manager' AND s.entity_type = 'account' AND s.code = 'active'
    ORDER BY a.id
"""


def _pos(row) -> Dict[str, Any]:
    return {"code": row[1], "title": row[2]}


def load_context(conn, account_id: int, position_code: Optional[str], lock: bool = False) -> Context:
    direction_id, direction_code, _ = asm._target(conn, account_id, lock=lock)
    if position_code:
        pos = conn.execute(POSITION_BY_CODE, (direction_id, position_code)).fetchone()
        if not pos:
            raise UnknownPosition()
    else:
        pos = conn.execute(asm.POSITION, {"d": direction_id, "a": account_id}).fetchone()
        if not pos:
            raise UnknownPosition()
    last = conn.execute(LAST_COMPLETED, (account_id, direction_id)).fetchone()
    if not last:
        raise NoAssessment()
    levels = dict(conn.execute("SELECT skill_id, level FROM assessment_answers WHERE assessment_id = %s", (last[0],)).fetchall())

    rows = conn.execute(REQUIREMENTS, (direction_id, pos[0])).fetchall()
    ids = [r[0] for r in rows]
    prereq: Dict[int, set] = {i: set() for i in ids}
    for skill_id, pre_id in conn.execute(PREREQUISITES, (ids,)).fetchall():
        prereq[skill_id].add(pre_id)
    materials: Dict[int, List[Material]] = {i: [] for i in ids}
    for skill_id, mid, title, mtype, url, difficulty in conn.execute(MATERIALS, (ids,)).fetchall():
        materials[skill_id].append(Material(mid, title, mtype, url, difficulty))
    requirements = tuple(
        SkillRequirement(
            Skill(sid, code, title, section, weight, hpl, frozenset(prereq[sid]), tuple(materials[sid]), order),
            required, mandatory,
        )
        for order, (sid, code, title, section, weight, hpl, required, mandatory) in enumerate(rows)
    )
    title = conn.execute("SELECT title FROM directions WHERE id = %s", (direction_id,)).fetchone()[0]
    return Context(
        direction={"code": direction_code, "title": title},
        direction_id=direction_id,
        position=Position(pos[0], pos[1], pos[2], requirements),
        assessment=SkillAssessment(last[0], levels),
    )


def next_position(conn, direction_id: int, position_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute(NEXT_POSITION, (direction_id, position_id)).fetchone()
    return _pos(row) if row else None


def _material_json(m) -> Dict[str, Any]:
    return {"title": m.title, "type": m.type, "url": m.url, "difficulty": m.difficulty}


def plan_json(plan: CareerPlan, direction: Dict[str, Any]) -> Dict[str, Any]:
    code_of = {s.skill.id: s.skill.code for s in plan.steps}
    return {
        "id": None,
        "status": "draft",
        "created_at": plan.created_on.isoformat(),
        "assessment_id": plan.assessment_id,
        "direction": direction,
        "position": {"code": plan.position.code, "title": plan.position.title},
        "pace": plan.pace,
        "total_hours": plan.total_hours,
        "weeks": plan.weeks,
        "target_date": plan.target_date.isoformat() if plan.target_date else None,
        "daily_target_date": (plan.target_date - timedelta(days=1)).isoformat() if plan.target_date else None,
        "steps_done": 0,
        "custom_order": plan.custom_order,
        "steps": [
            {
                "order": s.order,
                "skill": {"code": s.skill.code, "title": s.skill.title, "section": s.skill.section},
                "level": s.level,
                "target_level": s.target_level,
                "labor_hours": s.labor_hours,
                "optional": s.optional,
                "prerequisites": sorted(code_of[p] for p in s.skill.prerequisites if p in code_of),
                "expected_result": s.expected_result,
                "due_date": s.due_date.isoformat() if s.due_date else None,
                "done": s.done,
                "materials": [_material_json(m) for m in s.materials],
            }
            for s in plan.steps
        ],
    }


def preview(conn, account_id: int, position_code: Optional[str], pace: int, today: date,
            builder: Optional[PlanBuilder] = None, order: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """ПЛ5 п. 1-8: план строится и показывается, ничего не сохраняется и писем нет."""
    builder = builder or PlanBuilder()
    builder.check_pace(pace)
    ctx = load_context(conn, account_id, position_code)
    try:
        plan = builder.build(ctx.assessment, ctx.position, pace, today, order)
    except NoGaps:
        return {
            "status": "ready",
            "position": {"code": ctx.position.code, "title": ctx.position.title},
            "next_position": next_position(conn, ctx.direction_id, ctx.position.id),
        }
    return {"status": "plan", "plan": plan_json(plan, ctx.direction)}


def _status_id(conn, code: str) -> int:
    return conn.execute("SELECT id FROM statuses WHERE entity_type = 'plan' AND code = %s", (code,)).fetchone()[0]


def save(conn, account_id: int, position_code: Optional[str], pace: int, replace: bool, today: date,
         builder: Optional[PlanBuilder] = None, order: Optional[Sequence[str]] = None) -> SaveResult:
    """ПЛ5 п. 9: план строится заново, активируется, профиль получает позицию и темп. Вызывать в одной транзакции."""
    builder = builder or PlanBuilder()
    builder.check_pace(pace)
    ctx = load_context(conn, account_id, position_code, lock=True)
    try:
        plan = builder.build(ctx.assessment, ctx.position, pace, today, order)
    except NoGaps:
        raise AlreadyReady(
            {"code": ctx.position.code, "title": ctx.position.title},
            next_position(conn, ctx.direction_id, ctx.position.id),
        )

    active = get_active(conn, account_id, today)
    if active and not replace:
        raise ActivePlanExists({"id": active["id"], "created_at": active["created_at"], "position": active["position"]})
    if active:
        conn.execute("UPDATE career_plans SET status_id = %s WHERE id = %s", (_status_id(conn, "archived"), active["id"]))

    plan_id = conn.execute(
        """
        INSERT INTO career_plans (account_id, assessment_id, position_id, pace, target_date, status_id)
        VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
        """,
        (account_id, plan.assessment_id, ctx.position.id, pace, plan.target_date, _status_id(conn, "active")),
    ).fetchone()[0]
    for step in plan.steps:
        step_id = conn.execute(
            """
            INSERT INTO plan_steps (plan_id, skill_id, step_order, expected_result, labor_hours, due_date, target_level, optional)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
            """,
            (plan_id, step.skill.id, step.order, step.expected_result, step.labor_hours, step.due_date,
             step.target_level, step.optional),
        ).fetchone()[0]
        for m in step.materials:
            conn.execute("INSERT INTO plan_step_material (plan_step_id, material_id) VALUES (%s, %s)", (step_id, m.id))
    conn.execute(
        "UPDATE accounts SET study_pace = %s, target_position_id = %s WHERE id = %s",
        (pace, ctx.position.id, account_id),
    )
    saved = get_active(conn, account_id, today)
    return SaveResult(saved, letters(conn, account_id, plan, saved))


def letters(conn, account_id: int, plan: CareerPlan, saved: Dict[str, Any]) -> List[Letter]:
    out: List[Letter] = []
    missing = plan.skills_without_materials
    if missing:
        managers = [Account(*r) for r in conn.execute(CONTENT_MANAGERS).fetchall()]
        for skill in missing:
            for cm in managers:
                out.append(Letter(
                    cm,
                    "SkillPath: нет материалов для навыка «%s»" % skill.title,
                    "Навык «%s» (%s) вошёл в карьерный план, но опубликованных материалов у него нет. "
                    "Добавьте материалы в базе знаний." % (skill.title, skill.code),
                    MISSING_MATERIALS_KIND,
                    "%s:%d" % (MISSING_MATERIALS_KIND, skill.id),
                ))
    user = conn.execute("SELECT id, email, name, reminders_on FROM accounts WHERE id = %s", (account_id,)).fetchone()
    if user and user[3]:
        first = saved["steps"][0]
        out.append(Letter(
            Account(user[0], user[1], user[2]),
            "SkillPath: карьерный план сохранён",
            "Позиция «%s», темп %d ч в неделю, шагов: %d. Первый шаг: %s. Прогнозируемая дата цели: %s."
            % (saved["position"]["title"], saved["pace"], len(saved["steps"]), first["skill"]["title"], saved["target_date"]),
            PLAN_ACTIVATED_KIND,
        ))
    return out


def send_letters(notifier, items: List[Letter]) -> None:
    for x in items:
        notifier.send(x.to, x.subject, x.text, x.kind, x.dedup_key)


def _load_plan(conn, account_id: int, statuses: Sequence[str], today: Optional[date]) -> Optional[Dict[str, Any]]:
    row = conn.execute(PLAN, (account_id, list(statuses))).fetchone()
    if not row:
        return None
    (plan_id, created_at, assessment_id, pace, target_date, pcode, ptitle, dcode, dtitle,
     status, completed_at, position_id, direction_id) = row
    today = today or config.today()
    conn.execute("SELECT id FROM career_plans WHERE id=%s FOR UPDATE", (plan_id,))
    steps = conn.execute(PLAN_STEPS, (assessment_id, plan_id)).fetchall()
    daily_tasks.ensure(conn, plan_id, pace, steps, today)
    tasks = daily_tasks.rows(conn, plan_id)
    tasks_left = sum(t[3] for t in tasks if not t[5])
    mats: Dict[int, List[Dict[str, Any]]] = {s[0]: [] for s in steps}
    for step_id, title, mtype, url, difficulty in conn.execute(STEP_MATERIALS, ([s[0] for s in steps],)).fetchall():
        mats[step_id].append({"title": title, "type": mtype, "url": url, "difficulty": difficulty})
    code_of = {s[13]: s[2] for s in steps}
    pre: Dict[int, List[str]] = {s[13]: [] for s in steps}
    for skill_id, pre_id in conn.execute(PREREQUISITES, (list(code_of),)).fetchall():
        if pre_id in code_of:
            pre[skill_id].append(code_of[pre_id])
    total = sum(s[7] for s in steps)
    pending = [s for s in steps if not s[11]]
    left = tasks_left / 60
    done = len(steps) - len(pending)
    active = status == "active"
    pending_due = [s[10] for s in pending]
    forecast = forecast_date(left, pace, today) if active else None
    step_codes = {s[0]: s[2] for s in steps}
    return {
        "id": plan_id,
        "daily_target_date": max(t[4] for t in tasks).isoformat() if tasks else None,
        "daily_progress": {
            "done": sum(t[5] for t in tasks), "total": len(tasks),
            "minutes_left": tasks_left,
            "percent": round(sum(t[3] for t in tasks if t[5]) * 100 / sum(t[3] for t in tasks)) if tasks else 0,
        },
        "daily_tasks": [
            dict(id=t[0], skill_code=step_codes[t[1]],
                 title=t[2], topic_url=topic_material(t[2]) if step_codes[t[1]] == 'javascript' else None,
                 topic_section=topic_section(t[2]),
                 minutes=t[3], date=t[4].isoformat(), done=t[5],
                 done_at=t[6].isoformat() if t[6] else None)
            for t in tasks
        ],
        "status": status,
        "created_at": created_at.isoformat(),
        "completed_at": completed_at.isoformat() if completed_at else None,
        "assessment_id": assessment_id,
        "direction": {"code": dcode, "title": dtitle},
        "position": {"code": pcode, "title": ptitle},
        "pace": pace,
        "total_hours": total,
        "weeks": -(-total // pace),
        "target_date": target_date.isoformat() if target_date else None,
        "steps_done": done,
        "progress": {
            "steps_done": done,
            "steps_total": len(steps),
            "percent": round(done * 100 / len(steps)) if steps else 0,
            "hours_left": round(left, 2),
            "forecast_date": forecast.isoformat() if forecast else None,
            "lag_days": lag_days(pending_due, today) if active else 0,
            "lagging": active and is_lagging(pending_due, today),
            "readiness": readiness_for(conn, account_id, direction_id, position_id),
        },
        "steps": [
            {
                "order": order,
                "skill": {"code": code, "title": title, "section": section},
                "level": level,
                "target_level": target,
                "labor_hours": hours,
                "optional": optional,
                "prerequisites": sorted(pre[skill_id]),
                "expected_result": result,
                "due_date": due.isoformat() if due else None,
                "done": is_done,
                "done_at": done_at.isoformat() if done_at else None,
                "materials": mats[step_id],
            }
            for step_id, order, code, title, section, level, target, hours, optional, result, due, is_done, done_at, skill_id
            in steps
        ],
    }


def get_active(conn, account_id: int, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    return _load_plan(conn, account_id, ("active",), today)


def get_current(conn, account_id: int, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    return _load_plan(conn, account_id, ("active", "completed"), today)


def _lock_active(conn, account_id: int):
    row = conn.execute(LOCK_ACTIVE, (account_id,)).fetchone()
    if not row:
        raise NoActivePlan()
    return row


def mark_step(conn, account_id: int, skill_code: str, done: bool, today: Optional[date] = None) -> Dict[str, Any]:
    """ПЛ6 markDone(): отметка в любом порядке; снять отметку можно, пока план активен; все шаги - план «Выполнен»."""
    plan_id, _ = _lock_active(conn, account_id)
    row = conn.execute(
        "SELECT ps.id FROM plan_steps ps JOIN skills k ON k.id = ps.skill_id WHERE ps.plan_id = %s AND k.code = %s",
        (plan_id, skill_code),
    ).fetchone()
    if not row:
        raise UnknownStep()
    conn.execute(
        "UPDATE plan_steps SET done = %s, done_at = CASE WHEN %s THEN COALESCE(done_at, now()) END WHERE id = %s",
        (done, done, row[0]),
    )
    conn.execute(
        "UPDATE daily_tasks SET done=%s, done_at=CASE WHEN %s THEN COALESCE(done_at,now()) END WHERE step_id=%s",
        (done, done, row[0]),
    )
    left = conn.execute("SELECT count(*) FROM plan_steps WHERE plan_id = %s AND NOT done", (plan_id,)).fetchone()[0]
    if left == 0:
        conn.execute(
            "UPDATE career_plans SET status_id = %s, completed_at = now() WHERE id = %s",
            (_status_id(conn, "completed"), plan_id),
        )
    return get_current(conn, account_id, today)


# Отметка меняет прогресс задания, связанного с ним навыка и всего плана.
def mark_task(conn, account_id, task_id, done, today):
    plan_id, pace = _lock_active(conn, account_id)
    task = conn.execute(
        """SELECT t.step_id FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id
           WHERE t.id=%s AND s.plan_id=%s""", (task_id, plan_id)
    ).fetchone()
    if not task:
        raise UnknownStep()
    conn.execute("UPDATE daily_tasks SET done=%s, done_at=CASE WHEN %s THEN COALESCE(done_at,now()) END WHERE id=%s",
                 (done, done, task_id))
    complete = conn.execute("SELECT bool_and(done) FROM daily_tasks WHERE step_id=%s", (task[0],)).fetchone()[0]
    conn.execute("UPDATE plan_steps SET done=%s, done_at=CASE WHEN %s THEN COALESCE(done_at,now()) END WHERE id=%s",
                 (complete, complete, task[0]))
    if not conn.execute("SELECT 1 FROM plan_steps WHERE plan_id=%s AND NOT done LIMIT 1", (plan_id,)).fetchone():
        conn.execute("UPDATE career_plans SET status_id=%s, completed_at=now() WHERE id=%s",
                     (_status_id(conn, "completed"), plan_id))
    return get_current(conn, account_id, today)


class _DryRun(Exception):
    def __init__(self, plan: Dict[str, Any]):
        super().__init__()
        self.plan = plan


def recalculate(conn, account_id: int, pace: Optional[int], order: Optional[Sequence[str]], today: date,
                dry_run: bool = False, builder: Optional[PlanBuilder] = None) -> Dict[str, Any]:
    """CareerPlan.recalculate(pace) (06-states): тот же план, выполненные шаги не меняются,
    невыполненные - в порядке order по правилам А4, сроки от сегодняшнего дня. dry_run - показать без сохранения."""
    builder = builder or PlanBuilder()
    plan_id, current_pace = _lock_active(conn, account_id)
    pace = current_pace if pace is None else pace
    builder.check_pace(pace)
    rows = conn.execute(PLAN_STEPS, (None, plan_id)).fetchall()
    ids = [r[13] for r in rows]
    pre: Dict[int, set] = {i: set() for i in ids}
    for skill_id, pre_id in conn.execute(PREREQUISITES, (ids,)).fetchall():
        pre[skill_id].add(pre_id)
    steps = [
        SavedStep(r[0], Skill(r[13], r[2], r[3], r[4], 0, 0, frozenset(pre[r[13]])), r[6], r[7], r[8], r[11], r[10])
        for r in rows
    ]
    new = builder.recalculate(steps, pace, today, order)
    try:
        with conn.transaction():
            conn.execute("UPDATE plan_steps SET step_order = step_order + 100000 WHERE plan_id = %s", (plan_id,))
            for i, st in enumerate(new, start=1):
                conn.execute("UPDATE plan_steps SET step_order = %s, due_date = %s WHERE id = %s", (i, st.due_date, st.id))
            target = max(st.due_date for st in new if not st.done)
            conn.execute("UPDATE career_plans SET pace = %s, target_date = %s WHERE id = %s", (pace, target, plan_id))
            conn.execute("UPDATE accounts SET study_pace = %s WHERE id = %s", (pace, account_id))
            daily_tasks.reschedule(conn, plan_id, pace, today)
            result = get_active(conn, account_id, today)
            if dry_run:
                raise _DryRun(result)
    except _DryRun as e:
        return e.plan
    return result


def has_legacy_plan(conn, account_id: int) -> bool:
    """Шаблонный план до 4.1 хранился только в user_state.state.plan (saved_at)."""
    row = conn.execute("SELECT state -> 'plan' ->> 'saved_at' FROM user_state WHERE account_id = %s", (account_id,)).fetchone()
    return bool(row and row[0])


def active_or_legacy(conn, account_id: int) -> Dict[str, Any]:
    plan = get_current(conn, account_id)
    return {"plan": plan, "legacy_plan": plan is None and has_legacy_plan(conn, account_id)}
