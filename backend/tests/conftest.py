import os

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.factory import create_app

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "").strip()

requires_db = pytest.mark.skipif(not TEST_DATABASE_URL, reason="TEST_DATABASE_URL не задан")


@pytest.fixture(autouse=True)
def demo_email_transport(monkeypatch):
    # Тесты не должны использовать почтовый ключ из локального окружения.
    monkeypatch.setenv("EMAIL_TRANSPORT", "outbox")


# Схема пересоздаётся целиком. Для локальных проверок используем только skillpath_test в Docker на порту 5433.
def _reset_schema(url: str) -> None:
    # Защита от запуска на рабочей базе: схема полностью пересоздаётся.
    with psycopg.connect(url, autocommit=True) as conn:
        dbname = conn.execute("SELECT current_database()").fetchone()[0]
        if "test" not in dbname:
            raise RuntimeError("TEST_DATABASE_URL должен указывать на базу с 'test' в имени, сейчас: " + dbname)
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")


@pytest.fixture
def db_url():
    _reset_schema(TEST_DATABASE_URL)
    return TEST_DATABASE_URL


@pytest.fixture
def client(db_url):
    with TestClient(create_app(db_url)) as c:
        yield c


def register(client, email="user@example.com", password="secret123", name="Катя", pd_consent=True):
    body = {"email": email, "password": password, "name": name}
    if pd_consent is not None:
        body["pd_consent"] = pd_consent
    return client.post("/api/auth/register", json=body)


def auth_header(token):
    return {"Authorization": "Bearer " + token}
