"""Оценка навыков (ПЛ3): незавершённая оценка по целевому направлению и сохранение ответов (SAVE_ANSWER)."""

from typing import Any, Dict, Optional, Tuple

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


def _target(conn, account_id: int, lock: bool) -> Tuple[int, str, int]:
    row = conn.execute(TARGET_DIRECTION + (" FOR UPDATE OF a" if lock else ""), (account_id,)).fetchone()
    if not row:
        raise NoDirection()
    return row


def get_current(conn, account_id: int) -> Dict[str, Any]:
    direction_id, code, _ = _target(conn, account_id, lock=False)
    row = conn.execute(CURRENT, (account_id, direction_id)).fetchone()
    if not row:
        return {"direction": code, "assessment": None}
    answers = conn.execute(
        """
        SELECT k.code, x.level FROM assessment_answers x JOIN skills k ON k.id = x.skill_id
        WHERE x.assessment_id = %s ORDER BY k.code
        """,
        (row[0],),
    ).fetchall()
    return {
        "direction": code,
        "assessment": {
            "id": row[0],
            "directory_version": row[1],
            "created_at": row[2].isoformat(),
            "answers": {c: lvl for c, lvl in answers},
        },
    }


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
