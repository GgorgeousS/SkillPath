import hashlib
import threading
import time

import pytest
from argon2 import PasswordHasher
from fastapi import HTTPException

from app import security
from app.security import (
    RateLimiter, bearer_token, hash_password, needs_rehash, password_problem, token_hash, verify_password,
)


def legacy_hash(password, iterations=600_000):
    salt = bytes(range(16))
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return "pbkdf2_sha256$%d$%s$%s" % (iterations, salt.hex(), digest.hex())


def test_hash_and_verify():
    stored = hash_password("secret123")
    assert stored.startswith("$argon2id$") and "m=19456,t=2,p=1" in stored
    assert verify_password("secret123", stored)
    assert not verify_password("secret124", stored)


def test_same_password_different_salt():
    assert hash_password("secret123") != hash_password("secret123")


@pytest.mark.parametrize("stored", ["", "garbage", "md5$1$00$00", "pbkdf2_sha256$x$zz$zz", "$argon2id$broken", "$argon2id$v=19$m=1,t=1,p=1$AAAA$AAAA"])
def test_verify_rejects_malformed(stored):
    assert not verify_password("secret123", stored)


def test_token_hash_is_stable_sha256():
    assert token_hash("abc") == token_hash("abc")
    assert len(token_hash("abc")) == 64


@pytest.mark.parametrize(
    "header, expected",
    [(None, None), ("", None), ("Basic x", None), ("Bearer ", None), ("Bearer tok", "tok"), ("bearer  tok ", "tok")],
)
def test_bearer_token(header, expected):
    assert bearer_token(header) == expected


def test_rate_limiter_blocks_and_window_expires():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    for _ in range(3):
        limiter.hit("k", limit=3, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        limiter.hit("k", limit=3, window_seconds=60)
    assert exc.value.status_code == 429
    limiter.hit("other", limit=3, window_seconds=60)
    now[0] = 61.0
    limiter.hit("k", limit=3, window_seconds=60)


def test_rate_limiter_reset():
    limiter = RateLimiter(clock=lambda: 0.0)
    limiter.hit("k", limit=1, window_seconds=60)
    limiter.reset("k")
    limiter.hit("k", limit=1, window_seconds=60)


@pytest.mark.parametrize("password", ["secret123", "пароль123", "Ёжик2026", "p@ss w0rd!", "1234567a"])
def test_password_accepted(password):
    assert password_problem(password) is None


@pytest.mark.parametrize(
    "password, detail",
    [
        ("abc123", "Пароль должен содержать не меньше 8 символов"),
        ("", "Пароль должен содержать не меньше 8 символов"),
        ("abcdefgh", "Пароль должен содержать буквы и цифры"),
        ("парольпароль", "Пароль должен содержать буквы и цифры"),
        ("12345678", "Пароль должен содержать буквы и цифры"),
        ("!@#$%^&*1", "Пароль должен содержать буквы и цифры"),
        ("αβγδεζηθ1", "Пароль должен содержать буквы и цифры"),
    ],
)
def test_password_rejected(password, detail):
    assert password_problem(password) == detail


def test_rate_limiter_exceeded_and_record():
    now = [0.0]
    limiter = RateLimiter(clock=lambda: now[0])
    assert not limiter.exceeded("k", limit=2, window_seconds=60)
    limiter.record("k")
    limiter.record("k")
    assert limiter.exceeded("k", limit=2, window_seconds=60)
    assert not limiter.exceeded("other", limit=2, window_seconds=60)
    now[0] = 61.0
    assert not limiter.exceeded("k", limit=2, window_seconds=60)


def test_legacy_pbkdf2_still_verifies():
    stored = legacy_hash("secret123")
    assert verify_password("secret123", stored)
    assert not verify_password("secret124", stored)


def test_needs_rehash():
    assert needs_rehash(legacy_hash("secret123"))
    assert needs_rehash("garbage") and needs_rehash("$argon2id$broken")
    assert not needs_rehash(hash_password("secret123"))
    weaker = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1).hash("secret123")
    assert needs_rehash(weaker)  # параметры слабее текущих


def test_hash_concurrency_is_limited(monkeypatch):
    active, peak, lock = [0], [0], threading.Lock()

    class Slow:
        def hash(self, password):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            time.sleep(0.05)
            with lock:
                active[0] -= 1
            return "$argon2id$stub"

    monkeypatch.setattr(security, "_hasher", Slow())
    monkeypatch.setattr(security, "_hash_slots", threading.BoundedSemaphore(2))
    threads = [threading.Thread(target=hash_password, args=("secret123",)) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert peak[0] == 2
