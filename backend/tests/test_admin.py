import psycopg

from app.services import accounts

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


def setup_admin(client, db_url):
    data = register(client, email="admin@example.com").json()
    with psycopg.connect(db_url) as conn:
        accounts.set_role(conn, data["user"]["id"], "admin")
    return auth_header(data["token"])


def test_admin_user_actions_and_audit(client, db_url):
    admin = setup_admin(client, db_url)
    target = register(client, email="target@example.com").json()
    token = auth_header(target["token"])
    path = "/api/admin/users/" + str(target["user"]["id"])
    assert client.get("/api/admin/users").status_code == 401
    assert client.get("/api/admin/users", headers=token).status_code == 403
    rows = client.get("/api/admin/users?q=target", headers=admin).json()["items"]
    assert [r["email"] for r in rows] == ["target@example.com"]
    assert "password_hash" not in rows[0]
    assert client.patch(path + "/role", headers=admin, json={"role": "content_manager"}).status_code == 204
    assert client.get("/api/admin/emails", headers=token).status_code == 403
    assert client.post(path + "/block", headers=admin).status_code == 204
    assert client.get("/api/me", headers=token).status_code == 401
    assert client.post(path + "/unblock", headers=admin).status_code == 204
    items = client.get("/api/admin/audit", headers=admin).json()["items"]
    assert [r["action"] for r in items[:3]] == ["account.unblock", "account.block", "account.role"]
    assert all(r["actor_id"] is not None for r in items[:3])
    assert client.delete("/api/me", headers=admin).status_code == 409


def test_email_bodies_only_for_demo_and_reminder_run_is_audited(client, db_url, monkeypatch):
    admin = setup_admin(client, db_url)
    monkeypatch.setenv("DEMO_EMAILS", "Demo@example.com")
    with psycopg.connect(db_url) as conn:
        for email in ("demo@example.com", "private@example.com"):
            conn.execute(
                "INSERT INTO email_outbox (to_email, kind, subject, body) VALUES (%s, 'test', 'Subject', 'Body')", (email,)
            )
    rows = {r["to_email"]: r for r in client.get("/api/admin/emails", headers=admin).json()["items"]}
    assert rows["private@example.com"]["body"] is None and rows["private@example.com"]["subject"] is None
    assert rows["demo@example.com"]["body"] == "Body"
    result = client.post("/api/admin/reminders/send", headers=admin)
    assert result.json() == {"sent": 0, "skipped": 0, "failed": 0}
    row = client.get("/api/admin/audit", headers=admin).json()["items"][0]
    assert row["action"] == "reminders.send" and row["details"] == result.json()
