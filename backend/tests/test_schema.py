import shutil

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import errors

from app.config import MIGRATIONS_DIR
from app.factory import create_app
from app.migrate import apply_migrations
from app.security import hash_password, token_hash

from .conftest import auth_header, requires_db

pytestmark = requires_db

DOMAIN_TABLES = {
    "accounts", "statuses", "directions", "interest_areas", "direction_interest_area", "skills",
    "direction_skill", "skill_prerequisite", "positions", "skill_requirements", "materials", "skill_material",
    "skill_assessments", "assessment_answers", "career_plans", "plan_steps", "plan_step_material",
    "user_interest_area", "email_outbox",
}

EXPECTED_STATUSES = {
    ("ticket", "new"), ("ticket", "in_progress"), ("ticket", "closed"),
    ("account", "unconfirmed"), ("account", "active"), ("account", "blocked"), ("account", "deleted"),
    ("direction", "draft"), ("direction", "published"), ("direction", "archived"),
    ("material", "draft"), ("material", "published"), ("material", "archived"),
    ("assessment", "in_progress"), ("assessment", "completed"),
    ("plan", "active"), ("plan", "archived"), ("plan", "completed"),
}


def _status(conn, entity_type, code):
    return conn.execute(
        "SELECT id FROM statuses WHERE entity_type = %s AND code = %s", (entity_type, code)
    ).fetchone()[0]


def _insert(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


@pytest.fixture
def conn(db_url):
    with psycopg.connect(db_url, autocommit=True) as c:
        apply_migrations(c)
        yield c


@pytest.fixture
def data(conn):
    """Минимальный справочник и пользователь с оценкой и планом."""
    d = {}
    d["direction"] = _insert(
        conn,
        "INSERT INTO directions (code, title, entry_threshold, demand, status_id) VALUES ('t-fe', 'Тест', 2, 3, %s) RETURNING id",
        (_status(conn, "direction", "published"),),
    )
    d["skill"] = _insert(conn, "INSERT INTO skills (code, title, section, weight, hours_per_level) VALUES ('t-html', 'Тест HTML', 'Основы', 1, 10) RETURNING id")
    d["skill2"] = _insert(conn, "INSERT INTO skills (code, title, section, weight, hours_per_level) VALUES ('t-js', 'Тест JS', 'Основы', 2, 20) RETURNING id")
    d["position"] = _insert(conn, "INSERT INTO positions (direction_id, code, title) VALUES (%s, 'junior', 'Джун') RETURNING id", (d["direction"],))
    d["material"] = _insert(
        conn,
        "INSERT INTO materials (title, type, url, difficulty, status_id) VALUES ('MDN', 'documentation', 'https://x', 1, %s) RETURNING id",
        (_status(conn, "material", "published"),),
    )
    d["account"] = _insert(
        conn,
        "INSERT INTO accounts (email, name, password_hash, status_id) VALUES ('u@x.ru', 'U', 'h', %s) RETURNING id",
        (_status(conn, "account", "active"),),
    )
    d["assessment"] = _insert(
        conn,
        "INSERT INTO skill_assessments (account_id, direction_id, position_id, directory_version, status_id) VALUES (%s, %s, %s, 1, %s) RETURNING id",
        (d["account"], d["direction"], d["position"], _status(conn, "assessment", "in_progress")),
    )
    conn.execute("INSERT INTO assessment_answers (assessment_id, skill_id, level) VALUES (%s, %s, 1)", (d["assessment"], d["skill"]))
    d["plan"] = _insert(
        conn,
        "INSERT INTO career_plans (account_id, assessment_id, position_id, pace, status_id) VALUES (%s, %s, %s, 10, %s) RETURNING id",
        (d["account"], d["assessment"], d["position"], _status(conn, "plan", "active")),
    )
    d["step"] = _insert(
        conn,
        "INSERT INTO plan_steps (plan_id, skill_id, step_order, labor_hours, target_level) VALUES (%s, %s, 1, 20, 3) RETURNING id",
        (d["plan"], d["skill"]),
    )
    conn.execute("INSERT INTO plan_step_material (plan_step_id, material_id) VALUES (%s, %s)", (d["step"], d["material"]))
    return d


def _count(conn, table, where="true", params=()):
    return conn.execute("SELECT count(*) FROM %s WHERE %s" % (table, where), params).fetchone()[0]


def test_all_tables_and_statuses(conn):
    tables = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
    assert DOMAIN_TABLES <= tables
    assert "users" not in tables
    statuses = set(conn.execute("SELECT entity_type, code FROM statuses").fetchall())
    assert statuses == EXPECTED_STATUSES
    assert apply_migrations(conn) == []


def test_existing_accounts_survive_migration(db_url, tmp_path):
    # Рабочая база в состоянии 001: аккаунт, сессия и user_state должны пережить 002.
    shutil.copy(MIGRATIONS_DIR / "001_initial.sql", tmp_path)
    token = "old-session-token"
    with psycopg.connect(db_url, autocommit=True) as c:
        apply_migrations(c, tmp_path)
        uid = _insert(
            c,
            "INSERT INTO users (email, name, password_hash) VALUES ('old@x.ru', 'Старый', %s) RETURNING id",
            (hash_password("oldpass123"),),
        )
        c.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, now() + interval '1 day')", (token_hash(token), uid))
        c.execute("INSERT INTO user_state (user_id, state) VALUES (%s, '{\"k\": 1}')", (uid,))

    with TestClient(create_app(db_url)) as client:
        me = client.get("/api/me", headers=auth_header(token))
        assert me.status_code == 200 and me.json() == {"id": uid, "email": "old@x.ru", "name": "Старый", "role": "user", "target_direction": None, "target_position": None, "study_pace": None, "interest_areas": [], "reminders_on": True, "email_verified": True}
        assert client.get("/api/me/state", headers=auth_header(token)).json()["state"] == {"k": 1}
        assert client.post("/api/auth/login", json={"email": "old@x.ru", "password": "oldpass123"}).status_code == 200

    with psycopg.connect(db_url) as c:
        role, status = c.execute(
            "SELECT a.role, s.code FROM accounts a JOIN statuses s ON s.id = a.status_id WHERE a.id = %s", (uid,)
        ).fetchone()
        assert (role, status) == ("user", "active")


def test_registration_sets_role_and_status(client, db_url):
    assert client.post("/api/auth/register", json={"email": "n@x.ru", "password": "secret123", "name": "N", "pd_consent": True}).status_code == 201
    with psycopg.connect(db_url) as c:
        row = c.execute(
            "SELECT a.role, s.entity_type, s.code, a.reminders_on, a.study_pace FROM accounts a JOIN statuses s ON s.id = a.status_id"
        ).fetchone()
    assert row == ("user", "account", "unconfirmed", True, None)


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE assessment_answers SET level = 4",
        "UPDATE assessment_answers SET level = -1",
        "UPDATE skill_requirements SET required_level = 4",
        "UPDATE career_plans SET pace = 1",
        "UPDATE career_plans SET pace = 41",
        "UPDATE accounts SET study_pace = 41",
        "UPDATE accounts SET role = 'superuser'",
        "UPDATE directions SET entry_threshold = 0",
        "UPDATE directions SET demand = 4",
        "UPDATE skills SET weight = 0",
        "UPDATE skills SET hours_per_level = 0",
        "UPDATE materials SET type = 'podcast'",
        "UPDATE materials SET difficulty = 4",
        "UPDATE plan_steps SET target_level = 0",
        "UPDATE skill_assessments SET readiness = 101",
    ],
)
def test_check_constraints(conn, data, sql):
    conn.execute(
        "INSERT INTO skill_requirements (position_id, skill_id, required_level, mandatory) VALUES (%s, %s, 2, true)",
        (data["position"], data["skill"]),
    )
    with pytest.raises(errors.CheckViolation):
        conn.execute(sql)


def test_unique_and_self_reference(conn, data):
    with pytest.raises(errors.UniqueViolation):
        conn.execute("INSERT INTO assessment_answers (assessment_id, skill_id, level) VALUES (%s, %s, 2)", (data["assessment"], data["skill"]))
    with pytest.raises(errors.CheckViolation):
        conn.execute("INSERT INTO skill_prerequisite (skill_id, prerequisite_id) VALUES (%s, %s)", (data["skill"], data["skill"]))
    conn.execute("INSERT INTO skill_prerequisite (skill_id, prerequisite_id) VALUES (%s, %s)", (data["skill2"], data["skill"]))
    conn.execute("INSERT INTO skill_requirements (position_id, skill_id, required_level) VALUES (%s, %s, 1)", (data["position"], data["skill"]))
    with pytest.raises(errors.UniqueViolation):
        conn.execute("INSERT INTO skill_requirements (position_id, skill_id, required_level) VALUES (%s, %s, 2)", (data["position"], data["skill"]))
    with pytest.raises(errors.UniqueViolation):
        conn.execute("INSERT INTO statuses (entity_type, code, title) VALUES ('plan', 'active', 'Дубль')")


def test_composition_cascades(conn, data):
    conn.execute("DELETE FROM career_plans WHERE id = %s", (data["plan"],))
    assert _count(conn, "plan_steps") == 0 and _count(conn, "plan_step_material") == 0
    assert _count(conn, "materials", "id = %s", (data["material"],)) == 1
    conn.execute("DELETE FROM skill_assessments WHERE id = %s", (data["assessment"],))
    assert _count(conn, "assessment_answers") == 0


def test_account_deletion_removes_user_data(conn, data):
    area = _insert(conn, "INSERT INTO interest_areas (title) VALUES ('Тестовая область') RETURNING id")
    conn.execute("INSERT INTO user_interest_area (account_id, interest_area_id) VALUES (%s, %s)", (data["account"], area))
    conn.execute("INSERT INTO email_outbox (account_id, to_email, subject, body, kind) VALUES (%s, 'u@x.ru', 's', 'b', 'reminder')", (data["account"],))
    conn.execute("INSERT INTO email_outbox (to_email, subject, body, kind) VALUES ('g@x.ru', 's', 'b', 'ticket_reply')")
    ticket = _insert(
        conn,
        "INSERT INTO feedback (account_id, name, email, message) VALUES (%s, 'User', 'u@x.ru', 'Private') RETURNING id",
        (data["account"],),
    )
    conn.execute("INSERT INTO faq_entries (ticket_id, question, answer) VALUES (%s, 'Public question', 'Public answer')", (ticket,))
    conn.execute("DELETE FROM accounts WHERE id = %s", (data["account"],))
    for table in ("skill_assessments", "assessment_answers", "career_plans", "plan_steps", "user_interest_area"):
        assert _count(conn, table) == 0, table
    assert _count(conn, "feedback", "id = %s", (ticket,)) == 0
    assert conn.execute("SELECT ticket_id, question, answer FROM faq_entries").fetchone() == (None, "Public question", "Public answer")
    assert conn.execute("SELECT to_email FROM email_outbox").fetchall() == [("g@x.ru",)]
    assert _count(conn, "directions", "id = %s", (data["direction"],)) == 1
    assert _count(conn, "interest_areas", "id = %s", (area,)) == 1
