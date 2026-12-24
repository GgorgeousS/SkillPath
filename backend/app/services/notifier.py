"""Журнал писем (F5) и отправка по настроенному транспорту."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from .resend import ResendSender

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


# Запись в журнале и подтверждение от почтового сервиса отражают разные этапы отправки.
class EmailNotifier(Notifier):
    def __init__(self, pool, sender: Optional[ResendSender] = None):
        self._pool = pool
        self._sender = sender

    def send(self, to: Account, subject: str, text: str, kind: str, dedup_key: Optional[str] = None) -> bool:
        try:
            # Своя транзакция: откат у вызывающего не теряет письмо, сбой журнала не ломает его сценарий.
            with self._pool.connection(timeout=5) as conn:
                row = conn.execute(
                    """
                    INSERT INTO email_outbox (account_id, to_email, subject, body, kind, dedup_key, delivery_status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (account_id, dedup_key) WHERE dedup_key IS NOT NULL DO NOTHING
                    RETURNING id
                    """,
                    (to.id, to.email, subject, None if self._sender else text, kind, dedup_key,
                     "sending" if self._sender else "logged"),
                ).fetchone()
        except Exception as e:
            # Без текста исключения: в нём может оказаться адрес или текст письма.
            log.error("Письмо не записано: account_id=%s kind=%s error=%s", to.id, kind, type(e).__name__)
            return False
        if row is None:
            log.info("Письмо не повторяется: account_id=%s kind=%s key=%s", to.id, kind, dedup_key)
            return False
        email_id = row[0]
        if self._sender:
            provider_id = self._sender.send(to.email, subject, text)
            status = "accepted" if provider_id else "failed"
            try:
                with self._pool.connection(timeout=5) as conn:
                    conn.execute(
                        "UPDATE email_outbox SET delivery_status = %s, provider_message_id = %s WHERE id = %s",
                        (status, provider_id, email_id),
                    )
            except Exception as e:
                log.error("Статус письма не сохранён: id=%s error=%s", email_id, type(e).__name__)
            log.info("Результат отправки письма: id=%s kind=%s status=%s", email_id, kind, status)
            return provider_id is not None
        log.info("Письмо id=%s account_id=%s kind=%s subject=%r", email_id, to.id, kind, subject)
        return True
