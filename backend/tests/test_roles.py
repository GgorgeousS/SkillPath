import importlib.util
from pathlib import Path

import psycopg
import pytest
from fastapi import Depends

from app.deps import require_role
from app.services import accounts

from .conftest import auth_header, register, requires_db

pytestmark = requires_db

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "set_role.py"


def run(db_url, sql, params=()):
    with psycopg.connect(db_url) as c:
        return c.execute(sql, params).fetchall() if sql.lstrip().upper().startswith("SELECT") else c.execute(sql, params)


def make(client, email):
    data = register(client, email=email).json()
    return data["user"]["id"], auth_header(data["token"])


@pytest.fixture
def guarded(client):
    app = client.app
    app.add_api_route("/api/_t/cm", lambda user=Depends(require_role("content_manager")): {"role": user["role"]})
    app.add_api_route("/api/_t/admin", lambda user=Depends(require_role("admin")): {"role": user["role"]})
    app.add_api_route("/api/_t/both", lambda user=Depends(require_role("content_manager", "admin")): {"role": user["role"]})
    return client


def test_role_in_auth_and_me(client):
    data = register(client).json()
    assert data["user"]["role"] == "user"
    login = client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"}).json()
    assert login["user"]["role"] == "user"
    me = client.get("/api/me", headers=auth_header(login["token"])).json()
    assert me["role"] == "user"


def test_guest_gets_401(guarded):
    for path in ("cm", "admin", "both"):
        assert guarded.get("/api/_t/" + path).status_code == 401


def test_user_gets_403(guarded):
    _, h = make(guarded, "u@example.com")
    for path in ("cm", "admin", "both"):
        res = guarded.get("/api/_t/" + path, headers=h)
        assert res.status_code == 403 and res.json()["detail"] == "Недостаточно прав"


def test_roles_are_not_hierarchical(guarded, db_url):
    cm, h_cm = make(guarded, "cm@example.com")
    ad, h_ad = make(guarded, "ad@example.com")
    run(db_url, "UPDATE accounts SET role = 'content_manager' WHERE id = %s", (cm,))
    run(db_url, "UPDATE accounts SET role = 'admin' WHERE id = %s", (ad,))
    assert guarded.get("/api/_t/cm", headers=h_cm).json() == {"role": "content_manager"}
    assert guarded.get("/api/_t/admin", headers=h_cm).status_code == 403
    assert guarded.get("/api/_t/admin", headers=h_ad).json() == {"role": "admin"}
    assert guarded.get("/api/_t/cm", headers=h_ad).status_code == 403  # админ не заменяет КМ
    assert guarded.get("/api/_t/both", headers=h_cm).status_code == 200
    assert guarded.get("/api/_t/both", headers=h_ad).status_code == 200


def test_role_change_applies_to_open_session(guarded, db_url):
    uid, h = make(guarded, "u@example.com")
    assert guarded.get("/api/_t/admin", headers=h).status_code == 403
    run(db_url, "UPDATE accounts SET role = 'admin' WHERE id = %s", (uid,))
    assert guarded.get("/api/_t/admin", headers=h).status_code == 200
    run(db_url, "UPDATE accounts SET role = 'user' WHERE id = %s", (uid,))
    assert guarded.get("/api/_t/admin", headers=h).status_code == 403


def test_set_role_service(client, db_url):
    uid, _ = make(client, "u@example.com")
    with psycopg.connect(db_url) as conn:
        assert accounts.set_role(conn, uid, "content_manager") == "user"
        with pytest.raises(accounts.UnknownRole):
            accounts.set_role(conn, uid, "boss")
        with pytest.raises(accounts.UnknownAccount):
            accounts.set_role(conn, 99999, "admin")
    assert run(db_url, "SELECT role FROM accounts WHERE id = %s", (uid,))[0][0] == "content_manager"


def test_last_admin_keeps_role(client, db_url):
    a1, _ = make(client, "a1@example.com")
    a2, _ = make(client, "a2@example.com")
    with psycopg.connect(db_url) as conn:
        accounts.set_role(conn, a1, "admin")
    with psycopg.connect(db_url) as conn:
        with pytest.raises(accounts.LastAdmin):
            accounts.set_role(conn, a1, "user")
        accounts.set_role(conn, a2, "admin")
        assert accounts.set_role(conn, a1, "user") == "admin"  # теперь администратор не один
        with pytest.raises(accounts.LastAdmin):
            accounts.set_role(conn, a2, "content_manager")
    assert run(db_url, "SELECT role FROM accounts WHERE id = %s", (a2,))[0][0] == "admin"


def test_blocked_admin_does_not_count(client, db_url):
    a1, _ = make(client, "a1@example.com")
    a2, _ = make(client, "a2@example.com")
    run(db_url, "UPDATE accounts SET role = 'admin' WHERE id IN (%s, %s)", (a1, a2))
    run(db_url, "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'blocked') WHERE id = %s", (a2,))
    with psycopg.connect(db_url) as conn:
        with pytest.raises(accounts.LastAdmin):
            accounts.set_role(conn, a1, "user")


@pytest.fixture
def script(monkeypatch, db_url):
    monkeypatch.setenv("DATABASE_URL", db_url)
    spec = importlib.util.spec_from_file_location("set_role_tool", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


def test_script_sets_role(client, db_url, script, capsys):
    uid, _ = make(client, "boss@example.com")
    assert script(["set_role.py", "Boss@Example.com", "admin"]) == 0
    assert "user -> admin" in capsys.readouterr().out
    assert run(db_url, "SELECT role FROM accounts WHERE id = %s", (uid,))[0][0] == "admin"


def test_script_errors(client, db_url, script, capsys):
    uid, _ = make(client, "boss@example.com")
    assert script(["set_role.py", "boss@example.com"]) == 2
    assert script(["set_role.py", "boss@example.com", "boss"]) == 2
    assert script(["set_role.py", "none@example.com", "admin"]) == 1
    assert script(["set_role.py", "boss@example.com", "admin"]) == 0
    assert script(["set_role.py", "boss@example.com", "user"]) == 1  # последний администратор
    out = capsys.readouterr().out
    assert "не найдена" in out and "последнего администратора" in out
    assert run(db_url, "SELECT role FROM accounts WHERE id = %s", (uid,))[0][0] == "admin"
