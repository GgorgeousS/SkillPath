"""Пароли (Argon2id), токены сессий и ограничение частоты запросов."""

import hashlib
import hmac
import re
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict, Optional

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request

from .config import ARGON2_MEMORY_KIB, ARGON2_PARALLELISM, ARGON2_TIME_COST, HASH_CONCURRENCY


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


_hasher = PasswordHasher(
    time_cost=ARGON2_TIME_COST, memory_cost=ARGON2_MEMORY_KIB, parallelism=ARGON2_PARALLELISM, type=Type.ID
)
# Расчёт хеша держит память; лишние запросы ждут очереди, а не занимают память сервера.
_hash_slots = threading.BoundedSemaphore(HASH_CONCURRENCY)


def hash_password(password: str) -> str:
    with _hash_slots:
        return _hasher.hash(password)


def _verify_pbkdf2(password: str, stored: str) -> bool:
    algo, iterations, salt_hex, digest_hex = stored.split("$")
    if algo != "pbkdf2_sha256":
        return False
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations))
    return hmac.compare_digest(digest, bytes.fromhex(digest_hex))


def verify_password(password: str, stored: str) -> bool:
    """Проверяет Argon2id и старые хеши PBKDF2-SHA256 (до задачи 6.1)."""
    try:
        with _hash_slots:
            if stored.startswith("$argon2"):
                return _hasher.verify(stored, password)
            return _verify_pbkdf2(password, stored)
    except (VerificationError, InvalidHashError, ValueError):
        return False


# После успешного входа можно обновить старый хеш, не запрашивая новый пароль.
def needs_rehash(stored: str) -> bool:
    """Старый PBKDF2 или Argon2 с другими параметрами: хеш обновляется при успешном входе."""
    if not stored.startswith("$argon2"):
        return True
    try:
        return _hasher.check_needs_rehash(stored)
    except InvalidHashError:
        return True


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
