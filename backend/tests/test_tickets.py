import shutil

import psycopg
from fastapi.testclient import TestClient

from app.config import MIGRATIONS_DIR
from app.factory import create_app
from app.migrate import apply_migrations

from .conftest import auth_header, register, requires_db
from .test_admin import setup_admin

pytestmark = requires_db
PAYLOAD = {"name": "User", "email": "user@example.com", "subject": "My plan", "message": "A support question"}


def test_ticket_lifecycle_and_notification(client, db_url):
    owner = auth_header(register(client).json()["token"])
    other = auth_header(register(client, email="other@example.com").json()["token"])
    admin = setup_admin(client, db_url)
    created = client.post("/api/feedback", json=PAYLOAD, headers=owner)
    assert created.status_code == 201 and created.json()["status"] == "new"
    number = created.json()["id"]
    path = f"/api/admin/tickets/{number}"
    assert client.get("/api/me/tickets").status_code == 401
    assert client.get("/api/me/tickets", headers=other).json() == {"items": []}
    assert client.get("/api/admin/tickets").status_code == 401
    assert client.get("/api/admin/tickets", headers=owner).status_code == 403
    assert client.patch(path, json={"status": "in_progress"}, headers=owner).status_code == 403
    listed = client.get("/api/admin/tickets?status=new", headers=admin).json()["items"][0]
    assert listed["id"] == number and listed["subject"] == PAYLOAD["subject"]
    assert client.patch(path, json={"status": "closed", "answer": "Too early"}, headers=admin).status_code == 409
    assert client.patch(path, json={"status": "in_progress"}, headers=admin).status_code == 204
    assert client.get("/api/admin/tickets?status=new", headers=admin).json() == {"items": []}
    working = client.get("/api/me/tickets", headers=owner).json()["items"][0]
    assert working["status"] == "in_progress" and working["answer"] is None
    assert client.patch(path, json={"status": "closed", "answer": "   "}, headers=admin).status_code == 422
    assert client.patch(path, json={"status": "closed"}, headers=admin).status_code == 409
    reply = {"status": "closed", "answer": "Open your plan and change the pace."}
    for _ in range(2):
        assert client.patch(path, json=reply, headers=admin).status_code == 204
    closed = client.get("/api/me/tickets", headers=owner).json()["items"][0]
    assert closed["id"] == number and closed["status"] == "closed"
    assert closed["answer"] == reply["answer"] and closed["answered_at"]
    assert "email" not in closed and "answered_by" not in closed
    assert client.patch(path, json={"status": "in_progress"}, headers=admin).status_code == 409
    assert client.patch("/api/admin/tickets/999999", json={"status": "in_progress"}, headers=admin).status_code == 404
    assert client.get(f"/api/me/tickets?before={number}", headers=owner).json() == {"items": []}
    with psycopg.connect(db_url) as conn:
        records = conn.execute("SELECT action, details FROM audit_log WHERE entity_type = 'ticket' ORDER BY id").fetchall()
        assert [r[0] for r in records] == ["ticket.status", "ticket.reply"]
        assert records[-1][1] == {"before": "in_progress", "after": "closed"}
        letters = conn.execute("SELECT to_email, body FROM email_outbox WHERE kind = 'ticket_reply'").fetchall()
        assert len(letters) == 1 and letters[0][0] == PAYLOAD["email"]
        assert reply["answer"] not in letters[0][1]


def test_guest_ticket_and_subject_validation(client, db_url):
    admin = setup_admin(client, db_url)
    assert client.post("/api/feedback", json={**PAYLOAD, "subject": "   "}).status_code == 422
    created = client.post("/api/feedback", json=PAYLOAD)
    assert created.status_code == 201
    path = f"/api/admin/tickets/{created.json()['id']}"
    assert client.patch(path, headers=admin, json={"status": "in_progress"}).status_code == 204
    assert client.patch(path, headers=admin, json={"status": "closed", "answer": "Reply for guest"}).status_code == 204
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT account_id, body FROM email_outbox WHERE kind = 'ticket_reply'").fetchone() == (
            None, "Reply for guest",
        )


def test_legacy_feedback_keeps_number_and_gets_new_status(db_url, tmp_path):
    for migration in MIGRATIONS_DIR.glob("*.sql"):
        if migration.name < "009":
            shutil.copy(migration, tmp_path)
    with psycopg.connect(db_url, autocommit=True) as conn:
        apply_migrations(conn, tmp_path)
        number = conn.execute(
            "INSERT INTO feedback (name, email, message) VALUES ('Old', 'old@example.com', 'Legacy message') RETURNING id"
        ).fetchone()[0]
    with TestClient(create_app(db_url)) as client:
        admin = setup_admin(client, db_url)
        row = client.get("/api/admin/tickets?status=new", headers=admin).json()["items"][0]
        assert row["id"] == number and row["message"] == "Legacy message"
        assert row["subject"] and row["status"] == "new"
