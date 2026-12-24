import secrets
import os
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, field_validator

from ..deps import get_pool, require_role
from ..services import accounts, audit, tickets
from ..services.notifier import EmailNotifier
from ..services.reminders import ReminderService

admin_only = require_role("admin")
router = APIRouter(prefix="/api/admin", dependencies=[Depends(admin_only)])


@router.get("/audit")
def audit_log(
    before: Optional[int] = Query(default=None, gt=0),
    limit: int = Query(default=30, ge=1, le=100),
    pool: ConnectionPool = Depends(get_pool),
):
    with pool.connection() as conn:
        return {"items": audit.list_events(conn, before, limit)}


@router.get("/users")
def users(
    q: str = Query(default="", max_length=254),
    before: Optional[int] = Query(default=None, gt=0),
    limit: int = Query(default=30, ge=1, le=100),
    pool: ConnectionPool = Depends(get_pool),
):
    with pool.connection() as conn:
        rows = conn.execute(
            """
            SELECT a.id, a.email, a.name, a.role, s.code, a.locked_until
            FROM accounts a JOIN statuses s ON s.id = a.status_id
            WHERE (strpos(lower(a.email), lower(%s)) > 0 OR strpos(lower(a.name), lower(%s)) > 0)
              AND a.id < COALESCE(%s, 9223372036854775807)
            ORDER BY a.id DESC LIMIT %s
            """,
            (q.strip(), q.strip(), before, limit),
        ).fetchall()
    return {"items": [
        dict(id=r[0], email=r[1], name=r[2], role=r[3], status=r[4], locked_until=r[5])
        for r in rows
    ]}


class RoleChange(BaseModel):
    role: Literal["user", "content_manager", "admin"]


def change_account(conn, actor_id, account_id, action, role=None):
    accounts.lock_admin_changes(conn)
    actor = accounts.locked_status(conn, actor_id)
    if not actor or actor[0] != "admin" or actor[1] not in ("active", "unconfirmed"):
        raise HTTPException(403, "Недостаточно прав")
    target = accounts.locked_status(conn, account_id)
    if not target or target[1] == "deleted":
        raise HTTPException(404, "Учётная запись не найдена")
    try:
        if action == "role":
            accounts.set_role(conn, account_id, role, actor_id=actor_id)
        elif action == "block" and target[1] != "blocked":
            accounts.block_account(conn, account_id)
            audit.record(conn, actor_id, "account.block", "account", account_id)
        elif action == "unblock" and target[1] == "blocked":
            accounts.unblock_account(conn, account_id)
            audit.record(conn, actor_id, "account.unblock", "account", account_id)
    except accounts.LastAdmin as exc:
        raise HTTPException(409, "Должен остаться хотя бы один администратор с доступом") from exc


@router.patch("/users/{account_id}/role", status_code=204)
def set_role(account_id: int, body: RoleChange, user=Depends(admin_only), pool=Depends(get_pool)):
    with pool.connection() as conn:
        change_account(conn, user["id"], account_id, "role", body.role)


@router.post("/users/{account_id}/block", status_code=204)
def block(account_id: int, user=Depends(admin_only), pool=Depends(get_pool)):
    with pool.connection() as conn:
        change_account(conn, user["id"], account_id, "block")


@router.post("/users/{account_id}/unblock", status_code=204)
def unblock(account_id: int, user=Depends(admin_only), pool=Depends(get_pool)):
    with pool.connection() as conn:
        change_account(conn, user["id"], account_id, "unblock")


@router.get("/emails")
def emails(
    request: Request,
    before: Optional[int] = Query(default=None, gt=0),
    limit: int = Query(default=30, ge=1, le=100),
    pool=Depends(get_pool),
):
    demo = [address.strip().lower() for address in os.getenv("DEMO_EMAILS", "").split(",") if address.strip()]
    show_demo_links = request.app.state.auth_mailer is None
    with pool.connection() as conn:
        rows = conn.execute(
            """
            SELECT id, to_email, kind, created_at,
                   CASE WHEN lower(to_email) = ANY(%s) THEN subject END,
                   CASE WHEN lower(to_email) = ANY(%s)
                             AND (%s OR kind NOT IN ('confirm_email', 'reset_password')) THEN body END,
                   delivery_status
            FROM email_outbox WHERE id < COALESCE(%s, 9223372036854775807)
            ORDER BY id DESC LIMIT %s
            """,
            (demo, demo, show_demo_links, before, limit),
        ).fetchall()
    return {"items": [
        dict(id=r[0], to_email=r[1], kind=r[2], created_at=r[3], subject=r[4], body=r[5], delivery_status=r[6])
        for r in rows
    ]}


jobs = APIRouter()


@jobs.post("/api/jobs/weekly-reminders", include_in_schema=False)
def weekly_job(request: Request, pool=Depends(get_pool)):
    secret = os.getenv("REMINDER_JOB_SECRET", "").strip()
    if len(secret) < 32 or not secrets.compare_digest(
        request.headers.get("authorization", "").encode(), ("Bearer " + secret).encode()
    ):
        raise HTTPException(403)
    if request.app.state.auth_mailer is None:
        raise HTTPException(503, "Resend не настроен")
    return run_reminders(pool, request.app.state.auth_mailer)


@router.post("/reminders/send")
def send_reminders(request: Request, user=Depends(admin_only), pool=Depends(get_pool)):
    return run_reminders(pool, request.app.state.auth_mailer, user["id"])


# У расписания и ручного запуска общая блокировка, чтобы они не разослали одно письмо дважды.
def run_reminders(pool, sender, admin_id=None):
    with pool.connection() as conn:
        if not conn.execute("SELECT pg_try_advisory_xact_lock(73524, 2)").fetchone()[0]:
            raise HTTPException(409, "Рассылка уже выполняется")
        # Журнал фиксируем отдельно для каждого адресата.
        result = ReminderService(pool).send_weekly_reminders(EmailNotifier(pool, sender), live=sender is not None)
        counts = dict(sent=result.sent, skipped=result.skipped, failed=result.failed)
        if admin_id is not None:
            audit.record(conn, admin_id, "reminders.send", "email_outbox", details=counts)
        return counts


TicketStatus = Literal["new", "in_progress", "closed"]


class TicketChange(BaseModel):
    status: TicketStatus
    answer: Optional[str] = Field(default=None, min_length=1, max_length=4000)

    @field_validator("answer", mode="before")
    @classmethod
    def trim_answer(cls, value):
        return value.strip() if isinstance(value, str) else value


class FaqEntryIn(BaseModel):
    question: str = Field(min_length=3, max_length=160)
    answer: str = Field(min_length=1, max_length=4000)

    @field_validator("question", "answer", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


@router.get("/tickets")
def list_tickets(
    status: Optional[TicketStatus] = None,
    before: Optional[int] = Query(default=None, gt=0),
    limit: int = Query(default=30, ge=1, le=100),
    pool=Depends(get_pool),
):
    with pool.connection() as conn:
        return {"items": tickets.list_tickets(conn, status=status, before=before, limit=limit)}


@router.patch("/tickets/{ticket_id}", status_code=204)
def update_ticket(ticket_id: int, body: TicketChange, user=Depends(admin_only), pool=Depends(get_pool)):
    try:
        with pool.connection() as conn:
            actor = accounts.locked_status(conn, user["id"])
            if not actor or actor[0] != "admin" or actor[1] not in ("active", "unconfirmed"):
                raise HTTPException(403, "Недостаточно прав")
            tickets.update_ticket(conn, ticket_id, user["id"], body.status, body.answer)
    except tickets.TicketNotFound as exc:
        raise HTTPException(404, "Обращение не найдено") from exc
    except tickets.InvalidTicketTransition as exc:
        raise HTTPException(409, "Сначала возьмите обращение в работу, затем отправьте ответ для закрытия.") from exc


@router.put("/tickets/{ticket_id}/faq", status_code=204, response_class=Response)
def publish_faq(
    body: FaqEntryIn,
    ticket_id: int = Path(gt=0, le=9223372036854775807),
    user=Depends(admin_only),
    pool=Depends(get_pool),
):
    try:
        with pool.connection() as conn:
            actor = accounts.locked_status(conn, user["id"])
            if not actor or actor[0] != "admin" or actor[1] not in ("active", "unconfirmed"):
                raise HTTPException(403, "Недостаточно прав")
            tickets.publish_faq(conn, ticket_id, user["id"], body.question, body.answer)
    except tickets.TicketNotFound as exc:
        raise HTTPException(404, "Обращение не найдено") from exc
    except tickets.InvalidTicketTransition as exc:
        raise HTTPException(409, "Добавить вопрос в FAQ можно после ответа на обращение.") from exc
