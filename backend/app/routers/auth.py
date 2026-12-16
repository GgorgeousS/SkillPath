import logging
import secrets
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg import errors as pg_errors
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..config import EMAIL_PATTERN, LOGIN_IP_LIMIT, LOGIN_IP_WINDOW_SECONDS, REGISTER_LIMIT_PER_HOUR, SESSION_TTL_SECONDS
from ..deps import db_error, get_pool, require_user, user_json
from ..services import login_guard
from ..security import DUMMY_HASH, client_ip, hash_password, needs_rehash, password_problem, token_hash, verify_password

log = logging.getLogger("skillpath.api")
router = APIRouter(prefix="/api/auth")


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    pd_consent: bool = False


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def create_session(conn, account_id: int) -> str:
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM sessions WHERE expires_at < now()")
    conn.execute(
        "INSERT INTO sessions (token_hash, account_id, expires_at) VALUES (%s, %s, now() + make_interval(secs => %s))",
        (token_hash(token), account_id, SESSION_TTL_SECONDS),
    )
    return token


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    request.app.state.limiter.hit(
        "register:" + client_ip(request), limit=REGISTER_LIMIT_PER_HOUR, window_seconds=3600
    )
    problem = password_problem(body.password)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if not body.pd_consent:
        raise HTTPException(status_code=422, detail="Нужно согласие на обработку персональных данных")
    email = body.email.strip().lower()
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                # Статус «активна» до подтверждения email (задача 6.3).
                """
                INSERT INTO accounts (email, name, password_hash, status_id, pd_consent_at)
                VALUES (%s, %s, %s, (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'active'), now())
                RETURNING id, email, name, role
                """,
                (email, body.name.strip(), hash_password(body.password)),
            ).fetchone()
            token = create_session(conn, row[0])
    except pg_errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="Пользователь с таким email уже зарегистрирован")
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"token": token, "user": user_json(row)}


def locked(minutes: int) -> HTTPException:
    return HTTPException(status_code=423, detail="Слишком много неудачных попыток. Попробуйте через %d мин" % minutes)


@router.post("/login")
def login(body: LoginIn, request: Request, pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    email = body.email.strip().lower()
    limiter = request.app.state.limiter
    ip_key = "login:" + client_ip(request)
    if limiter.exceeded(ip_key, LOGIN_IP_LIMIT, LOGIN_IP_WINDOW_SECONDS):
        raise HTTPException(status_code=429, detail="Слишком много попыток. Попробуйте позже.")
    key = login_guard.email_key(email)
    outcome = None  # исключение поднимаем после выхода из транзакции, иначе счётчик откатится
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                """
                SELECT a.id, a.email, a.name, a.password_hash, a.role, s.code,
                       GREATEST(0, CEIL(EXTRACT(EPOCH FROM (a.locked_until - now())) / 60))::int
                FROM accounts a JOIN statuses s ON s.id = a.status_id WHERE lower(a.email) = %s FOR UPDATE OF a
                """,
                (email,),
            ).fetchone()
            if row and row[5] == "deleted":
                row = None
            minutes = row[6] if row else login_guard.unknown_minutes_left(conn, key)
            if minutes:
                outcome = locked(minutes)
            else:
                ok = verify_password(body.password, row[3] if row else DUMMY_HASH)
                if not row or not ok:
                    limiter.record(ip_key)
                    minutes = login_guard.fail_account(conn, row[0]) if row else login_guard.fail_unknown(conn, key)
                    outcome = locked(minutes) if minutes else HTTPException(status_code=401, detail="Неверный email или пароль")
                elif row[5] == "blocked":
                    outcome = HTTPException(status_code=403, detail="Учётная запись заблокирована")
                else:
                    login_guard.succeed(conn, row[0])
                    if needs_rehash(row[3]):
                        # условие по старому хешу: смена пароля параллельным запросом не затирается
                        conn.execute(
                            "UPDATE accounts SET password_hash = %s WHERE id = %s AND password_hash = %s",
                            (hash_password(body.password), row[0], row[3]),
                        )
                    token = create_session(conn, row[0])
    except Exception:
        log.exception("Database error")
        raise db_error()
    if outcome:
        raise outcome
    return {"token": token, "user": user_json((row[0], row[1], row[2], row[4]))}


@router.post("/logout", status_code=204, response_class=Response, response_model=None)
def logout(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> None:
    with pool.connection(timeout=5) as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash(user["token"]),))
