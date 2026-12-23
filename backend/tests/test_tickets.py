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
    assert client.get("/api/me/tickets", headers=other).json() == {"items": [], "unread_replies": 0}
    read_path = f"/api/me/tickets/{number}/read"
    assert client.put(read_path).status_code == 401
    assert client.put(read_path, headers=owner).status_code == 404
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
    inbox = client.get("/api/me/tickets", headers=owner).json()
    closed = inbox["items"][0]
    assert closed["id"] == number and closed["status"] == "closed"
    assert closed["answer"] == reply["answer"] and closed["answered_at"]
    assert closed["unread_reply"] is True and inbox["unread_replies"] == 1
    assert "email" not in closed and "answered_by" not in closed
    assert client.patch(path, json={"status": "in_progress"}, headers=admin).status_code == 409
    assert client.patch("/api/admin/tickets/999999", json={"status": "in_progress"}, headers=admin).status_code == 404
    assert client.get(f"/api/me/tickets?before={number}", headers=owner).json() == {"items": [], "unread_replies": 1}
    assert client.get("/api/me/tickets?unread_only=true", headers=owner).json() == inbox
    assert client.put(read_path, headers=other).status_code == 404
    for _ in range(2):
        assert client.put(read_path, headers=owner).status_code == 204
    assert client.get("/api/me/tickets?unread_only=true", headers=owner).json() == {"items": [], "unread_replies": 0}
    read = client.get("/api/me/tickets", headers=owner).json()["items"][0]
    assert read["answer"] == reply["answer"] and read["unread_reply"] is False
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


def test_admin_publishes_separate_faq_entry_from_answered_ticket(client, db_url):
    owner = auth_header(register(client).json()["token"])
    admin = setup_admin(client, db_url)
    ticket_id = client.post("/api/feedback", headers=owner, json=PAYLOAD).json()["id"]
    path = f"/api/admin/tickets/{ticket_id}"
    entry = {"question": "Can I change my plan?", "answer": "Change the pace in your career plan."}

    assert client.get("/api/faq").json() == {"items": []}
    assert client.put(path + "/faq", headers=owner, json=entry).status_code == 403
    assert client.put(path + "/faq", headers=admin, json=entry).status_code == 409
    assert client.patch(path, headers=admin, json={"status": "in_progress"}).status_code == 204
    private_reply = "Private answer for this account"
    assert client.patch(path, headers=admin, json={"status": "closed", "answer": private_reply}).status_code == 204
    assert client.put(path + "/faq", headers=admin, json={**entry, "question": "  "}).status_code == 422
    for _ in range(2):
        assert client.put(path + "/faq", headers=admin, json=entry).status_code == 204
    public = client.get("/api/faq").json()["items"]
    assert public == [{"id": public[0]["id"], "q": entry["question"], "a": entry["answer"]}]
    admin_ticket = client.get("/api/admin/tickets", headers=admin).json()["items"][0]
    assert admin_ticket["faq_question"] == entry["question"] and admin_ticket["faq_answer"] == entry["answer"]
    assert client.put(path + "/faq", headers=admin, json={**entry, "answer": "Choose a new weekly pace."}).status_code == 204
    assert client.get("/api/faq").json()["items"] == [{**public[0], "a": "Choose a new weekly pace."}]
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM audit_log WHERE action = 'faq.publish'").fetchone()[0] == 2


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
