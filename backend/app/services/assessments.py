"""Оценка навыков (ПЛ3): незавершённая оценка, ответы (SAVE_ANSWER), завершение по F3 (ПЛ12) и история."""

from typing import Any, Dict, List, Optional, Tuple

from .readiness import ReadinessCalculator, Requirement

LEVEL_MIN, LEVEL_MAX = 0, 3

# FOR UPDATE по строке аккаунта: параллельные первые ответы не создадут две оценки.
TARGET_DIRECTION = """
    SELECT d.id, d.code, d.version
    FROM accounts a JOIN directions d ON d.id = a.target_direction_id
    WHERE a.id = %s
"""

CURRENT = """
    SELECT a.id, a.directory_version, a.created_at
    FROM skill_assessments a JOIN statuses s ON s.id = a.status_id
    WHERE a.account_id = %s AND a.direction_id = %s
      AND s.entity_type = 'assessment' AND s.code = 'in_progress'
    ORDER BY a.created_at DESC, a.id DESC
    LIMIT 1
"""


class NoDirection(Exception):
    pass


class UnknownSkill(Exception):
    pass


class NoCurrent(Exception):
    pass


class MissingMandatory(Exception):
    def __init__(self, codes: List[str]):
        super().__init__(codes)
        self.codes = codes


# Целевая позиция профиля, если она из этого направления, иначе «Джун» (ПЛ5).
POSITION = """
    SELECT p.id, p.code, p.title FROM positions p
    WHERE p.direction_id = %(d)s
      AND (p.id = (SELECT target_position_id FROM accounts WHERE id = %(a)s) OR p.code = 'junior')
    ORDER BY (p.code = 'junior')
    LIMIT 1
"""

REQUIREMENTS = """
    SELECT k.id, k.code, k.weight, r.required_level, r.mandatory
    FROM skill_requirements r
    JOIN skills k ON k.id = r.skill_id
    JOIN direction_skill ds ON ds.skill_id = k.id AND ds.direction_id = %s
    WHERE r.position_id = %s
    ORDER BY k.code
"""

HISTORY = """
    SELECT a.id, d.code, d.title, p.code, p.title, a.readiness, a.directory_version, a.created_at, a.completed_at
    FROM skill_assessments a
    JOIN statuses s ON s.id = a.status_id
    JOIN directions d ON d.id = a.direction_id
    LEFT JOIN positions p ON p.id = a.position_id
    WHERE a.account_id = %s AND s.entity_type = 'assessment' AND s.code = 'completed'
"""


def _target(conn, account_id: int, lock: bool) -> Tuple[int, str, int]:
    row = conn.execute(TARGET_DIRECTION + (" FOR UPDATE OF a" if lock else ""), (account_id,)).fetchone()
    if not row:
        raise NoDirection()
    return row


def get_current(conn, account_id: int) -> Dict[str, Any]:
    direction_id, code, _ = _target(conn, account_id, lock=False)
    position = conn.execute(POSITION, {"d": direction_id, "a": account_id}).fetchone()
    mandatory = []
    if position:
        mandatory = [r[1] for r in conn.execute(REQUIREMENTS, (direction_id, position[0])).fetchall() if r[4]]
    head = {
        "direction": code,
        "position": {"code": position[1], "title": position[2]} if position else None,
        "mandatory": mandatory,
    }
    row = conn.execute(CURRENT, (account_id, direction_id)).fetchone()
    if not row:
        return {**head, "assessment": None}
    answers = conn.execute(
        """
        SELECT k.code, x.level FROM assessment_answers x JOIN skills k ON k.id = x.skill_id
        WHERE x.assessment_id = %s ORDER BY k.code
        """,
        (row[0],),
    ).fetchall()
    return {
        **head,
        "assessment": {
            "id": row[0],
            "directory_version": row[1],
            "created_at": row[2].isoformat(),
            "answers": {c: lvl for c, lvl in answers},
        },
    }


# Ответы одного прохождения связываем с общей незавершённой оценкой.
def save_answer(conn, account_id: int, skill_code: str, level: int) -> Dict[str, Any]:
    """SkillAssessment.saveAnswer: при первом ответе создаёт оценку «Заполняется». Вызывать в одной транзакции."""
    direction_id, code, version = _target(conn, account_id, lock=True)
    skill = conn.execute(
        """
        SELECT k.id FROM skills k JOIN direction_skill ds ON ds.skill_id = k.id
        WHERE k.code = %s AND ds.direction_id = %s
        """,
        (skill_code, direction_id),
    ).fetchone()
    if not skill:
        raise UnknownSkill()
    current: Optional[tuple] = conn.execute(CURRENT, (account_id, direction_id)).fetchone()
    if current:
        assessment_id = current[0]
    else:
        assessment_id = conn.execute(
            """
            INSERT INTO skill_assessments (account_id, direction_id, directory_version, status_id)
            VALUES (%s, %s, %s, (SELECT id FROM statuses WHERE entity_type = 'assessment' AND code = 'in_progress'))
            RETURNING id
            """,
            (account_id, direction_id, version),
        ).fetchone()[0]
    updated_at = conn.execute(
        """
        INSERT INTO assessment_answers (assessment_id, skill_id, level) VALUES (%s, %s, %s)
        ON CONFLICT (assessment_id, skill_id) DO UPDATE SET level = EXCLUDED.level, updated_at = now()
        RETURNING updated_at
        """,
        (assessment_id, skill[0], level),
    ).fetchone()[0]
    return {"assessment_id": assessment_id, "direction": code, "skill": skill_code, "level": level, "updated_at": updated_at.isoformat()}


def complete(conn, account_id: int, calculator: Optional[ReadinessCalculator] = None) -> Dict[str, Any]:
    """SkillAssessment.complete: проверка обязательных (А3), F3, сохранение результата. Вызывать в одной транзакции."""
    direction_id, _, version = _target(conn, account_id, lock=True)
    current = conn.execute(CURRENT, (account_id, direction_id)).fetchone()
    if not current:
        raise NoCurrent()
    position = conn.execute(POSITION, {"d": direction_id, "a": account_id}).fetchone()
    reqs = conn.execute(REQUIREMENTS, (direction_id, position[0])).fetchall() if position else []
    levels = dict(conn.execute("SELECT skill_id, level FROM assessment_answers WHERE assessment_id = %s", (current[0],)).fetchall())
    missing = [code for skill_id, code, _, _, mandatory in reqs if mandatory and skill_id not in levels]
    if missing:
        raise MissingMandatory(missing)
    readiness = (calculator or ReadinessCalculator()).calculate(
        levels, [Requirement(skill_id, weight, level) for skill_id, _, weight, level, _ in reqs]
    )
    conn.execute(
        """
        UPDATE skill_assessments
        SET readiness = %s, position_id = %s, directory_version = %s, completed_at = now(),
            status_id = (SELECT id FROM statuses WHERE entity_type = 'assessment' AND code = 'completed')
        WHERE id = %s
        """,
        (readiness, position[0], version, current[0]),
    )
    return get_assessment(conn, account_id, current[0])


def _history_row(r) -> Dict[str, Any]:
    return {
        "id": r[0],
        "direction": {"code": r[1], "title": r[2]},
        "position": {"code": r[3], "title": r[4]} if r[3] else None,
        "readiness": r[5],
        "directory_version": r[6],
        "created_at": r[7].isoformat(),
        "completed_at": r[8].isoformat(),
    }


def list_completed(conn, account_id: int) -> List[Dict[str, Any]]:
    rows = conn.execute(HISTORY + " ORDER BY a.completed_at DESC, a.id DESC", (account_id,)).fetchall()
    return [_history_row(r) for r in rows]


def get_assessment(conn, account_id: int, assessment_id: int) -> Optional[Dict[str, Any]]:
    row = conn.execute(HISTORY + " AND a.id = %s", (account_id, assessment_id)).fetchone()
    if not row:
        return None
    answers = conn.execute(
        """
        SELECT k.code, x.level FROM assessment_answers x JOIN skills k ON k.id = x.skill_id
        WHERE x.assessment_id = %s ORDER BY k.code
        """,
        (assessment_id,),
    ).fetchall()
    return {**_history_row(row), "answers": {c: lvl for c, lvl in answers}}
