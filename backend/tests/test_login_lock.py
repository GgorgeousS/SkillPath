import threading

import psycopg
import pytest

from app.services import accounts, login_guard

from .conftest import auth_header, register, requires_db

pytestmark = requires_db

GOOD = {"email": "user@example.com", "password": "secret123"}
BAD = {"email": "user@example.com", "password": "wrong123"}


def login(client, body):
    return client.post("/api/auth/login", json=body)


def q(db_url, sql, params=()):
    with psycopg.connect(db_url) as c:
        return c.execute(sql, params).fetchall()


def run(db_url, sql, params=()):
    with psycopg.connect(db_url) as c:
        c.execute(sql, params)


def attempts(db_url, email="user@example.com"):
    return q(db_url, "SELECT failed_attempts, locked_until IS NOT NULL FROM accounts WHERE email = %s", (email,))[0]


def lock_expired(db_url, email="user@example.com"):
    run(db_url, "UPDATE accounts SET locked_until = now() - interval '1 second' WHERE email = %s", (email,))


def test_five_failures_lock_for_fifteen_minutes(client, db_url):
    register(client)
    codes = [login(client, BAD).status_code for _ in range(5)]
    assert codes == [401] * 4 + [423]
    assert attempts(db_url) == (0, True)
    minutes = q(db_url, "SELECT locked_until - now() FROM accounts WHERE email = 'user@example.com'")[0][0].total_seconds()
    assert 14 * 60 < minutes <= 15 * 60
    res = login(client, BAD)
    assert res.status_code == 423 and res.json()["detail"] == "Слишком много неудачных попыток. Попробуйте через 15 мин"


def test_correct_password_does_not_open_lock(client, db_url):
    register(client)
    for _ in range(5):
        login(client, BAD)
    res = login(client, GOOD)
    assert res.status_code == 423 and "15 мин" in res.json()["detail"]
    assert q(db_url, "SELECT count(*) FROM sessions")[0][0] == 1  # только сессия регистрации


def test_lock_ends_and_login_works(client, db_url):
    register(client)
    for _ in range(5):
        login(client, BAD)
    lock_expired(db_url)
    assert login(client, GOOD).status_code == 200
    assert attempts(db_url) == (0, False)


def test_after_lock_counter_starts_over(client, db_url):
    register(client)
    for _ in range(5):
        login(client, BAD)
    lock_expired(db_url)
    codes = [login(client, BAD).status_code for _ in range(5)]
    assert codes == [401] * 4 + [423]


def test_success_resets_counter(client, db_url):
    register(client)
    for _ in range(4):
        assert login(client, BAD).status_code == 401
    assert attempts(db_url)[0] == 4
    assert login(client, GOOD).status_code == 200
    assert attempts(db_url) == (0, False)
    assert [login(client, BAD).status_code for _ in range(4)] == [401] * 4  # счёт начался заново


def test_unknown_email_behaves_the_same(client, db_url):
    ghost = {"email": "ghost@example.com", "password": "wrong123"}
    codes = [login(client, ghost).status_code for _ in range(5)]
    assert codes == [401] * 4 + [423]
    res = login(client, {**ghost, "password": "secret123"})
    assert res.status_code == 423 and res.json()["detail"] == "Слишком много неудачных попыток. Попробуйте через 15 мин"
    assert q(db_url, "SELECT count(*) FROM accounts WHERE email = 'ghost@example.com'")[0][0] == 0
    stored = q(db_url, "SELECT email_hash FROM login_failures")
    assert stored == [(login_guard.email_key("ghost@example.com"),)]  # адрес в открытом виде не хранится
    run(db_url, "UPDATE login_failures SET locked_until = now() - interval '1 second'")
    assert login(client, ghost).status_code == 401


def test_email_case_shares_one_counter(client, db_url):
    register(client)
    for email in ("USER@example.com", "uSer@example.com", "User@Example.com", "user@example.com", "USER@EXAMPLE.COM"):
        res = login(client, {"email": email, "password": "wrong123"})
    assert res.status_code == 423


def test_ip_limit_applies_to_all_addresses(client, db_url, monkeypatch):
    monkeypatch.setattr("app.routers.auth.LOGIN_IP_LIMIT", 6)
    codes = [login(client, {"email": "u%d@example.com" % i, "password": "wrong123"}).status_code for i in range(7)]
    assert codes == [401] * 6 + [429]


def test_ip_limit_does_not_fire_before_account_lock(client):
    register(client)
    codes = [login(client, BAD).status_code for _ in range(6)]
    assert 429 not in codes and codes[4:] == [423, 423]


def test_ip_limit_counts_failures_only(client, monkeypatch):
    monkeypatch.setattr("app.routers.auth.LOGIN_IP_LIMIT", 3)
    register(client)
    assert all(login(client, GOOD).status_code == 200 for _ in range(6))
    assert login(client, BAD).status_code == 401


def test_blocked_status_denies_login_and_requests(client, db_url):
    data = register(client).json()
    h = auth_header(data["token"])
    uid = data["user"]["id"]
    assert client.get("/api/me", headers=h).status_code == 200
    run(db_url, "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'blocked') WHERE id = %s", (uid,))
    res = login(client, GOOD)
    assert res.status_code == 403 and res.json()["detail"] == "Учётная запись заблокирована"
    assert login(client, BAD).status_code == 401  # неверный пароль не раскрывает статус
    res = client.get("/api/me", headers=h)
    assert res.status_code == 403


def test_deleted_status_is_like_unknown(client, db_url):
    data = register(client).json()
    run(db_url, "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'deleted')")
    assert login(client, GOOD).status_code == 401
    assert client.get("/api/me", headers=auth_header(data["token"])).status_code == 401


def test_unconfirmed_may_log_in(client, db_url):
    register(client)
    run(db_url, "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'unconfirmed')")
    res = login(client, GOOD)
    assert res.status_code == 200
    assert client.get("/api/me", headers=auth_header(res.json()["token"])).status_code == 200


def test_block_account_ends_all_sessions(client, db_url):
    data = register(client).json()
    token2 = login(client, GOOD).json()["token"]
    uid = data["user"]["id"]
    with psycopg.connect(db_url) as conn:
        accounts.block_account(conn, uid)
    assert q(db_url, "SELECT count(*) FROM sessions WHERE account_id = %s", (uid,))[0][0] == 0
    assert client.get("/api/me", headers=auth_header(token2)).status_code == 401
    assert login(client, GOOD).status_code == 403
    with psycopg.connect(db_url) as conn:
        accounts.unblock_account(conn, uid)
    assert login(client, GOOD).status_code == 200


def test_unblock_clears_lock(client, db_url):
    uid = register(client).json()["user"]["id"]
    for _ in range(5):
        login(client, BAD)
    with psycopg.connect(db_url) as conn:
        accounts.block_account(conn, uid)
        accounts.unblock_account(conn, uid)
    assert attempts(db_url) == (0, False)
    assert login(client, GOOD).status_code == 200


def test_unblock_leaves_other_statuses(client, db_url):
    uid = register(client).json()["user"]["id"]
    run(db_url, "UPDATE accounts SET status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'unconfirmed')")
    with psycopg.connect(db_url) as conn:
        accounts.unblock_account(conn, uid)
        with pytest.raises(accounts.UnknownAccount):
            accounts.unblock_account(conn, 999999)
    assert q(db_url, "SELECT s.code FROM accounts a JOIN statuses s ON s.id = a.status_id")[0][0] == "unconfirmed"


def test_last_admin_cannot_be_blocked(client, db_url):
    a1 = register(client, email="a1@example.com").json()["user"]["id"]
    a2 = register(client, email="a2@example.com").json()["user"]["id"]
    run(db_url, "UPDATE accounts SET role = 'admin' WHERE id IN (%s, %s)", (a1, a2))
    with psycopg.connect(db_url) as conn:
        accounts.block_account(conn, a2)
    with psycopg.connect(db_url) as conn:
        with pytest.raises(accounts.LastAdmin):
            accounts.block_account(conn, a1)
        with pytest.raises(accounts.UnknownAccount):
            accounts.block_account(conn, 999999)
    assert q(db_url, "SELECT s.code FROM accounts a JOIN statuses s ON s.id = a.status_id WHERE a.id = %s", (a1,))[0][0] == "unconfirmed"


def test_parallel_failures_cannot_skip_the_lock(client, db_url):
    uid = register(client).json()["user"]["id"]
    results = []

    def fail():
        with psycopg.connect(db_url) as conn:
            results.append(login_guard.fail_account(conn, uid))

    threads = [threading.Thread(target=fail) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(results) == [0, 0, 0, 0, 15] or results.count(15) >= 1
    assert attempts(db_url)[1] is True
    # шестая неверная попытка уже упирается в блокировку и счётчик не растёт
    assert login(client, BAD).status_code == 423
    assert attempts(db_url)[0] == 0
