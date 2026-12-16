"""Пароли, токены сессий и ограничение частоты запросов."""

import hashlib
import hmac
import os
import re
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict, Optional

from fastapi import HTTPException, Request

from .config import PBKDF2_ITERATIONS


PASSWORD_MIN_LENGTH = 8
PASSWORD_LETTER = re.compile(r"[A-Za-zА-Яа-яЁё]")
PASSWORD_DIGIT = re.compile(r"[0-9]")


def password_problem(password: str) -> Optional[str]:
    """Правило ГС1: не меньше 8 символов, хотя бы одна буква и одна цифра. None - пароль подходит."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return "Пароль должен содержать не меньше 8 символов"
    if not PASSWORD_LETTER.search(password) or not PASSWORD_DIGIT.search(password):
        return "Пароль должен содержать буквы и цифры"
    return None


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, digest_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest, bytes.fromhex(digest_hex))
    except Exception:
        return False


# Для несуществующего email проверяем пароль против «пустышки», чтобы время ответа не выдавало,
# зарегистрирован ли адрес.
DUMMY_HASH = hash_password("dummy-password-for-timing")


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def bearer_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    return authorization[7:].strip() or None


class RateLimiter:
    """Скользящее окно попыток по ключу, в памяти процесса."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._attempts: Dict[str, Deque[float]] = defaultdict(deque)

    def hit(self, key: str, limit: int, window_seconds: int) -> None:
        now = self._clock()
        q = self._attempts[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(status_code=429, detail="Слишком много попыток. Попробуйте позже.")
        q.append(now)

    def exceeded(self, key: str, limit: int, window_seconds: int) -> bool:
        """Лимит уже исчерпан? Попытку не записывает."""
        now = self._clock()
        q = self._attempts[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        return len(q) >= limit

    def record(self, key: str) -> None:
        self._attempts[key].append(self._clock())

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
