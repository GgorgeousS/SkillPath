import psycopg

from app.services import accounts, audit

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


def test_audit_role_access_and_transaction(client, db_url):
    data = register(client).json()
    account_id = data["user"]["id"]
    headers = auth_header(data["token"])
    assert client.get("/api/admin/audit").status_code == 401
    assert client.get("/api/admin/audit", headers=headers).status_code == 403
    with psycopg.connect(db_url) as conn:
        accounts.set_role(conn, account_id, "admin")
    with psycopg.connect(db_url) as conn:
        audit.record(conn, account_id, "test.rollback", "account", account_id)
        conn.rollback()

    row = client.get("/api/admin/audit?limit=1", headers=headers).json()["items"][0]
    assert row["action"] == "account.role"
    assert row["details"] == {"before": "user", "after": "admin"}
    assert client.get(f"/api/admin/audit?before={row['id']}", headers=headers).json() == {"items": []}
