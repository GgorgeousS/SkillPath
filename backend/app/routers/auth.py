import logging
import secrets
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg import errors as pg_errors
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..config import EMAIL_PATTERN, REGISTER_LIMIT_PER_HOUR, SESSION_TTL_SECONDS
from ..deps import db_error, get_pool, require_user, user_json
from ..security import DUMMY_HASH, client_ip, hash_password, password_problem, token_hash, verify_password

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


@router.post("/login")
def login(body: LoginIn, request: Request, pool: ConnectionPool = Depends(get_pool)) -> Dict[str, Any]:
    email = body.email.strip().lower()
    key = "login:%s:%s" % (client_ip(request), email)
    limiter = request.app.state.limiter
    limiter.hit(key, limit=8, window_seconds=600)
    try:
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                "SELECT id, email, name, password_hash, role FROM accounts WHERE lower(email) = %s", (email,)
            ).fetchone()
            ok = verify_password(body.password, row[3] if row else DUMMY_HASH)
            if not row or not ok:
                raise HTTPException(status_code=401, detail="Неверный email или пароль")
            token = create_session(conn, row[0])
    except HTTPException:
        raise
    except Exception:
        log.exception("Database error")
        raise db_error()
    limiter.reset(key)
    return {"token": token, "user": user_json((row[0], row[1], row[2], row[4]))}


@router.post("/logout", status_code=204, response_class=Response, response_model=None)
def logout(user: Dict[str, Any] = Depends(require_user), pool: ConnectionPool = Depends(get_pool)) -> None:
    with pool.connection(timeout=5) as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash(user["token"]),))
