"""HTTPS-транспорт транзакционных писем через Resend."""

import logging
from typing import Optional
from uuid import uuid4

import httpx

from ..config import ResendSettings

log = logging.getLogger("skillpath.notifier")
SEND_URL = "https://api.resend.com/emails"


class ResendSender:
    def __init__(self, client: httpx.Client, settings: ResendSettings):
        self._client = client
        self._settings = settings

    @property
    def site_url(self) -> str:
        return self._settings.site_url

    def send(self, to: str, subject: str, text: str) -> Optional[str]:
        headers = {
            "Authorization": "Bearer " + self._settings.api_key,
            "Idempotency-Key": "skillpath/" + uuid4().hex,
        }
        payload = {"from": self._settings.sender, "to": [to], "subject": subject, "text": text}
        # При повторе используем тот же ключ, чтобы провайдер не создал дубликат письма.
        for attempt in range(2):
            try:
                response = self._client.post(SEND_URL, headers=headers, json=payload)
            except httpx.RequestError as exc:
                if attempt == 0:
                    continue
                log.warning("Сбой связи с Resend: %s", type(exc).__name__)
                return None
            if response.is_success:
                try:
                    result = response.json()
                except ValueError:
                    result = None
                message_id = result.get("id") if isinstance(result, dict) else None
                if isinstance(message_id, str) and message_id:
                    return message_id
                log.warning("Resend вернул успешный ответ без id письма")
                return None
            if attempt == 0 and response.is_server_error:
                continue
            log.warning("Resend не подтвердил приём письма: HTTP %s", response.status_code)
            return None
        return None
