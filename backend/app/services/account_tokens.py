"""Одноразовые ссылки: операции сериализуются блокировкой строки аккаунта."""

import secrets
from typing import Optional

from fastapi import HTTPException

from ..security import token_hash
from .notifier import Account, EmailNotifier
from .resend import ResendSender

TTL = {"confirm_email": 86400, "reset_password": 3600}


# Новая ссылка отменяет предыдущую только для того же действия.
def issue(conn, account_id, purpose):
    # Вызывающий уже держит FOR UPDATE на accounts (либо только что создал строку).
    token = secrets.token_urlsafe(32)
    conn.execute("DELETE FROM account_tokens WHERE account_id = %s AND purpose = %s", (account_id, purpose))
    conn.execute(
        "INSERT INTO account_tokens (token_hash, account_id, purpose, expires_at) "
        "VALUES (%s, %s, %s, now() + make_interval(secs => %s))",
        (token_hash(token), account_id, purpose, TTL[purpose]),
    )
    return token


def send(pool, account, purpose, token, sender: Optional[ResendSender] = None):
    # Только после commit и возврата соединения в пул: send использует свою транзакцию.
    path = "confirm-email" if purpose == "confirm_email" else "reset-password"
    subject = "Подтверждение email" if purpose == "confirm_email" else "Восстановление пароля"
    # В журнале демо-ссылка открывается на текущем сайте. В письме нужен полный адрес.
    link = (sender.site_url if sender else "") + "/#/" + path + "?token=" + token
    return EmailNotifier(pool, sender).send(
        Account(*account), "SkillPath: " + subject,
        subject + ": " + link + "\nСсылка одноразовая, срок действия: "
        + ("24 часа." if purpose == "confirm_email" else "1 час."), purpose,
    )


def lock_token_account(conn, token, purpose):
    digest = token_hash(token)
    row = conn.execute(
        "SELECT account_id FROM account_tokens WHERE token_hash = %s AND purpose = %s", (digest, purpose)
    ).fetchone()
    if row:
        account = conn.execute(
            "SELECT a.id, s.code FROM accounts a JOIN statuses s ON s.id = a.status_id "
            "WHERE a.id = %s FOR UPDATE OF a", (row[0],)
        ).fetchone()
        valid = conn.execute(
            "SELECT 1 FROM account_tokens WHERE token_hash = %s AND purpose = %s AND expires_at > now()",
            (digest, purpose),
        ).fetchone()
        if account and account[1] not in ("blocked", "deleted") and valid:
            conn.execute("DELETE FROM account_tokens WHERE token_hash = %s", (digest,))
            return account[0]
    raise HTTPException(400, "Ссылка недействительна или срок её действия истёк. Запросите новую.")
