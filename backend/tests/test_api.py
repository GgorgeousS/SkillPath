from datetime import timedelta

import psycopg
import pytest

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_register_login_me_logout(client):
    res = register(client, email="User@Example.com")
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "user@example.com"
    assert client.get("/api/me", headers=auth_header(body["token"])).json()["name"] == "Катя"

    res = client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"})
    assert res.status_code == 200
    token = res.json()["token"]
    assert client.post("/api/auth/logout", headers=auth_header(token)).status_code == 204
    assert client.get("/api/me", headers=auth_header(token)).status_code == 401
    assert client.get("/api/me", headers=auth_header(body["token"])).status_code == 200


def test_register_duplicate_email(client):
    register(client)
    assert register(client, email="USER@example.com").status_code == 409


def test_register_validation(client):
    assert register(client, password="short").status_code == 422
    assert register(client, email="not-an-email").status_code == 422
    assert register(client, name="").status_code == 422


@pytest.mark.parametrize(
    "password, detail",
    [("abcdefgh", "Пароль должен содержать буквы и цифры"), ("12345678", "Пароль должен содержать буквы и цифры")],
)
def test_register_password_needs_letters_and_digits(client, password, detail):
    res = register(client, password=password)
    assert res.status_code == 422
    assert res.json()["detail"] == detail


@pytest.mark.parametrize("consent", [None, False])
def test_register_requires_pd_consent(client, db_url, consent):
    res = register(client, pd_consent=consent)
    assert res.status_code == 422
    assert res.json()["detail"] == "Нужно согласие на обработку персональных данных"
    with psycopg.connect(db_url) as c:
        assert c.execute("SELECT count(*) FROM accounts").fetchone()[0] == 0


def test_register_stores_pd_consent_date(client, db_url):
    assert register(client, password="пароль2026").status_code == 201
    with psycopg.connect(db_url) as c:
        consent_at, lag = c.execute(
            "SELECT pd_consent_at, now() - pd_consent_at FROM accounts WHERE email = 'user@example.com'"
        ).fetchone()
    assert consent_at is not None
    assert timedelta(0) <= lag < timedelta(minutes=1)


def test_login_wrong_password_and_unknown_email(client):
    register(client)
    bad = client.post("/api/auth/login", json={"email": "user@example.com", "password": "wrong123"})
    assert bad.status_code == 401
    unknown = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "secret123"})
    assert unknown.status_code == 401


def test_login_ip_limit_gives_429(client, monkeypatch):
    monkeypatch.setattr("app.routers.auth.LOGIN_IP_LIMIT", 4)
    payload = {"email": "nobody%d@example.com", "password": "wrong123"}
    codes = [client.post("/api/auth/login", json={**payload, "email": payload["email"] % i}).status_code for i in range(5)]
    assert codes == [401] * 4 + [429]


def test_protected_endpoints_require_token(client):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me/state", headers=auth_header("bad")).status_code == 401
    assert client.put("/api/me/state", json={"state": {}}).status_code == 401


def test_state_roundtrip(client):
    h = auth_header(register(client).json()["token"])
    assert client.get("/api/me/state", headers=h).json() == {"state": None, "updated_at": None}
    state = {"selected_direction": "Frontend", "skills": {"html": "yes"}}
    assert client.put("/api/me/state", json={"state": state}, headers=h).status_code == 200
    got = client.get("/api/me/state", headers=h).json()
    assert got["state"] == state and got["updated_at"]
    state["selected_direction"] = "Backend"
    client.put("/api/me/state", json={"state": state}, headers=h)
    assert client.get("/api/me/state", headers=h).json()["state"]["selected_direction"] == "Backend"


def test_state_too_large(client):
    h = auth_header(register(client).json()["token"])
    res = client.put("/api/me/state", json={"state": {"x": "a" * (512 * 1024)}}, headers=h)
    assert res.status_code == 413


def test_delete_account(client):
    token = register(client).json()["token"]
    client.post("/api/feedback", json={"name": "К", "email": "user@example.com", "message": "Привет!"}, headers=auth_header(token))
    assert client.delete("/api/me", headers=auth_header(token)).status_code == 204
    assert client.get("/api/me", headers=auth_header(token)).status_code == 401
    res = client.post("/api/auth/login", json={"email": "user@example.com", "password": "secret123"})
    assert res.status_code == 401


def test_feedback_anonymous_and_validation(client):
    res = client.post("/api/feedback", json={"name": "Гость", "email": "g@example.com", "message": "Всё работает"})
    assert res.status_code == 201 and res.json()["id"] > 0
    bad = client.post("/api/feedback", json={"name": "Гость", "email": "g@example.com", "message": "1"})
    assert bad.status_code == 422


def test_feedback_with_invalid_token_is_still_accepted(client):
    res = client.post(
        "/api/feedback",
        json={"name": "Гость", "email": "g@example.com", "message": "Сообщение"},
        headers=auth_header("expired"),
    )
    assert res.status_code == 201


def test_request_survives_dropped_db_connections(client, db_url):
    token = register(client).json()["token"]
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
            " WHERE datname = current_database() AND pid <> pg_backend_pid()"
        )
    assert client.get("/api/me", headers=auth_header(token)).status_code == 200
