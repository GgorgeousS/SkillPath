"""Карта навыков и готовности (ПЛ4): статусы навыков, процент, динамика по истории, приоритетные пробелы."""

from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from . import assessments as asm
from .readiness import NoRequirements, ReadinessCalculator, Requirement

MAX_GAPS = 5

MASTERED, IN_PROGRESS, GAP, NOT_REQUIRED = "mastered", "in_progress", "gap", "not_required"

LAST_COMPLETED = """
    SELECT a.id, a.completed_at, a.directory_version
    FROM skill_assessments a JOIN statuses s ON s.id = a.status_id
    WHERE a.account_id = %s AND a.direction_id = %s
      AND s.entity_type = 'assessment' AND s.code = 'completed'
    ORDER BY a.completed_at DESC, a.id DESC
    LIMIT 1
"""

# Шаги, выполненные после последней завершённой оценки, в любых планах по направлению.
STEP_LEVELS = """
    SELECT ps.skill_id, MAX(ps.target_level)
    FROM plan_steps ps
    JOIN career_plans p ON p.id = ps.plan_id
    JOIN positions pos ON pos.id = p.position_id
    WHERE p.account_id = %s AND pos.direction_id = %s AND ps.done AND ps.done_at > %s
    GROUP BY ps.skill_id
"""

DIRECTION_SKILLS = """
    SELECT k.id, k.code, k.title, k.section, k.weight
    FROM skills k JOIN direction_skill ds ON ds.skill_id = k.id
    WHERE ds.direction_id = %s
    ORDER BY k.id
"""

DYNAMICS = """
    SELECT a.id, a.completed_at, a.readiness
    FROM skill_assessments a JOIN statuses s ON s.id = a.status_id
    WHERE a.account_id = %s AND a.direction_id = %s AND a.position_id = %s
      AND s.entity_type = 'assessment' AND s.code = 'completed'
    ORDER BY a.completed_at, a.id
"""


def merge_levels(assessed: Dict[int, int], from_steps: Dict[int, int]) -> Dict[int, int]:
    """ПЛ6: текущий уровень = max(уровень из оценки, targetLevel шагов, выполненных после неё)."""
    out = dict(assessed)
    for skill_id, level in from_steps.items():
        out[skill_id] = max(out.get(skill_id, 0), level)
    return out


def current_levels(conn, account_id: int, direction_id: int) -> Tuple[Optional[tuple], Dict[int, int]]:
    """Текущий уровень навыка («Правила расчёта», ПЛ6): последняя завершённая оценка и шаги, выполненные после неё."""
    last = conn.execute(LAST_COMPLETED, (account_id, direction_id)).fetchone()
    if not last:
        return None, {}
    rows = conn.execute("SELECT skill_id, level FROM assessment_answers WHERE assessment_id = %s", (last[0],)).fetchall()
    steps = conn.execute(STEP_LEVELS, (account_id, direction_id, last[1])).fetchall()
    return last, merge_levels(dict(rows), dict(steps))


def readiness_for(conn, account_id: int, direction_id: int, position_id: int,
                  calculator: Optional[ReadinessCalculator] = None) -> Optional[int]:
    """Готовность к позиции по текущим уровням (ПЛ6 включает ПЛ12)."""
    last, levels = current_levels(conn, account_id, direction_id)
    if not last:
        return None
    reqs = [Requirement(r[0], r[2], r[3]) for r in conn.execute(asm.REQUIREMENTS, (direction_id, position_id)).fetchall()]
    try:
        return (calculator or ReadinessCalculator()).calculate(levels, reqs)
    except NoRequirements:
        return None


def skill_status(level: int, required: int) -> str:
    if required == 0:
        return NOT_REQUIRED
    if level >= required:
        return MASTERED
    if level == 0:
        return GAP
    return IN_PROGRESS


# Для подсказок на карте учитываем и вес навыка, и число недостающих уровней.
def priority_gaps(skills: List[Dict[str, Any]], limit: int = MAX_GAPS) -> List[Dict[str, Any]]:
    """Пробелы l < r по убыванию вес × (r - l); при равенстве - обязательные, затем порядок справочника."""
    gaps = [s for s in skills if s["level"] < s["required_level"]]
    ranked = sorted(
        enumerate(gaps),
        key=lambda p: (-Decimal(str(p[1]["weight"])) * (p[1]["required_level"] - p[1]["level"]), not p[1]["mandatory"], p[0]),
    )
    out = []
    for _, s in ranked[:limit]:
        gap = s["required_level"] - s["level"]
        out.append({**s, "gap": gap, "priority": float(Decimal(str(s["weight"])) * gap)})
    return out


def build(conn, account_id: int, calculator: Optional[ReadinessCalculator] = None) -> Dict[str, Any]:
    direction_id, code, _ = asm._target(conn, account_id, lock=False)
    title = conn.execute("SELECT title FROM directions WHERE id = %s", (direction_id,)).fetchone()[0]
    position = conn.execute(asm.POSITION, {"d": direction_id, "a": account_id}).fetchone()
    in_progress = conn.execute(asm.CURRENT, (account_id, direction_id)).fetchone() is not None
    last, levels = current_levels(conn, account_id, direction_id)
    head: Dict[str, Any] = {
        "direction": {"code": code, "title": title},
        "position": {"code": position[1], "title": position[2]} if position else None,
        "in_progress": in_progress,
        "assessment": None,
        "readiness": None,
        "sections": [],
        "priority_gaps": [],
        "history": [],
    }
    if not last:
        return head

    reqs = {}
    if position:
        reqs = {r[0]: (r[3], r[4]) for r in conn.execute(asm.REQUIREMENTS, (direction_id, position[0])).fetchall()}
    skills = []
    for skill_id, skill_code, skill_title, section, weight in conn.execute(DIRECTION_SKILLS, (direction_id,)).fetchall():
        required, mandatory = reqs.get(skill_id, (0, False))
        level = levels.get(skill_id, 0)
        skills.append({
            "code": skill_code,
            "title": skill_title,
            "section": section,
            "weight": float(weight),
            "required_level": required,
            "mandatory": mandatory,
            "level": level,
            "status": skill_status(level, required),
            "_id": skill_id,
            "_weight": weight,
        })

    try:
        readiness: Optional[int] = (calculator or ReadinessCalculator()).calculate(
            levels, [Requirement(s["_id"], s["_weight"], s["required_level"]) for s in skills]
        )
    except NoRequirements:
        readiness = None

    clean = [{k: v for k, v in s.items() if not k.startswith("_")} for s in skills]
    sections: List[Dict[str, Any]] = []
    by_title: Dict[str, Dict[str, Any]] = {}
    for s in clean:
        sec = by_title.get(s["section"])
        if sec is None:
            sec = by_title[s["section"]] = {"title": s["section"], "skills": []}
            sections.append(sec)
        sec["skills"].append({k: v for k, v in s.items() if k != "section"})

    history = []
    if position:
        history = [
            {"id": i, "completed_at": at.isoformat(), "readiness": r}
            for i, at, r in conn.execute(DYNAMICS, (account_id, direction_id, position[0])).fetchall()
        ]
    return {
        **head,
        "assessment": {"id": last[0], "completed_at": last[1].isoformat(), "directory_version": last[2]},
        "readiness": readiness,
        "sections": sections,
        "priority_gaps": [{k: v for k, v in s.items() if k != "section"} for s in priority_gaps(clean)],
        "history": history,
    }
