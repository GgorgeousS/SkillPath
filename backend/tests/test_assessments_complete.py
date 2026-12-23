from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

import psycopg
import pytest

from app.services.readiness import ReadinessCalculator

from .conftest import auth_header, register, requires_db

pytestmark = requires_db

LEVELS = {
    "testing": 2, "testcases": 3, "bugreports": 1, "api": 0, "sql": 1, "devtools": 2, "git": 3, "autotests": 0,
    "requirements": 2, "testdesign": 1, "checklists": 3, "smoke": 2, "sdlc": 1, "bugtracker": 2, "postman": 0,
    "crossbrowser": 1, "mobiletest": 0, "perftest": 0, "usability": 1,
}
# Расширение справочника (9.20): уровень джуна по новым навыкам, чтобы у «нулевой» оценки оставались прежние пробелы.
NEW_JUNIOR = {
    "requirements": 2, "testdesign": 2, "checklists": 2, "smoke": 1, "sdlc": 1, "bugtracker": 1, "postman": 1,
    "crossbrowser": 1, "mobiletest": 0, "perftest": 0, "usability": 0,
}


def zeros():
    return {code: NEW_JUNIOR.get(code, 0) for code in LEVELS}


@pytest.fixture
def h(client):
    headers = auth_header(register(client).json()["token"])
    client.put("/api/me/direction", headers=headers, json={"direction": "qa"})
    return headers


def answer_all(client, h, levels=LEVELS):
    for code, level in levels.items():
        assert client.put("/api/assessments/current/answers/" + code, headers=h, json={"level": level}).status_code == 200


def complete(client, h):
    return client.post("/api/assessments/current/complete", headers=h)


def requirements(db_url, position_code, direction="qa"):
    with psycopg.connect(db_url) as c:
        return c.execute(
            """
            SELECT k.code, k.weight, r.required_level, r.mandatory
            FROM skill_requirements r JOIN skills k ON k.id = r.skill_id JOIN positions p ON p.id = r.position_id
            JOIN directions d ON d.id = p.direction_id
            WHERE d.code = %s AND p.code = %s ORDER BY k.code
            """,
            (direction, position_code),
        ).fetchall()


def expected(db_url, position_code, levels):
    """F3 вручную по данным справочника, половина - вверх."""
    rows = [(Fraction(w), r, levels.get(code, 0)) for code, w, r, _ in requirements(db_url, position_code) if r > 0]
    value = sum(w * Fraction(min(l, r), r) for w, r, l in rows) / sum(w for w, _, _ in rows) * 100
    return int(value + Fraction(1, 2))


def status_of(db_url, assessment_id):
    with psycopg.connect(db_url) as c:
        return c.execute(
            "SELECT s.code FROM skill_assessments a JOIN statuses s ON s.id = a.status_id WHERE a.id = %s", (assessment_id,)
        ).fetchone()[0]


def test_complete_requires_login_direction_and_current(client, h):
    assert client.post("/api/assessments/current/complete").status_code == 401
    other = auth_header(register(client, email="nodir@example.com").json()["token"])
    res = complete(client, other)
    assert res.status_code == 409 and res.json()["detail"] == "Сначала выберите направление"
    res = complete(client, h)
    assert res.status_code == 409 and res.json()["detail"] == "Нет незавершённой оценки"


def test_current_shows_position_and_mandatory(client, h, db_url):
    data = client.get("/api/assessments/current", headers=h).json()
    assert data["position"] == {"code": "junior", "title": "Джун"}
    assert data["mandatory"] == [code for code, _, _, m in requirements(db_url, "junior") if m]


def test_missing_mandatory(client, h, db_url):
    mandatory = [code for code, _, _, m in requirements(db_url, "junior") if m]
    assert len(mandatory) >= 2
    r = client.put("/api/assessments/current/answers/" + mandatory[0], headers=h, json={"level": 1}).json()
    res = complete(client, h)
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert detail["missing"] == mandatory[1:]
    assert detail["message"] == "Не заполнены обязательные навыки: %d" % (len(mandatory) - 1)
    assert status_of(db_url, r["assessment_id"]) == "in_progress"


def test_complete_by_f3(client, h, db_url):
    answer_all(client, h)
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute("UPDATE directions SET version = 3 WHERE code = 'qa'")
    res = complete(client, h)
    assert res.status_code == 200
    data = res.json()
    want = expected(db_url, "junior", LEVELS)
    assert 0 < want < 100
    assert data["readiness"] == want
    assert data["position"] == {"code": "junior", "title": "Джун"}
    assert data["direction"]["code"] == "qa"
    assert data["directory_version"] == 3  # версия на момент завершения
    assert data["completed_at"] and data["answers"] == LEVELS
    assert status_of(db_url, data["id"]) == "completed"

    # Завершённая оценка не меняется, следующий ответ начинает новую.
    assert client.get("/api/assessments/current", headers=h).json()["assessment"] is None
    new = client.put("/api/assessments/current/answers/sql", headers=h, json={"level": 3}).json()
    assert new["assessment_id"] != data["id"]
    assert client.get("/api/assessments/%d" % data["id"], headers=h).json()["answers"] == LEVELS


def test_all_max_and_only_mandatory_zero(client, h, db_url):
    answer_all(client, h, {code: 3 for code in LEVELS})
    assert complete(client, h).json()["readiness"] == 100
    mandatory = [code for code, _, _, m in requirements(db_url, "junior") if m]
    answer_all(client, h, {code: 0 for code in mandatory})
    assert complete(client, h).json()["readiness"] == 0


def test_target_position_from_profile(client, h, db_url):
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute(
            """
            UPDATE accounts SET target_position_id = (
                SELECT p.id FROM positions p JOIN directions d ON d.id = p.direction_id WHERE d.code = 'qa' AND p.code = 'middle')
            """
        )
    assert client.get("/api/assessments/current", headers=h).json()["position"]["code"] == "middle"
    answer_all(client, h)
    data = complete(client, h).json()
    assert data["position"]["code"] == "middle"
    assert data["readiness"] == expected(db_url, "middle", LEVELS)
    assert expected(db_url, "middle", LEVELS) != expected(db_url, "junior", LEVELS)


def test_target_position_of_other_direction_falls_back_to_junior(client, h, db_url):
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute(
            """
            UPDATE accounts SET target_position_id = (
                SELECT p.id FROM positions p JOIN directions d ON d.id = p.direction_id WHERE d.code = 'frontend' AND p.code = 'middle')
            """
        )
    assert client.get("/api/assessments/current", headers=h).json()["position"]["code"] == "junior"


def test_no_requirements(client, h, db_url):
    answer_all(client, h)
    with psycopg.connect(db_url, autocommit=True) as c:
        c.execute(
            """
            UPDATE skill_requirements SET required_level = 0, mandatory = false
            WHERE position_id = (SELECT p.id FROM positions p JOIN directions d ON d.id = p.direction_id WHERE d.code = 'qa' AND p.code = 'junior')
            """
        )
    res = complete(client, h)
    assert res.status_code == 409
    assert res.json()["detail"] == "Для позиции не заданы требования, обратитесь в поддержку"
    current = client.get("/api/assessments/current", headers=h).json()["assessment"]
    assert current["answers"] == LEVELS and status_of(db_url, current["id"]) == "in_progress"


def test_calculation_error_keeps_answers_and_retry(client, h, db_url, monkeypatch):
    answer_all(client, h)

    def boom(self, levels, requirements):
        raise RuntimeError("calc down")

    monkeypatch.setattr(ReadinessCalculator, "calculate", boom)
    res = complete(client, h)
    assert res.status_code == 503
    assert res.json()["detail"] == "Временная ошибка расчёта, ответы сохранены. Повторите расчёт"
    current = client.get("/api/assessments/current", headers=h).json()["assessment"]
    assert current["answers"] == LEVELS and status_of(db_url, current["id"]) == "in_progress"

    monkeypatch.undo()
    res = complete(client, h)
    assert res.status_code == 200 and res.json()["id"] == current["id"]


def test_history_and_access(client, h):
    assert client.get("/api/assessments").status_code == 401
    answer_all(client, h)
    first = complete(client, h).json()
    answer_all(client, h, {code: 3 for code in LEVELS})
    second = complete(client, h).json()
    client.put("/api/assessments/current/answers/sql", headers=h, json={"level": 1})  # незавершённая - не в истории

    items = client.get("/api/assessments", headers=h).json()["assessments"]
    assert [a["id"] for a in items] == [second["id"], first["id"]]
    assert items[0]["readiness"] == 100 and "answers" not in items[0]
    assert set(items[0]) == {"id", "direction", "position", "readiness", "directory_version", "created_at", "completed_at"}

    other = auth_header(register(client, email="other@example.com").json()["token"])
    assert client.get("/api/assessments", headers=other).json() == {"assessments": []}
    assert client.get("/api/assessments/%d" % first["id"], headers=other).status_code == 404
    assert client.get("/api/assessments/999999", headers=h).status_code == 404


def test_parallel_complete_gives_one_result(client, h, db_url):
    answer_all(client, h)
    with ThreadPoolExecutor(max_workers=4) as ex:
        codes = sorted(ex.map(lambda _: complete(client, h).status_code, range(4)))
    assert codes == [200, 409, 409, 409]
    assert len(client.get("/api/assessments", headers=h).json()["assessments"]) == 1
