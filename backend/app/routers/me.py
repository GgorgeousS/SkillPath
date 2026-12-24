import json
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..config import MAX_STATE_BYTES
from ..deps import db_error, get_pool, require_user
from ..services import accounts
from ..services.direction_matcher import DirectionMatcher
from ..security import hash_password, password_problem, token_hash, verify_password

log = logging.getLogger("skillpath.api")
router = APIRouter(prefix="/api/me")


class StateIn(BaseModel):
    state: Dict[str, Any]


class DirectionIn(BaseModel):
    direction: str = Field(min_length=1, max_length=50)
    area_ids: Optional[List[int]] = Field(default=None, max_length=50)


class ProfileIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    reminders_on: bool


class PasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=8, max_length=128)


# Изменения профиля относятся к аккаунту текущей сессии.
def lock_session_account(conn, user):
    row = conn.execute("SELECT password_hash FROM accounts WHERE id = %s FOR UPDATE", (user["id"],)).fetchone()
    valid = conn.execute(
        "SELECT 1 FROM sessions WHERE account_id = %s AND token_hash = %s AND expires_at > now()",
        (user["id"], token_hash(user["token"])),
    ).fetchone()
    if not row or not valid:
        raise HTTPException(401, "Сессия истекла, войдите снова")
    return row[0]


@router.put("/profile")
def put_profile(body: ProfileIn, user=Depends(require_user), pool=Depends(get_pool)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Укажите имя")
    with pool.connection(timeout=5) as conn:
        lock_session_account(conn, user)
        conn.execute("UPDATE accounts SET name = %s, reminders_on = %s WHERE id = %s",
                     (name, body.reminders_on, user["id"]))
    return {"name": name, "reminders_on": body.reminders_on}


@router.post("/password")
def change_password(body: PasswordIn, request: Request, user=Depends(require_user), pool=Depends(get_pool)):
    request.app.state.limiter.hit("change-password:" + str(user["id"]), 5, 600)
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(422, problem)
    with pool.connection(timeout=5) as conn:
        old_hash = lock_session_account(conn, user)
        if not verify_password(body.current_password, old_hash):
            raise HTTPException(400, "Текущий пароль неверен")
        conn.execute("UPDATE accounts SET password_hash = %s WHERE id = %s", (hash_password(body.password), user["id"]))
        conn.execute("DELETE FROM sessions WHERE account_id = %s AND token_hash <> %s",
                     (user["id"], token_hash(user["token"])))
        conn.execute("DELETE FROM account_tokens WHERE account_id = %s AND purpose = 'reset_password'", (user["id"],))
    return {"message": "Пароль изменён. Остальные сессии завершены."}


@router.get("")
def me(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            direction = conn.execute(
                """
                SELECT d.code, p.code, a.study_pace, a.reminders_on, a.email_verified_at FROM accounts a
                LEFT JOIN directions d ON d.id = a.target_direction_id
                LEFT JOIN positions p ON p.id = a.target_position_id
                WHERE a.id = %s
                """,
                (user["id"],),
            ).fetchone()
            areas = conn.execute(
                "SELECT interest_area_id FROM user_interest_area WHERE account_id = %s ORDER BY 1", (user["id"],)
            ).fetchall()
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {
        "id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "role": user["role"],
        "target_direction": direction[0] if direction else None,
        "target_position": direction[1] if direction else None,
        "study_pace": direction[2] if direction else None,
        "reminders_on": direction[3] if direction else False,
        "email_verified": bool(direction and direction[4]),
        "interest_areas": [r[0] for r in areas],
    }


@router.get("/favorites")
def favorites(user=Depends(require_user), pool=Depends(get_pool)):
    with pool.connection(timeout=5) as conn:
        rows = conn.execute(
            "SELECT material_id FROM favorite_materials WHERE account_id = %s ORDER BY material_id", (user["id"],)
        ).fetchall()
    return {"material_ids": [row[0] for row in rows]}


@router.put("/favorites/{material_id}", status_code=204, response_class=Response)
def add_favorite(material_id: int = Path(gt=0, le=9223372036854775807), user=Depends(require_user), pool=Depends(get_pool)):
    with pool.connection(timeout=5) as conn:
        lock_session_account(conn, user)
        row = conn.execute(
            """
            INSERT INTO favorite_materials (account_id, material_id)
            SELECT %s, m.id FROM materials m JOIN statuses ms ON ms.id = m.status_id
            WHERE m.id = %s AND ms.entity_type = 'material' AND ms.code = 'published'
              AND EXISTS (
                  SELECT 1 FROM skill_material sm JOIN direction_skill ds ON ds.skill_id = sm.skill_id
                  JOIN directions d ON d.id = ds.direction_id JOIN statuses ds_status ON ds_status.id = d.status_id
                  WHERE sm.material_id = m.id AND ds_status.entity_type = 'direction' AND ds_status.code = 'published'
              )
            ON CONFLICT (account_id, material_id) DO UPDATE SET material_id = EXCLUDED.material_id
            RETURNING material_id
            """, (user["id"], material_id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Материал недоступен")


@router.delete("/favorites/{material_id}", status_code=204, response_class=Response)
def remove_favorite(material_id: int = Path(gt=0, le=9223372036854775807), user=Depends(require_user), pool=Depends(get_pool)):
    with pool.connection(timeout=5) as conn:
        conn.execute("DELETE FROM favorite_materials WHERE account_id = %s AND material_id = %s",
                     (user["id"], material_id))


@router.put("/direction")
def put_direction(
    body: DirectionIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    """ПЛ10: целевое направление; из ПЛ1 - вместе с отмеченными областями (selectAreas, setTargetDirection)."""
    areas = sorted(set(body.area_ids)) if body.area_ids is not None else None
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                """
                SELECT d.id FROM directions d JOIN statuses s ON s.id = d.status_id
                WHERE d.code = %s AND s.entity_type = 'direction' AND s.code = 'published'
                """,
                (body.direction,),
            ).fetchone()
            if not row:
                raise HTTPException(status_code=422, detail="Неизвестное направление")
            if areas is not None:
                known = conn.execute("SELECT count(*) FROM interest_areas WHERE id = ANY(%s)", (areas,)).fetchone()[0]
                if known != len(areas):
                    raise HTTPException(status_code=422, detail="Неизвестная область интересов")
                if len(areas) < DirectionMatcher.min_areas:
                    raise HTTPException(status_code=422, detail="Выберите не менее трёх областей")
                conn.execute("DELETE FROM user_interest_area WHERE account_id = %s", (user["id"],))
                with conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO user_interest_area (account_id, interest_area_id) VALUES (%s, %s)",
                        [(user["id"], a) for a in areas],
                    )
            conn.execute("UPDATE accounts SET target_direction_id = %s WHERE id = %s", (row[0], user["id"]))
    except HTTPException:
        raise
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"target_direction": body.direction, "interest_areas": areas}


@router.get("/state")
def get_state(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute("SELECT state, updated_at FROM user_state WHERE account_id = %s", (user["id"],)).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    if not row:
        return {"state": None, "updated_at": None}
    return {"state": row[0], "updated_at": row[1].isoformat()}


@router.put("/state")
def put_state(
    body: StateIn, user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)
) -> Dict[str, Any]:
    # Персональные данные профиля больше не дублируются в произвольном состоянии.
    body.state.pop("profile", None)
    if len(json.dumps(body.state, ensure_ascii=False)) > MAX_STATE_BYTES:
        raise HTTPException(status_code=413, detail="Слишком большой объём данных")
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                """
                INSERT INTO user_state (account_id, state, updated_at) VALUES (%s, %s, now())
                ON CONFLICT (account_id) DO UPDATE SET state = EXCLUDED.state, updated_at = now()
                RETURNING updated_at
                """,
                (user["id"], Jsonb(body.state)),
            ).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"updated_at": row[0].isoformat()}


@router.delete("", status_code=204, response_class=Response, response_model=None)
def delete_me(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> None:
    # Сессии, состояние, обращения и письма аккаунта удаляются каскадом.
    with pool.connection(timeout=5) as conn:
        accounts.lock_admin_changes(conn)
        row = accounts.locked_status(conn, user["id"])
        if row and row[0] == "admin" and row[1] in ("active", "unconfirmed") and accounts.active_admins(conn) <= 1:
            raise HTTPException(409, "Должен остаться хотя бы один администратор с доступом")
        conn.execute("DELETE FROM accounts WHERE id = %s", (user["id"],))
