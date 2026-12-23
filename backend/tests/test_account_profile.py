import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import httpx
import psycopg
import pytest

from app.security import token_hash
from app.config import MIGRATIONS_DIR, ResendSettings
from app.migrate import apply_migrations
from app.deps import require_user
from app.services import accounts
from app.services.resend import ResendSender
from .conftest import auth_header, register, requires_db
from .test_admin import setup_admin

pytestmark = requires_db


def test_migration_confirms_existing_accounts_and_preserves_profile(db_url, tmp_path):
    for path in MIGRATIONS_DIR.glob("*.sql"):
        if path.name < "011":
            shutil.copy(path, tmp_path)
    with psycopg.connect(db_url, autocommit=True) as conn:
        apply_migrations(conn, tmp_path)
        for code in ("active", "unconfirmed", "blocked"):
            conn.execute(
                "INSERT INTO accounts (email, name, password_hash, status_id) "
                "VALUES (%s, 'Original', 'hash', (SELECT id FROM statuses WHERE entity_type = 'account' AND code = %s))",
                (code + "@example.com", code),
            )
        conn.execute("INSERT INTO user_state (account_id, state) SELECT id, "
                     "'{\"profile\": {\"name\": \"Updated\", \"phone\": \"123\"}, \"history\": [1], \"plan\": {\"pace\": \"light\"}}'::jsonb FROM accounts")
        assert apply_migrations(conn) == ["011_account_tokens", "012_knowledge_materials", "013_daily_tasks", "014_daily_curriculum", "015_ticket_reply_read", "016_faq_entries", "017_account_contact_cascade", "018_email_delivery_status", "019_senior_positions"]
        assert conn.execute("SELECT count(*) FROM accounts WHERE email_verified_at IS NOT NULL AND name = 'Updated'").fetchone()[0] == 3
        assert conn.execute("SELECT count(*) FROM accounts a JOIN statuses s ON s.id = a.status_id WHERE s.code = 'blocked'").fetchone()[0] == 1
        states = conn.execute("SELECT state FROM user_state").fetchall()
        assert all(row[0] == {"history": [1], "plan": {"pace": "light"}} for row in states)
        assert apply_migrations(conn) == []


def latest_token(db_url, purpose):
    with psycopg.connect(db_url) as conn:
        text = conn.execute("SELECT body FROM email_outbox WHERE kind = %s ORDER BY id DESC LIMIT 1", (purpose,)).fetchone()[0]
    return re.search(r"token=([A-Za-z0-9_-]+)", text)[1]


def forgot(client, email="user@example.com"):
    return client.post("/api/auth/forgot-password", json={"email": email})


def reset(client, token, password="newsecret456"):
    return client.post("/api/auth/reset-password", json={"token": token, "password": password})


def test_resend_delivers_usable_links_without_storing_their_bodies(client, db_url, monkeypatch):
    admin = setup_admin(client, db_url)
    monkeypatch.setenv("DEMO_EMAILS", "admin@example.com,user@example.com")
    requests = []
    settings = ResendSettings("fake-api-key", "SkillPath <no-reply@mail.example.com>", "https://learn.example.com")

    def provider(request):
        requests.append(request)
        if len(requests) == 1:
            raise httpx.ReadTimeout("Temporary failure", request=request)
        return httpx.Response(200, json={"id": f"provider-{len(requests)}"})

    with httpx.Client(transport=httpx.MockTransport(provider)) as transport:
        client.app.state.auth_mailer = ResendSender(transport, settings)
        data = register(client).json()
        assert len(requests) == 2
        assert requests[0].headers["Idempotency-Key"] == requests[1].headers["Idempotency-Key"]
        assert requests[0].content == requests[1].content
        mail = json.loads(requests[1].content)
        assert mail["from"] == settings.sender and mail["to"] == ["user@example.com"]
        assert str(requests[1].url) == "https://api.resend.com/emails"
        assert requests[1].headers["Authorization"] == "Bearer fake-api-key"
        confirm_token = re.search(r"https://learn\.example\.com/#/confirm-email\?token=([\w-]+)", mail["text"])[1]
        assert client.post("/api/auth/confirm-email", json={"token": confirm_token}).status_code == 200
        assert client.post("/api/auth/confirm-email", json={"token": confirm_token}).status_code == 400
        recovery = forgot(client)
        assert recovery.status_code == 200
        assert forgot(client, "unknown@example.com").json() == recovery.json()
        assert len(requests) == 3 and requests[2].headers["Idempotency-Key"] != requests[1].headers["Idempotency-Key"]
        mail = json.loads(requests[2].content)
        recovery_token = re.search(r"https://learn\.example\.com/#/reset-password\?token=([\w-]+)", mail["text"])[1]
        assert reset(client, recovery_token).status_code == 200
        assert client.get("/api/me", headers=auth_header(data["token"])).status_code == 401
        assert client.post("/api/auth/login", json={"email": "user@example.com", "password": "newsecret456"}).status_code == 200
        rows = client.get("/api/admin/emails", headers=admin).json()["items"]
        assert all(row["body"] is None for row in rows)
    with psycopg.connect(db_url) as conn:
        rows = conn.execute(
            "SELECT kind, body, delivery_status, provider_message_id FROM email_outbox"
            " WHERE to_email = 'user@example.com' ORDER BY id"
        ).fetchall()
    assert rows == [
        ("confirm_email", None, "accepted", "provider-2"),
        ("reset_password", None, "accepted", "provider-3"),
    ]


def test_resend_rejection_is_recorded_without_exposing_provider_details(client, db_url, caplog):
    requests = []

    def provider(request):
        requests.append(request)
        return httpx.Response(403, json={"message": "provider-internal-details"})

    settings = ResendSettings("fake-api-key", "no-reply@mail.example.com", "https://learn.example.com")
    with httpx.Client(transport=httpx.MockTransport(provider)) as transport:
        client.app.state.auth_mailer = ResendSender(transport, settings)
        registration = register(client)
        assert registration.status_code == 201
        headers = auth_header(registration.json()["token"])
        resend = client.post("/api/auth/resend-confirmation", headers=headers)
        assert resend.status_code == 503
        assert forgot(client).status_code == 200
        assert client.get("/api/me", headers=headers).status_code == 200
        assert len(requests) == 3
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT delivery_status, body FROM email_outbox").fetchall() == [("failed", None)] * 3
    assert "provider-internal-details" not in caplog.text and "fake-api-key" not in caplog.text


def test_confirmation_once_preserves_sessions_and_lock(client, db_url):
    data = register(client).json()
    h = auth_header(data["token"])
    assert client.get("/api/me", headers=h).json()["email_verified"] is False
    assert client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).status_code == 200
    token = latest_token(db_url, "confirm_email")
    with psycopg.connect(db_url) as conn:
        digest, ttl = conn.execute("SELECT token_hash, expires_at - created_at FROM account_tokens").fetchone()
        assert digest == token_hash(token) and ttl.total_seconds() == 86400
        conn.execute("UPDATE accounts SET failed_attempts = 5, locked_until = now() + interval '15 minutes'")
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 200
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 400
    assert client.get("/api/me", headers=h).json()["email_verified"] is True
    assert client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).status_code == 423


def test_resend_invalidates_previous_token_and_is_limited(client, db_url):
    h = auth_header(register(client).json()["token"])
    old = latest_token(db_url, "confirm_email")
    assert client.post("/api/auth/resend-confirmation", headers=h).status_code == 200
    token = latest_token(db_url, "confirm_email")
    assert token != old
    assert client.post("/api/auth/confirm-email", json={"token": old}).status_code == 400
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 200
    with psycopg.connect(db_url) as conn:
        count = conn.execute("SELECT count(*) FROM email_outbox").fetchone()[0]
    for _ in range(2):
        assert client.post("/api/auth/resend-confirmation", headers=h).status_code == 200
    assert client.post("/api/auth/resend-confirmation", headers=h).status_code == 429
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM email_outbox").fetchone()[0] == count


@pytest.mark.parametrize("purpose", ["confirm_email", "reset_password"])
def test_expired_wrong_purpose_and_unknown_tokens(client, db_url, purpose):
    register(client)
    if purpose == "reset_password":
        forgot(client)
    token = latest_token(db_url, purpose)
    wrong = reset(client, token) if purpose == "confirm_email" else client.post("/api/auth/confirm-email", json={"token": token})
    assert wrong.status_code == 400
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE account_tokens SET expires_at = now() - interval '1 second'")
    path = "/api/auth/confirm-email" if purpose == "confirm_email" else "/api/auth/reset-password"
    for value in (token, "x" * 43):
        assert client.post(path, json={"token": value, "password": "newsecret456"}).status_code == 400


def test_reset_is_one_time_revokes_sessions_and_keeps_login_lock(client, db_url):
    data = register(client).json()
    second = client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).json()
    assert forgot(client).json() == forgot(client, "unknown@example.com").json()
    old = latest_token(db_url, "reset_password")
    forgot(client)
    token = latest_token(db_url, "reset_password")
    assert reset(client, old).status_code == 400
    assert reset(client, token, "abcdefgh").status_code == 422
    with psycopg.connect(db_url) as conn:
        ttl = conn.execute("SELECT expires_at - created_at FROM account_tokens WHERE purpose = 'reset_password'").fetchone()[0]
        assert ttl.total_seconds() == 3600
        conn.execute("UPDATE accounts SET failed_attempts = 5, locked_until = now() + interval '15 minutes'")
    assert reset(client, token).status_code == 200
    assert reset(client, token).status_code == 400
    for session in (data, second):
        assert client.get("/api/me", headers=auth_header(session["token"])).status_code == 401
    creds = {"email": "user@example.com", "password": "newsecret456"}
    assert client.post("/api/auth/login", json=creds).status_code == 423
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE accounts SET locked_until = now() - interval '1 second'")
    assert client.post("/api/auth/login", json=creds).status_code == 200
    assert client.post("/api/auth/login", json={**creds, "password": "secret123"}).status_code == 401
    assert client.get("/api/me", headers=auth_header(client.post("/api/auth/login", json=creds).json()["token"])).json()["email_verified"] is False


@pytest.mark.parametrize("purpose", ["confirm_email", "reset_password"])
def test_parallel_consumption_only_once(client, db_url, purpose):
    register(client)
    if purpose == "reset_password":
        forgot(client)
    token = latest_token(db_url, purpose)
    path = "/api/auth/confirm-email" if purpose == "confirm_email" else "/api/auth/reset-password"
    with ThreadPoolExecutor(max_workers=2) as executor:
        codes = list(executor.map(lambda _: client.post(path, json={"token": token, "password": "newsecret456"}).status_code, range(2)))
    assert sorted(codes) == [200, 400]


def test_profile_canonical_name_notifications_and_clean_state(client, db_url):
    data = register(client).json()
    h = auth_header(data["token"])
    state = {"profile": {"name": "Duplicate", "last_name": "Old", "phone": "123", "persona_type": "student"}, "history": [{"text": "step"}], "plan": {"pace": "light"}}
    client.put("/api/me/state", headers=h, json={"state": state})
    assert client.put("/api/me/profile", headers=h, json={"name": "  New  ", "reminders_on": False}).json() == {"name": "New", "reminders_on": False}
    me = client.get("/api/me", headers=h).json()
    assert me["name"] == "New" and me["reminders_on"] is False
    got = client.get("/api/me/state", headers=h).json()["state"]
    assert "profile" not in got and got["history"] == state["history"] and got["plan"] == state["plan"]
    assert client.put("/api/me/profile", headers=h, json={"name": "  ", "reminders_on": True}).status_code == 422
    assert client.put("/api/me/profile", headers=h, json={"name": "x" * 101, "reminders_on": True}).status_code == 422
    assert client.put("/api/me/profile", json={"name": "New", "reminders_on": True}).status_code == 401


def test_change_password_current_session_only_and_invalidates_reset(client, db_url):
    h = auth_header(register(client).json()["token"])
    other = auth_header(client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).json()["token"])
    forgot(client)
    token = latest_token(db_url, "reset_password")
    payload = {"current_password": "wrong", "password": "newsecret456"}
    assert client.post("/api/me/password", headers=h, json=payload).status_code == 400
    assert client.post("/api/me/password", headers=h, json={"current_password": "secret123", "password": "abcdefgh"}).status_code == 422
    assert client.post("/api/me/password", headers=h, json={**payload, "current_password": "secret123"}).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 200
    assert client.get("/api/me", headers=other).status_code == 401
    assert reset(client, token).status_code == 400


@pytest.mark.parametrize("path, payload", [
    ("/api/me/profile", {"name": "New", "reminders_on": False}),
    ("/api/me/password", {"current_password": "secret123", "password": "newsecret456"}),
])
def test_session_revoked_between_authentication_and_change(client, db_url, path, payload):
    data = register(client).json()
    user = {**data["user"], "token": data["token"]}
    # Имитируем отзыв сессии после require_user, до получения блокировки аккаунта.
    client.app.dependency_overrides[require_user] = lambda: user
    try:
        with psycopg.connect(db_url) as conn:
            conn.execute("DELETE FROM sessions WHERE account_id = %s", (user["id"],))
        call = client.put if path.endswith("profile") else client.post
        assert call(path, json=payload).status_code == 401
        with psycopg.connect(db_url) as conn:
            assert conn.execute("SELECT name, reminders_on FROM accounts WHERE id = %s", (user["id"],)).fetchone() == ("Катя", True)
    finally:
        client.app.dependency_overrides.clear()


def test_notifier_failure_registration_and_retry(client, db_url, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr("app.services.account_tokens.EmailNotifier.send", lambda *a, **k: False)
        data = register(client).json()
        assert client.get("/api/me", headers=auth_header(data["token"])).status_code == 200
        assert client.post("/api/auth/resend-confirmation", headers=auth_header(data["token"])).status_code == 503
        assert forgot(client).status_code == 200
    assert client.post("/api/auth/resend-confirmation", headers=auth_header(data["token"])).status_code == 200
    assert client.post("/api/auth/confirm-email", json={"token": latest_token(db_url, "confirm_email")}).status_code == 200


def test_blocked_deleted_accounts_and_rate_limits(client, db_url):
    data = register(client).json()
    token = latest_token(db_url, "confirm_email")
    forgot(client)
    recovery = latest_token(db_url, "reset_password")
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'blocked')")
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 400
    assert reset(client, recovery).status_code == 400
    assert forgot(client).status_code == 200
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM email_outbox WHERE kind = 'reset_password'").fetchone()[0] == 1
        conn.execute("DELETE FROM accounts WHERE id = %s", (data["user"]["id"],))
        assert conn.execute("SELECT count(*) FROM account_tokens").fetchone()[0] == 0
    assert client.post("/api/auth/confirm-email", json={"token": token}).status_code == 400
    assert forgot(client).status_code == 200
    assert forgot(client).status_code == 429
    for _ in range(3):
        assert forgot(client, "unknown@example.com").status_code == 200
    assert forgot(client, "unknown@example.com").status_code == 429


@pytest.mark.parametrize("confirmed", [False, True])
def test_unblock_restores_email_status(client, db_url, confirmed):
    data = register(client).json()
    if confirmed:
        assert client.post("/api/auth/confirm-email", json={"token": latest_token(db_url, "confirm_email")}).status_code == 200
    with psycopg.connect(db_url) as conn:
        accounts.block_account(conn, data["user"]["id"])
    with psycopg.connect(db_url) as conn:
        accounts.unblock_account(conn, data["user"]["id"])
        code = conn.execute("SELECT s.code FROM accounts a JOIN statuses s ON s.id = a.status_id").fetchone()[0]
        assert code == ("active" if confirmed else "unconfirmed")
    assert client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).status_code == 200
