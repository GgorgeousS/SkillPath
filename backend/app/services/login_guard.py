"""Блокировка входа после неудачных попыток (ГС2, 06-states Account).

Счётчик увеличивает один атомарный UPDATE: параллельные запросы не обходят порог. Пока locked_until не истёк,
вход закрыт даже с верным паролем. Для адресов без учётной записи работает та же логика (login_failures),
чтобы ответ не выдавал, зарегистрирован ли адрес.
"""

import hashlib

from ..config import LOCK_MINUTES, MAX_FAILED_ATTEMPTS

# Минуты до конца блокировки, 0 - вход открыт.
_LEFT = "GREATEST(0, CEIL(EXTRACT(EPOCH FROM (locked_until - now())) / 60))::int"
_STEP = """
    failed_attempts = CASE WHEN {t}locked_until > now() THEN {t}failed_attempts
                           WHEN {t}failed_attempts + 1 >= %(max)s THEN 0 ELSE {t}failed_attempts + 1 END,
    locked_until    = CASE WHEN {t}locked_until > now() THEN {t}locked_until
                           WHEN {t}failed_attempts + 1 >= %(max)s THEN now() + make_interval(mins => %(mins)s)
                           ELSE {t}locked_until END
"""


def email_key(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def unknown_minutes_left(conn, key: str) -> int:
    row = conn.execute("SELECT " + _LEFT + " FROM login_failures WHERE email_hash = %s", (key,)).fetchone()
    return row[0] if row else 0


def fail_account(conn, account_id: int) -> int:
    """Учитывает неверный пароль, возвращает минуты блокировки (0 - порог не достигнут)."""
    row = conn.execute(
        "UPDATE accounts SET " + _STEP.format(t="") + " WHERE id = %(id)s RETURNING " + _LEFT,
        {"id": account_id, "max": MAX_FAILED_ATTEMPTS, "mins": LOCK_MINUTES},
    ).fetchone()
    return row[0] if row else 0


# Неудачные попытки с неизвестной почтой тоже учитываем, не создавая аккаунт.
def fail_unknown(conn, key: str) -> int:
    conn.execute("DELETE FROM login_failures WHERE updated_at < now() - interval '1 day'")
    row = conn.execute(
        "INSERT INTO login_failures (email_hash, failed_attempts) VALUES (%(key)s, 1) ON CONFLICT (email_hash) DO UPDATE SET "
        + _STEP.format(t="login_failures.")
        + ", updated_at = now() RETURNING "
        + _LEFT,
        {"key": key, "max": MAX_FAILED_ATTEMPTS, "mins": LOCK_MINUTES},
    ).fetchone()
    return row[0]


def succeed(conn, account_id: int) -> None:
    conn.execute("UPDATE accounts SET failed_attempts = 0, locked_until = NULL WHERE id = %s", (account_id,))
