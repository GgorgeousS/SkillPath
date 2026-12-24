"""Операции над учётными записями, общие для скрипта set_role и панели администратора."""

from typing import Any, Optional

from . import audit

ROLES = ("user", "content_manager", "admin")


class UnknownAccount(Exception):
    pass


class UnknownRole(Exception):
    pass


class LastAdmin(Exception):
    """Нельзя снять роль или заблокировать последнего администратора."""


# Две одновременные смены ролей не должны оставить систему без администратора.
def lock_admin_changes(conn):
    conn.execute("SELECT pg_advisory_xact_lock(73524, 1)")


def active_admins(conn) -> int:
    """Администраторы, которые могут войти; строки блокируются, чтобы два запроса не обошли проверку."""
    rows = conn.execute(
        """
        SELECT a.id FROM accounts a JOIN statuses s ON s.id = a.status_id
        WHERE a.role = 'admin' AND s.code IN ('active', 'unconfirmed') ORDER BY a.id FOR UPDATE OF a
        """
    ).fetchall()
    return len(rows)


def set_role(conn, account_id: int, role: str, *, actor_id=None) -> str:
    """Меняет роль, возвращает прежнюю. Сессии не завершаются: роль читается из базы при каждом запросе."""
    if role not in ROLES:
        raise UnknownRole(role)
    lock_admin_changes(conn)
    row = locked_status(conn, account_id)
    if not row:
        raise UnknownAccount(account_id)
    if row[0] == "admin" and row[1] in ("active", "unconfirmed") and role != "admin" and active_admins(conn) <= 1:
        raise LastAdmin(account_id)
    if row[0] != role:
        conn.execute("UPDATE accounts SET role = %s WHERE id = %s", (role, account_id))
        audit.record(conn, actor_id, "account.role", "account", account_id,
                     details={"before": row[0], "after": role})
    return row[0]


def find_by_email(conn, email: str) -> Optional[Any]:
    return conn.execute("SELECT id, email FROM accounts WHERE lower(email) = %s", (email.strip().lower(),)).fetchone()


def locked_status(conn, account_id: int) -> Optional[Any]:
    return conn.execute(
        "SELECT a.role, s.code FROM accounts a JOIN statuses s ON s.id = a.status_id WHERE a.id = %s FOR UPDATE OF a",
        (account_id,),
    ).fetchone()


def block_account(conn, account_id: int) -> None:
    """Блокировка администратором (06-states): статус «Заблокирована», все сеансы завершаются."""
    lock_admin_changes(conn)
    row = locked_status(conn, account_id)
    if not row:
        raise UnknownAccount(account_id)
    if row[0] == "admin" and row[1] in ("active", "unconfirmed") and active_admins(conn) <= 1:
        raise LastAdmin(account_id)
    conn.execute(
        "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'blocked') WHERE id = %s",
        (account_id,),
    )
    conn.execute("DELETE FROM sessions WHERE account_id = %s", (account_id,))


def unblock_account(conn, account_id: int) -> None:
    """Разблокировка восстанавливает статус по подтверждению email и обнуляет ошибки входа."""
    lock_admin_changes(conn)
    row = locked_status(conn, account_id)
    if not row:
        raise UnknownAccount(account_id)
    conn.execute(
        """
        UPDATE accounts SET failed_attempts = 0, locked_until = NULL,
            status_id = (SELECT id FROM statuses WHERE entity_type = 'account'
                         AND code = CASE WHEN accounts.email_verified_at IS NULL THEN 'unconfirmed' ELSE 'active' END)
        WHERE id = %s AND status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'blocked')
        """,
        (account_id,),
    )
