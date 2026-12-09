import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from ..config import EMAIL_PATTERN
from ..deps import db_error, get_pool, user_by_token
from ..security import bearer_token

log = logging.getLogger("skillpath.api")
router = APIRouter()


class FeedbackIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    message: str = Field(min_length=5, max_length=2000)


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
            account_id = row[0] if row else None
        with pool.connection(timeout=5) as conn:
            row = conn.execute(
                "INSERT INTO feedback (account_id, name, email, message) VALUES (%s, %s, %s, %s) RETURNING id, created_at",
                (account_id, body.name.strip(), body.email.strip(), body.message.strip()),
            ).fetchone()
    except Exception:
        log.exception("Database error")
        raise db_error()
    return {"id": row[0], "created_at": row[1].isoformat()}
