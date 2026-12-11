import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from app.services.assessments import save_answer

from .conftest import auth_header, register, requires_db

pytestmark = requires_db

QA_SKILLS = ["testing", "testcases", "bugreports", "api", "sql", "devtools", "git", "autotests"]


@pytest.fixture
def h(client):
    headers = auth_header(register(client).json()["token"])
    assert client.put("/api/me/direction", headers=headers, json={"direction": "qa"}).status_code == 200
    return headers


def put(client, h, skill, level):
    return client.put("/api/assessments/current/answers/" + skill, headers=h, json={"level": level})


def current(client, h):
    return client.get("/api/assessments/current", headers=h)


def count_assessments(db_url, where="true", params=()):
    with psycopg.connect(db_url) as c:
        return c.execute("SELECT count(*) FROM skill_assessments WHERE " + where, params).fetchone()[0]


def test_requires_login(client):
    assert client.get("/api/assessments/current").status_code == 401
    assert client.put("/api/assessments/current/answers/sql", json={"level": 1}).status_code == 401


def test_no_direction(client, db_url):
    h = auth_header(register(client).json()["token"])
    for res in (current(client, h), put(client, h, "sql", 1)):
        assert res.status_code == 409 and res.json()["detail"] == "Сначала выберите направление"
    assert count_assessments(db_url) == 0


def test_first_answer_creates_assessment_and_resume(client, h, db_url):
    data = current(client, h).json()
    assert (data["direction"], data["assessment"]) == ("qa", None)
    res = put(client, h, "testing", 2)
    assert res.status_code == 200
    body = res.json()
    assert (body["direction"], body["skill"], body["level"]) == ("qa", "testing", 2)
    put(client, h, "sql", 0)
    put(client, h, "testing", 3)

    data = current(client, h).json()["assessment"]
    assert data["id"] == body["assessment_id"]
    assert data["answers"] == {"sql": 0, "testing": 3}
    assert data["directory_version"] == 1
    with psycopg.connect(db_url) as c:
        row = c.execute(
            """
            SELECT s.code, a.completed_at, a.readiness, a.position_id, (SELECT count(*) FROM assessment_answers WHERE assessment_id = a.id)
            FROM skill_assessments a JOIN statuses s ON s.id = a.status_id
            """
        ).fetchall()
    assert row == [("in_progress", None, None, None, 2)]


def test_answer_validation(client, h, db_url):
    for skill, level, code in (("figma", 1, 422), ("nope", 1, 422), ("sql", 4, 422), ("sql", -1, 422)):
        assert put(client, h, skill, level).status_code == code, (skill, level)
    assert client.put("/api/assessments/current/answers/sql", headers=h, json={}).status_code == 422
    assert put(client, h, "figma", 1).json()["detail"] == "Навык не входит в целевое направление"
    assert count_assessments(db_url) == 0


def test_separate_assessment_per_direction(client, h, db_url):
    put(client, h, "sql", 1)
    client.put("/api/me/direction", headers=h, json={"direction": "frontend"})
    data = current(client, h).json()
    assert (data["direction"], data["assessment"]) == ("frontend", None)
    put(client, h, "html", 3)
    assert current(client, h).json()["assessment"]["answers"] == {"html": 3}
    client.put("/api/me/direction", headers=h, json={"direction": "qa"})
    assert current(client, h).json()["assessment"]["answers"] == {"sql": 1}
    assert count_assessments(db_url) == 2


def test_completed_assessment_not_continued(client, h, db_url):
    first = put(client, h, "sql", 1).json()["assessment_id"]
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute(
            "UPDATE skill_assessments SET completed_at = now(), status_id = (SELECT id FROM statuses WHERE entity_type = 'assessment' AND code = 'completed') WHERE id = %s",
            (first,),
        )
    assert current(client, h).json()["assessment"] is None
    second = put(client, h, "git", 2).json()["assessment_id"]
    assert second != first
    assert current(client, h).json()["assessment"]["answers"] == {"git": 2}


def test_other_user_does_not_see_assessment(client, h):
    put(client, h, "sql", 2)
    other = auth_header(register(client, email="other@example.com").json()["token"])
    client.put("/api/me/direction", headers=other, json={"direction": "qa"})
    assert current(client, other).json()["assessment"] is None


def test_concurrent_first_answers_wait_for_lock(client, h, db_url):
    account = client.get("/api/me", headers=h).json()["id"]
    first = psycopg.connect(db_url)
    second = psycopg.connect(db_url)
    try:
        save_answer(first, account, "sql", 1)  # транзакция открыта, строка аккаунта заблокирована
        result = {}
        t = threading.Thread(target=lambda: result.update(save_answer(second, account, "git", 2)) or second.commit())
        t.start()
        time.sleep(0.5)
        assert t.is_alive(), "второй ответ должен ждать блокировку"
        first.commit()
        t.join(10)
        assert not t.is_alive()
    finally:
        first.close()
        second.close()
    assert count_assessments(db_url) == 1
    assert current(client, h).json()["assessment"]["answers"] == {"git": 2, "sql": 1}


def test_parallel_answers_via_api(client, h, db_url):
    with ThreadPoolExecutor(max_workers=len(QA_SKILLS)) as ex:
        codes = list(ex.map(lambda s: put(client, h, s, 1).status_code, QA_SKILLS))
    assert codes == [200] * len(QA_SKILLS)
    assert count_assessments(db_url) == 1
    assert current(client, h).json()["assessment"]["answers"] == {s: 1 for s in QA_SKILLS}
