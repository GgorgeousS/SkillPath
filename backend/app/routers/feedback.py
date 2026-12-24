import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Response
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, field_validator

from ..config import EMAIL_PATTERN
from ..deps import db_error, get_pool, require_user, user_by_token
from ..security import bearer_token
from ..services import tickets

log = logging.getLogger("skillpath.api")
# FAQ открыт всем, а ответы на личные обращения доступны владельцу аккаунта.
router = APIRouter()


@router.get("/api/faq")
def public_faq(pool=Depends(get_pool)):
    with pool.connection() as conn:
        return {"items": tickets.list_faq(conn)}


class FeedbackIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    message: str = Field(min_length=5, max_length=2000)
    subject: str = Field(default="Обращение в поддержку", min_length=3, max_length=120)

    @field_validator("name", "message", "subject", mode="before")
    @classmethod
    def trim(cls, value):
        return value.strip() if isinstance(value, str) else value


@router.post("/api/feedback", status_code=201)
def create_feedback(
    body: FeedbackIn,
    authorization: Optional[str] = Header(default=None),
    pool: ConnectionPool = Depends(get_pool),
) -> Dict[str, Any]:
    account_id = None
    token = bearer_token(authorization)
    try:
        if token:
            row = user_by_token(pool, token)
            account_id = row[0] if row and row[4] in ("active", "unconfirmed") else None
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                """
                INSERT INTO feedback (account_id, name, email, message, subject, status_id)
                VALUES (%s, %s, %s, %s, %s, (SELECT id FROM statuses WHERE entity_type = 'ticket' AND code = 'new'))
                RETURNING id, created_at
                """,
                (account_id, body.name, body.email, body.message, body.subject),
            ).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"id": row[0], "created_at": row[1].isoformat(), "status": "new"}


@router.get("/api/me/tickets")
def my_tickets(
    before: Optional[int] = Query(default=None, gt=0),
    limit: int = Query(default=30, ge=1, le=100),
    unread_only: bool = False,
    user=Depends(require_user),
    pool=Depends(get_pool),
):
    with pool.connection() as conn:
        return {
            "items": tickets.list_tickets(
                conn, account_id=user["id"], before=before, limit=limit, unread_only=unread_only,
            ),
            "unread_replies": tickets.unread_reply_count(conn, user["id"]),
        }


@router.put("/api/me/tickets/{ticket_id}/read", status_code=204, response_class=Response)
def mark_reply_read(
    ticket_id: int = Path(gt=0, le=9223372036854775807),
    user=Depends(require_user),
    pool=Depends(get_pool),
):
    try:
        with pool.connection() as conn:
            tickets.mark_reply_read(conn, user["id"], ticket_id)
    except tickets.TicketNotFound:
        raise HTTPException(404, "Ответ на обращение не найден")
