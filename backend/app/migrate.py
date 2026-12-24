"""Применение нумерованных SQL-миграций из backend/migrations."""

from pathlib import Path
from typing import List

from .config import MIGRATIONS_DIR

# Ключ advisory-блокировки: два экземпляра API не применяют миграции одновременно.
_LOCK_KEY = 7316001


# Порядок файлов важен. Следующая миграция может обращаться к таблицам из предыдущей.
def apply_migrations(conn, directory: Path = MIGRATIONS_DIR) -> List[str]:
    """Применяет ещё не применённые файлы NNN_*.sql по порядку; возвращает их версии."""
    conn.execute("SELECT pg_advisory_lock(%s)", (_LOCK_KEY,))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version     TEXT PRIMARY KEY,
                applied_at  TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
        done = []
        for path in sorted(directory.glob("*.sql")):
            version = path.stem
            if version in applied:
                continue
            with conn.transaction():
                conn.execute(path.read_text(encoding="utf-8"))
                conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (version,))
            done.append(version)
        return done
    finally:
        conn.execute("SELECT pg_advisory_unlock(%s)", (_LOCK_KEY,))
