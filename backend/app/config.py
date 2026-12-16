"""Настройки API из переменных окружения."""

import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = BACKEND_DIR / "migrations"

load_dotenv(BACKEND_DIR / ".env")

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
# Argon2id по рекомендации OWASP (19 МиБ, 2 прохода, 1 поток); PBKDF2 нужен только для старых хешей.
ARGON2_MEMORY_KIB = int(os.getenv("ARGON2_MEMORY_KIB", "19456"))
ARGON2_TIME_COST = 2
ARGON2_PARALLELISM = 1
# Одновременных расчётов хеша: каждый держит в памяти ARGON2_MEMORY_KIB, на бесплатном Render памяти немного.
HASH_CONCURRENCY = int(os.getenv("HASH_CONCURRENCY", "2"))
SESSION_TTL_SECONDS = 30 * 24 * 3600
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15
# Неудачные попытки входа с одного IP за окно; выше порога блокировки учётной записи.
LOGIN_IP_LIMIT = 30
LOGIN_IP_WINDOW_SECONDS = 600
MAX_STATE_BYTES = 512 * 1024
REGISTER_LIMIT_PER_HOUR = int(os.getenv("REGISTER_LIMIT_PER_HOUR", "20"))
# Пояс сервиса: «сегодня» и даты для пользователя; в БД время в UTC.
TIME_ZONE = ZoneInfo(os.getenv("TIME_ZONE", "").strip() or "Asia/Krasnoyarsk")


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "Не задана переменная окружения DATABASE_URL "
            "(пример: postgresql://user:password@127.0.0.1:5432/skillpath)"
        )
    return url


def today(now: Optional[datetime] = None) -> date:
    return (now or datetime.now(timezone.utc)).astimezone(TIME_ZONE).date()


def allowed_origins() -> List[str]:
    return [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
