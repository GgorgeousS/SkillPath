from datetime import timedelta

from app import config

from .conftest import requires_db
from .test_assessments_complete import LEVELS, answer_all, complete, zeros
from .test_plans_api import F4_ORDER, HOURS, h, outbox, plans, profile, q, reorder, run, save  # noqa: F401

pytestmark = requires_db


def mark(client, h, code, done=True):
    return client.put("/api/plans/active/steps/" + code, headers=h, json={"done": done})


def current(client, h):
    return client.get("/api/plans/active", headers=h).json()["plan"]


def patch(client, h, **body):
    return client.patch("/api/plans/active", headers=h, json=body)


def map_level(client, h, code):
    data = client.get("/api/skill-map", headers=h).json()
    return {s["code"]: s["level"] for sec in data["sections"] for s in sec["skills"]}[code]


def step(plan, code):
    return next(s for s in plan["steps"] if s["skill"]["code"] == code)


def stored(db_url):
    return q(db_url, "SELECT k.code, s.step_order, s.due_date, s.done FROM plan_steps s JOIN skills k ON k.id = s.skill_id "
                     "JOIN career_plans p ON p.id = s.plan_id JOIN statuses st ON st.id = p.status_id "
                     "WHERE st.code = 'active' ORDER BY s.step_order")


def test_mark_step_raises_level_readiness_and_forecast(client, h, reorder):
    assert save(client, h).status_code == 201
    before = current(client, h)["progress"]
    assert before["steps_done"] == 0 and before["lagging"] is False

    res = mark(client, h, "testing")
    assert res.status_code == 200
    plan = res.json()
    s = step(plan, "testing")
    assert s["done"] is True and s["done_at"]
    p = plan["progress"]
    assert (p["steps_done"], p["steps_total"], p["percent"], p["hours_left"]) == (1, 6, 17, 145 - 40)
    assert p["readiness"] > before["readiness"]
    assert p["forecast_date"] == (config.today() + timedelta(days=-(-105 * 7 // 10))).isoformat()
    assert map_level(client, h, "testing") == 2
    assert current(client, h) == plan


def test_mark_does_not_change_schedule(client, h, db_url, reorder):
    save(client, h)
    plan_before = current(client, h)
    plan = mark(client, h, "testing").json()
    assert plan["target_date"] == plan_before["target_date"]
    assert [s["due_date"] for s in plan["steps"]] == [s["due_date"] for s in plan_before["steps"]]


def test_unmark_step_while_active(client, h, reorder):
    save(client, h)
    base = current(client, h)["progress"]["readiness"]
    mark(client, h, "testing")
    plan = mark(client, h, "testing", False).json()
    s = step(plan, "testing")
    assert s["done"] is False and s["done_at"] is None
    assert plan["progress"]["readiness"] == base and map_level(client, h, "testing") == 0


def test_mark_in_any_order(client, h, reorder):
    save(client, h)
    plan = mark(client, h, "devtools").json()
    assert step(plan, "devtools")["done"] and not step(plan, "testing")["done"]


def test_last_step_completes_plan(client, h, db_url, reorder):
    save(client, h)
    for code in F4_ORDER[:-1]:
        assert mark(client, h, code).json()["status"] == "active"
    plan = mark(client, h, F4_ORDER[-1]).json()
    assert plan["status"] == "completed" and plan["completed_at"]
    assert plan["progress"]["percent"] == 100 and plan["progress"]["forecast_date"] is None
    assert current(client, h)["status"] == "completed"
    assert q(db_url, "SELECT s.code FROM career_plans p JOIN statuses s ON s.id = p.status_id") == [("completed",)]

    # Выполненный план окончательный: отметки и пересчёт - только у активного
    for res in (mark(client, h, "devtools", False), patch(client, h, pace=20)):
        assert res.status_code == 409 and res.json()["detail"]["code"] == "no_active_plan"
    # Уровни выполненного плана остаются после его завершения
    assert map_level(client, h, "testing") == 2 and map_level(client, h, "api") == 1
    # Новый план сохраняется без вопроса о замене (А5 - только для активного)
    assert save(client, h).status_code == 201 and current(client, h)["status"] == "active"


def test_steps_of_archived_plan_count(client, h, reorder):
    save(client, h)
    mark(client, h, "testing")
    assert save(client, h, replace=True).status_code == 201
    assert map_level(client, h, "testing") == 2


def test_new_lower_assessment_wins_over_earlier_steps(client, h, reorder):
    save(client, h)
    mark(client, h, "testing")
    assert map_level(client, h, "testing") == 2
    answer_all(client, h, {**zeros(), "testing": 1})
    assert complete(client, h).status_code == 200
    assert map_level(client, h, "testing") == 1


def test_step_after_new_assessment_counts(client, h, reorder):
    answer_all(client, h, {**zeros(), "testing": 1})
    assert complete(client, h).status_code == 200
    save(client, h)
    mark(client, h, "testing")
    assert map_level(client, h, "testing") == 2


def test_mark_errors(client, h, reorder):
    res = mark(client, h, "testing")
    assert res.status_code == 409 and res.json()["detail"]["code"] == "no_active_plan"
    save(client, h)
    res = mark(client, h, "git")
    assert res.status_code == 404 and res.json()["detail"]["code"] == "unknown_step"
    assert client.put("/api/plans/active/steps/testing", json={"done": True}).status_code == 401


def test_lagging_after_two_weeks(client, h, db_url, reorder):
    save(client, h)
    today = config.today()
    for days, lagging in ((14, False), (15, True)):
        run(db_url, "UPDATE plan_steps SET due_date = %s WHERE step_order = 1", (today - timedelta(days=days),))
        p = current(client, h)["progress"]
        assert (p["lag_days"], p["lagging"]) == (days, lagging)
    mark(client, h, "testing")  # просроченный шаг выполнен - отставания нет
    assert current(client, h)["progress"]["lagging"] is False


def test_recalculate_pace_keeps_done_steps(client, h, db_url, reorder):
    save(client, h)
    mark(client, h, "testcases")
    before = {r[0]: r for r in stored(db_url)}
    res = patch(client, h, pace=20)
    assert res.status_code == 200
    plan = res.json()
    assert plan["pace"] == 20 and plan["status"] == "active" and plan["id"] == current(client, h)["id"]
    rows = stored(db_url)
    assert [r[0] for r in rows] == F4_ORDER
    assert rows[1] == before["testcases"]  # выполненный шаг: место, срок, отметка
    pending = [c for c in F4_ORDER if c != "testcases"]
    today = config.today()
    total, expected = 0, []
    for c in pending:
        total += HOURS[c]
        expected.append(today + timedelta(days=-(-total * 7 // 20)))
    assert [r[2] for r in rows if r[0] != "testcases"] == expected
    assert plan["target_date"] == expected[-1].isoformat()
    assert profile(db_url)[0] == 20


def test_recalculate_order(client, h, db_url, reorder):
    save(client, h)
    mark(client, h, "testing")
    order = ["devtools", "testcases", "sql", "api", "bugreports"]
    plan = patch(client, h, order=order).json()
    assert [s["skill"]["code"] for s in plan["steps"]] == ["testing"] + order
    assert [r[0] for r in stored(db_url)] == ["testing"] + order


def test_recalculate_rejects_invalid_and_changes_nothing(client, h, db_url, reorder):
    save(client, h)
    mark(client, h, "testing")
    before = stored(db_url)
    cases = [
        ({"order": ["bugreports", "testcases", "api", "sql", "devtools"]}, 422, "invalid_order"),
        ({"order": ["testcases", "api", "bugreports", "sql", "devtools"]}, 422, "invalid_order"),
        ({"order": ["testing", "testcases", "api", "sql", "bugreports", "devtools"]}, 422, "invalid_order"),
        ({"pace": 41}, 422, "invalid_pace"),
        ({"pace": 1}, 422, "invalid_pace"),
    ]
    for body, status, code in cases:
        res = patch(client, h, **body)
        assert res.status_code == status and res.json()["detail"]["code"] == code
    assert stored(db_url) == before and current(client, h)["pace"] == 10


def test_recalculate_dry_run_saves_nothing(client, h, db_url, reorder):
    save(client, h)
    before = stored(db_url)
    plan = patch(client, h, pace=40, dry_run=True).json()
    assert plan["pace"] == 40 and plan["steps"][0]["due_date"] != before[0][2].isoformat()
    assert stored(db_url) == before and current(client, h)["pace"] == 10 and profile(db_url)[0] == 10


def test_recalculate_resets_lag(client, h, db_url, reorder):
    save(client, h)
    run(db_url, "UPDATE plan_steps SET due_date = %s", (config.today() - timedelta(days=30),))
    assert current(client, h)["progress"]["lagging"] is True
    plan = patch(client, h).json()
    assert plan["progress"]["lagging"] is False and plan["pace"] == 10


def test_readiness_for_edge_cases(client, h, db_url):
    import psycopg

    from app.services.skill_map import readiness_for

    acc, direction, position = q(
        db_url,
        "SELECT a.id, d.id, p.id FROM accounts a, directions d JOIN positions p ON p.direction_id = d.id "
        "WHERE d.code = 'qa' AND p.code = 'junior'",
    )[0]
    with psycopg.connect(db_url) as conn:
        assert readiness_for(conn, acc, direction, position) is None  # нет завершённой оценки
    answer_all(client, h)
    assert complete(client, h).status_code == 200
    run(db_url, "DELETE FROM skill_requirements WHERE position_id = %s", (position,))
    with psycopg.connect(db_url) as conn:
        assert readiness_for(conn, acc, direction, position) is None  # у позиции нет требований


def test_cors_allows_patch_for_site(db_url, monkeypatch):
    from fastapi.testclient import TestClient

    from app.factory import create_app

    site = "https://skill-path-kappa.vercel.app"
    monkeypatch.setenv("ALLOWED_ORIGINS", site)
    with TestClient(create_app(db_url)) as c:
        res = c.options("/api/plans/active", headers={
            "Origin": site, "Access-Control-Request-Method": "PATCH", "Access-Control-Request-Headers": "authorization,content-type",
        })
    assert res.status_code == 200 and res.headers["access-control-allow-origin"] == site
    assert "PATCH" in res.headers["access-control-allow-methods"]
