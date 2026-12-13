"""Уведомления по email (F5). В MVP EmailNotifier - заглушка: письмо пишется в email_outbox и в лог."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger("skillpath.notifier")


@dataclass(frozen=True)
class Account:
    """Получатель письма."""

    id: Optional[int]
    email: str
    name: str = ""


class Notifier(ABC):
    @abstractmethod
    def send(self, to: Account, subject: str, text: str, kind: str, dedup_key: Optional[str] = None) -> bool:
        """True - письмо принято к отправке; ошибки не пробрасываются (F5).

        dedup_key - письмо с тем же ключом этому получателю уже было: второе не отправляется, результат False.
        """


class EmailNotifier(Notifier):
    def __init__(self, pool):
        self._pool = pool

    def send(self, to: Account, subject: str, text: str, kind: str, dedup_key: Optional[str] = None) -> bool:
        try:
            # Своя транзакция: откат у вызывающего не теряет письмо, сбой журнала не ломает его сценарий.
            with self._pool.connection(timeout=5) as conn:
                row = conn.execute(
                    """
                    INSERT INTO email_outbox (account_id, to_email, subject, body, kind, dedup_key)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (account_id, dedup_key) WHERE dedup_key IS NOT NULL DO NOTHING
                    RETURNING id
                    """,
                    (to.id, to.email, subject, text, kind, dedup_key),
                ).fetchone()
        except Exception as e:
            # Без текста исключения: в нём может оказаться адрес или текст письма.
            log.error("Письмо не записано: account_id=%s kind=%s error=%s", to.id, kind, type(e).__name__)
            return False
        if row is None:
            log.info("Письмо не повторяется: account_id=%s kind=%s key=%s", to.id, kind, dedup_key)
            return False
        email_id = row[0]
        log.info("Письмо id=%s account_id=%s kind=%s subject=%r", email_id, to.id, kind, subject)
        return True
