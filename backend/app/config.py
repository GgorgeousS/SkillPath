"""Настройки API из переменных окружения."""

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
MIGRATIONS_DIR = BACKEND_DIR / "migrations"

load_dotenv(BACKEND_DIR / ".env")

EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
PBKDF2_ITERATIONS = 600_000
SESSION_TTL_SECONDS = 30 * 24 * 3600
MAX_STATE_BYTES = 512 * 1024
REGISTER_LIMIT_PER_HOUR = int(os.getenv("REGISTER_LIMIT_PER_HOUR", "20"))


def database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError(
            "Не задана переменная окружения DATABASE_URL "
            "(пример: postgresql://user:password@127.0.0.1:5432/skillpath)"
        )
    return url


def allowed_origins() -> List[str]:
    return [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
