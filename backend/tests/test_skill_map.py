from decimal import Decimal

import psycopg
import pytest

from app.services import skill_map
from app.services.readiness import NoRequirements
from app.services.skill_map import GAP, IN_PROGRESS, MASTERED, NOT_REQUIRED, priority_gaps, skill_status

from .conftest import auth_header, register, requires_db
from .test_assessments_complete import LEVELS, answer_all, complete, requirements


def s(code, weight, required, level, mandatory=False):
    return {"code": code, "weight": weight, "required_level": required, "level": level, "mandatory": mandatory}


def test_skill_status_rules():
    assert skill_status(0, 0) == NOT_REQUIRED
    assert skill_status(3, 0) == NOT_REQUIRED
    assert skill_status(2, 2) == MASTERED
    assert skill_status(3, 2) == MASTERED
    assert skill_status(0, 2) == GAP
    assert skill_status(1, 2) == IN_PROGRESS
    assert skill_status(2, 3) == IN_PROGRESS


def test_priority_gaps_order_ties_and_limit():
    skills = [
        s("a", 1, 3, 0),                    # 3
        s("b", 2, 2, 0),                    # 4
        s("c", 1.5, 2, 0),                  # 3, обязательный - раньше «a»
        s("d", 3, 2, 2),                    # освоен - не пробел
        s("e", 0.5, 3, 1, mandatory=True),  # 1
        s("f", 1, 1, 0),                    # 1, справочник - после «e» (обязательный)
        s("g", 1, 1, 0),                    # 1
        s("h", 4, 0, 0),                    # не требуется
    ]
    skills[2]["mandatory"] = True
    top = priority_gaps(skills)
    assert [x["code"] for x in top] == ["b", "c", "a", "e", "f"]
    assert [x["priority"] for x in top] == [4.0, 3.0, 3.0, 1.0, 1.0]
    assert top[0]["gap"] == 2
    assert [x["code"] for x in priority_gaps(skills, limit=10)] == ["b", "c", "a", "e", "f", "g"]


def test_priority_gaps_decimal_weights():
    # 0,10 x 3 = 0,15 x 2 ровно; во float 0.1 * 3 > 0.3, и обязательный «y» ушёл бы вторым.
    top = priority_gaps([s("x", Decimal("0.10"), 3, 0), s("y", Decimal("0.15"), 2, 0, mandatory=True)])
    assert [x["code"] for x in top] == ["y", "x"]
    assert top[0]["priority"] == pytest.approx(0.3)


@pytest.fixture
def h(client):
    headers = auth_header(register(client).json()["token"])
    client.put("/api/me/direction", headers=headers, json={"direction": "qa"})
    return headers


def get_map(client, h):
    return client.get("/api/skill-map", headers=h)


@requires_db
def test_map_requires_login_and_direction(client):
    assert client.get("/api/skill-map").status_code == 401
    other = auth_header(register(client, email="nodir@example.com").json()["token"])
    res = get_map(client, other)
    assert res.status_code == 409 and res.json()["detail"] == "Сначала выберите направление"


@requires_db
def test_map_without_completed_assessment(client, h):
    data = get_map(client, h).json()
    assert data["direction"] == {"code": "qa", "title": "Тестировщик (QA Manual)"}
    assert data["position"] == {"code": "junior", "title": "Джун"}
    assert data["assessment"] is None and data["readiness"] is None and not data["in_progress"]
    assert data["sections"] == [] and data["priority_gaps"] == [] and data["history"] == []
    client.put("/api/assessments/current/answers/git", headers=h, json={"level": 3})
    data = get_map(client, h).json()
    assert data["in_progress"] is True and data["assessment"] is None


@requires_db
def test_map_after_completion(client, h, db_url):
    answer_all(client, h)
    done = complete(client, h).json()
    data = get_map(client, h).json()
    assert data["assessment"]["id"] == done["id"] and data["readiness"] == done["readiness"]
    assert not data["in_progress"]

    reqs = {code: (float(w), r, m) for code, w, r, m in requirements(db_url, "junior")}
    with psycopg.connect(db_url) as c:
        rows = c.execute(
            "SELECT k.code, k.section FROM skills k JOIN direction_skill ds ON ds.skill_id = k.id "
            "JOIN directions d ON d.id = ds.direction_id WHERE d.code = 'qa' ORDER BY k.id"
        ).fetchall()
    order = [code for code, _ in rows]
    grouped = {}
    for code, section in rows:
        grouped.setdefault(section, []).append(code)
    assert [(sec["title"], [x["code"] for x in sec["skills"]]) for sec in data["sections"]] == list(grouped.items())
    flat = [x for sec in data["sections"] for x in sec["skills"]]
    for x in flat:
        w, r, m = reqs.get(x["code"], (x["weight"], 0, False))
        assert (x["required_level"], x["mandatory"], x["level"]) == (r, m, LEVELS.get(x["code"], 0))
        assert x["status"] == skill_status(x["level"], r)

    expected = sorted(
        [x for x in flat if x["level"] < x["required_level"]],
        key=lambda x: (-Decimal(str(x["weight"])) * (x["required_level"] - x["level"]), not x["mandatory"], order.index(x["code"])),
    )[:5]
    assert [g["code"] for g in data["priority_gaps"]] == [x["code"] for x in expected]
    assert data["history"] == [{"id": done["id"], "completed_at": done["completed_at"], "readiness": done["readiness"]}]


@requires_db
def test_map_uses_last_completed_and_shows_dynamics(client, h):
    answer_all(client, h, {code: 0 for code in LEVELS})
    first = complete(client, h).json()
    answer_all(client, h, {code: 3 for code in LEVELS})
    second = complete(client, h).json()
    client.put("/api/assessments/current/answers/git", headers=h, json={"level": 0})

    data = get_map(client, h).json()
    assert data["in_progress"] is True
    assert data["assessment"]["id"] == second["id"] and data["readiness"] == second["readiness"] == 100
    assert [x["readiness"] for x in data["history"]] == [first["readiness"], 100]
    assert data["priority_gaps"] == []
    assert all(x["status"] in (MASTERED, NOT_REQUIRED) for sec in data["sections"] for x in sec["skills"])

    other = auth_header(register(client, email="other@example.com").json()["token"])
    client.put("/api/me/direction", headers=other, json={"direction": "qa"})
    assert get_map(client, other).json()["assessment"] is None


@requires_db
def test_map_without_requirements_gives_no_readiness(client, h, db_url):
    answer_all(client, h)
    complete(client, h)

    class Failing:
        def calculate(self, levels, reqs):
            raise NoRequirements()

    with psycopg.connect(db_url) as conn:
        account_id = conn.execute("SELECT id FROM accounts WHERE email = 'user@example.com'").fetchone()[0]
        data = skill_map.build(conn, account_id, calculator=Failing())
    assert data["readiness"] is None and data["sections"]
