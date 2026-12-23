import psycopg
import pytest

from app.migrate import apply_migrations

from .conftest import requires_db

pytestmark = requires_db

EXPECTED_TABLES = {"accounts", "sessions", "user_state", "feedback", "schema_migrations", "audit_log", "faq_entries"}
ALL_VERSIONS = ["001_initial", "002_domain_model", "003_seed_directory", "004_skill_description", "005_email_dedup", "006_expand_directory", "007_login_lock", "008_audit_log", "009_support_tickets", "010_directory_versions", "011_account_tokens", "012_knowledge_materials", "013_daily_tasks", "014_daily_curriculum", "015_ticket_reply_read", "016_faq_entries", "017_account_contact_cascade", "018_email_delivery_status", "019_senior_positions"]


def _tables(conn):
    rows = conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'").fetchall()
    return {r[0] for r in rows}


def test_initial_migration_and_rerun(db_url):
    with psycopg.connect(db_url, autocommit=True) as conn:
        assert apply_migrations(conn) == ALL_VERSIONS
        assert EXPECTED_TABLES <= _tables(conn)
        assert apply_migrations(conn) == []


def test_existing_schema_without_journal(db_url):
    # Как на Neon до перехода на миграции: таблицы есть, журнала нет.
    from app.config import MIGRATIONS_DIR

    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute((MIGRATIONS_DIR / "001_initial.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO users (email, name, password_hash) VALUES ('a@b.c', 'A', 'x')")
        assert apply_migrations(conn) == ALL_VERSIONS
        assert conn.execute("SELECT count(*) FROM accounts").fetchone()[0] == 1


def test_new_migrations_applied_in_order(db_url, tmp_path):
    (tmp_path / "002_b.sql").write_text("INSERT INTO t (v) VALUES ('b');", encoding="utf-8")
    (tmp_path / "001_a.sql").write_text("CREATE TABLE t (v TEXT); INSERT INTO t (v) VALUES ('a');", encoding="utf-8")
    with psycopg.connect(db_url, autocommit=True) as conn:
        assert apply_migrations(conn, tmp_path) == ["001_a", "002_b"]
        assert [r[0] for r in conn.execute("SELECT v FROM t")] == ["a", "b"]


def test_failed_migration_is_rolled_back(db_url, tmp_path):
    (tmp_path / "001_ok.sql").write_text("CREATE TABLE ok_t (v INT);", encoding="utf-8")
    (tmp_path / "002_bad.sql").write_text("CREATE TABLE bad_t (v INT); SELECT * FROM missing_table;", encoding="utf-8")
    with psycopg.connect(db_url, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.UndefinedTable):
            apply_migrations(conn, tmp_path)
        tables = _tables(conn)
        assert "ok_t" in tables and "bad_t" not in tables
        versions = [r[0] for r in conn.execute("SELECT version FROM schema_migrations")]
        assert versions == ["001_ok"]
