import hashlib

import psycopg
from argon2 import PasswordHasher

from app.security import verify_password

from .conftest import register, requires_db

pytestmark = requires_db

GOOD = {"email": "user@example.com", "password": "secret123"}


def pbkdf2(password, iterations=600_000):
    salt = b"0123456789abcdef"
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256$%d$%s$%s" % (iterations, salt.hex(), digest.hex())


def stored(db_url):
    with psycopg.connect(db_url) as c:
        return c.execute("SELECT password_hash FROM accounts WHERE email = 'user@example.com'").fetchone()[0]


def set_hash(db_url, value):
    with psycopg.connect(db_url) as c:
        c.execute("UPDATE accounts SET password_hash = %s WHERE email = 'user@example.com'", (value,))


def test_registration_stores_argon2id(client, db_url):
    register(client)
    value = stored(db_url)
    assert value.startswith("$argon2id$") and verify_password("secret123", value)
    assert "secret123" not in value


def test_old_pbkdf2_user_logs_in_and_hash_is_upgraded(client, db_url):
    register(client)
    set_hash(db_url, pbkdf2("secret123"))
    res = client.post("/api/auth/login", json=GOOD)
    assert res.status_code == 200
    upgraded = stored(db_url)
    assert upgraded.startswith("$argon2id$") and verify_password("secret123", upgraded)
    assert client.post("/api/auth/login", json=GOOD).status_code == 200  # и по новому хешу тоже входит
    assert stored(db_url) == upgraded  # актуальный хеш больше не переписывается


def test_wrong_password_keeps_old_hash(client, db_url):
    register(client)
    old = pbkdf2("secret123")
    set_hash(db_url, old)
    assert client.post("/api/auth/login", json={**GOOD, "password": "wrong123"}).status_code == 401
    assert stored(db_url) == old


def test_hash_with_old_parameters_is_upgraded(client, db_url):
    register(client)
    weak = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("secret123")
    set_hash(db_url, weak)
    assert client.post("/api/auth/login", json=GOOD).status_code == 200
    value = stored(db_url)
    assert value != weak and "m=19456,t=2,p=1" in value


def test_blocked_or_locked_login_does_not_rehash(client, db_url):
    register(client)
    old = pbkdf2("secret123")
    set_hash(db_url, old)
    with psycopg.connect(db_url) as c:
        c.execute("UPDATE accounts SET locked_until = now() + interval '5 minutes' WHERE email = 'user@example.com'")
    assert client.post("/api/auth/login", json=GOOD).status_code == 423
    assert stored(db_url) == old
