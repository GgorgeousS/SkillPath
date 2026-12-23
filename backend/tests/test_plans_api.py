from datetime import date, datetime, timedelta, timezone

import psycopg
import pytest

from app.services.notifier import Account, EmailNotifier

from .conftest import auth_header, register, requires_db
from .test_assessments_complete import LEVELS, answer_all, complete, requirements, zeros

pytestmark = requires_db


def q(db_url, sql, params=()):
    with psycopg.connect(db_url) as c:
        return c.execute(sql, params).fetchall()


def run(db_url, sql, params=()):
    with psycopg.connect(db_url) as c:
        c.execute(sql, params)


def outbox(db_url, kind=None):
    sql = "SELECT account_id, kind, dedup_key, subject FROM email_outbox"
    # Здесь проверяем письма плана; регистрация отдельно отправляет подтверждение email.
    return q(db_url, sql + " WHERE kind = %s ORDER BY id" if kind else sql + " WHERE kind <> 'confirm_email' ORDER BY id", (kind,) if kind else ())


def profile(db_url, email="user@example.com"):
    return q(
        db_url,
        "SELECT a.study_pace, p.code FROM accounts a LEFT JOIN positions p ON p.id = a.target_position_id WHERE a.email = %s",
        (email,),
    )[0]


def plans(db_url):
    return q(db_url, "SELECT p.id, s.code FROM career_plans p JOIN statuses s ON s.id = p.status_id ORDER BY p.id")


@pytest.fixture
def h(client):
    headers = auth_header(register(client).json()["token"])
    client.put("/api/me/direction", headers=headers, json={"direction": "qa"})
    return headers


@pytest.fixture
def assessed(client, h):
    answer_all(client, h)
    res = complete(client, h)
    assert res.status_code == 200
    return res.json()["id"]


def preview(client, h, **body):
    return client.post("/api/plans/preview", headers=h, json={"pace": 10, **body})


def save(client, h, **body):
    return client.post("/api/plans", headers=h, json={"pace": 10, **body})


def test_plans_require_login(client):
    assert client.post("/api/plans/preview", json={"pace": 10}).status_code == 401
    assert client.post("/api/plans", json={"pace": 10}).status_code == 401
    assert client.get("/api/plans/active").status_code == 401


def test_plan_requires_direction(client):
    h = auth_header(register(client).json()["token"])
    res = preview(client, h)
    assert res.status_code == 409 and res.json()["detail"] == "Сначала выберите направление"


def test_plan_requires_completed_assessment(client, h, db_url):
    # Незавершённая оценка не считается.
    answer_all(client, h, {"testing": 1})
    for res in (preview(client, h), save(client, h)):
        assert res.status_code == 409
        assert res.json()["detail"] == {"code": "assessment_required", "message": "Сначала пройдите оценку навыков"}
    assert plans(db_url) == []


def test_preview_builds_plan_without_saving(client, h, db_url, assessed):
    res = preview(client, h)
    assert res.status_code == 200 and res.json()["status"] == "plan"
    plan = res.json()["plan"]
    assert plan["id"] is None and plan["assessment_id"] == assessed
    assert plan["position"] == {"code": "junior", "title": "Джун"} and plan["direction"]["code"] == "qa"

    reqs = {code: (r, m) for code, _, r, m in requirements(db_url, "junior")}
    gaps = {c for c, (r, _) in reqs.items() if LEVELS.get(c, 0) < r}
    steps = plan["steps"]
    assert {s["skill"]["code"] for s in steps} == gaps
    hpl = dict(q(db_url, "SELECT code, hours_per_level FROM skills"))
    for s in steps:
        code = s["skill"]["code"]
        assert s["level"] == LEVELS.get(code, 0) and s["target_level"] == reqs[code][0]
        assert s["labor_hours"] == hpl[code] * (s["target_level"] - s["level"])
        assert s["optional"] is (not reqs[code][1])
    order = [s["skill"]["code"] for s in steps]
    if {"testing", "autotests"} <= set(order):
        assert order.index("testing") < order.index("autotests")
    assert plan["total_hours"] == sum(s["labor_hours"] for s in steps)
    assert plan["target_date"] == steps[-1]["due_date"] and plan["target_date"] > date.today().isoformat()

    assert plans(db_url) == [] and outbox(db_url) == []
    assert profile(db_url) == (None, None)


def test_invalid_pace_a1_keeps_profile(client, h, db_url, assessed):
    assert save(client, h).status_code == 201
    before = (profile(db_url), plans(db_url))
    for pace in (1, 41):
        for res in (preview(client, h, pace=pace), save(client, h, pace=pace, replace=True)):
            assert res.status_code == 422
            detail = res.json()["detail"]
            assert (detail["code"], detail["field"], detail["min"], detail["max"]) == ("invalid_pace", "pace", 2, 40)
    assert (profile(db_url), plans(db_url)) == before == ((10, "junior"), before[1])


def test_save_activates_plan_and_links_assessment(client, h, db_url, assessed):
    res = save(client, h, pace=12)
    assert res.status_code == 201
    plan = res.json()
    assert plan["status"] == "active" and plan["assessment_id"] == assessed and plan["pace"] == 12
    assert q(db_url, "SELECT assessment_id FROM career_plans WHERE id = %s", (plan["id"],)) == [(assessed,)]
    assert profile(db_url) == (12, "junior")

    active = client.get("/api/plans/active", headers=h).json()
    assert active == {"plan": plan, "legacy_plan": False}
    assert [s["order"] for s in plan["steps"]] == list(range(1, len(plan["steps"]) + 1))
    assert sum(len(s["materials"]) for s in plan["steps"]) == q(
        db_url, "SELECT count(*) FROM plan_step_material")[0][0]
    letters = outbox(db_url, "plan_activated")
    assert len(letters) == 1 and letters[0][2] is None


def test_no_activation_letter_when_reminders_off(client, h, db_url, assessed):
    run(db_url, "UPDATE accounts SET reminders_on = false")
    assert save(client, h).status_code == 201
    assert outbox(db_url, "plan_activated") == []


def test_replace_active_plan_a5(client, h, db_url, assessed):
    first = save(client, h).json()
    res = save(client, h, pace=20)
    assert res.status_code == 409
    detail = res.json()["detail"]
    assert detail["code"] == "active_plan_exists" and detail["active_plan"]["id"] == first["id"]
    assert plans(db_url) == [(first["id"], "active")]
    assert profile(db_url) == (10, "junior")

    second = save(client, h, pace=20, replace=True)
    assert second.status_code == 201
    assert plans(db_url) == [(first["id"], "archived"), (second.json()["id"], "active")]
    assert client.get("/api/plans/active", headers=h).json()["plan"]["id"] == second.json()["id"]
    assert profile(db_url) == (20, "junior")


def test_missing_materials_a3_one_letter_per_skill_on_save(client, h, db_url, assessed):
    cm = register(client, email="cm@example.com").json()["user"]["id"]
    run(db_url, "UPDATE accounts SET role = 'content_manager', email_verified_at = now(), "
        "status_id = (SELECT id FROM statuses WHERE entity_type = 'account' AND code = 'active') WHERE id = %s", (cm,))
    step_codes = [s["skill"]["code"] for s in preview(client, h).json()["plan"]["steps"]]
    bare = step_codes[0]
    run(db_url, "DELETE FROM skill_material WHERE skill_id = (SELECT id FROM skills WHERE code = %s)", (bare,))

    shown = preview(client, h).json()["plan"]
    assert next(s for s in shown["steps"] if s["skill"]["code"] == bare)["materials"] == []
    assert outbox(db_url, "missing_materials") == []  # показ (п. 8) - без письма

    assert save(client, h).status_code == 201
    assert save(client, h, replace=True).status_code == 201
    letters = outbox(db_url, "missing_materials")
    skill_id = q(db_url, "SELECT id FROM skills WHERE code = %s", (bare,))[0][0]
    assert letters == [(cm, "missing_materials", "missing_materials:%d" % skill_id, letters[0][3])]
    assert "нет материалов" in letters[0][3]


def test_missing_materials_without_content_manager(client, h, db_url, assessed):
    code = preview(client, h).json()["plan"]["steps"][0]["skill"]["code"]
    run(db_url, "DELETE FROM skill_material WHERE skill_id = (SELECT id FROM skills WHERE code = %s)", (code,))
    assert save(client, h).status_code == 201
    assert outbox(db_url, "missing_materials") == []


def test_no_gaps_a2_next_position_changes_profile_only_on_save(client, h, db_url):
    junior = {code: r for code, _, r, _ in requirements(db_url, "junior")}
    answer_all(client, h, {code: junior.get(code, 0) for code in LEVELS})
    assert complete(client, h).status_code == 200

    res = preview(client, h)
    assert res.status_code == 200
    assert res.json() == {"status": "ready", "position": {"code": "junior", "title": "Джун"},
                          "next_position": {"code": "middle", "title": "Мидл"}}
    blocked = save(client, h)
    assert blocked.status_code == 409 and blocked.json()["detail"]["code"] == "no_gaps"
    assert blocked.json()["detail"]["next_position"]["code"] == "middle"

    # Согласие на следующую позицию: показ не меняет профиль, сохранение - меняет.
    shown = preview(client, h, position="middle")
    assert shown.status_code == 200 and shown.json()["plan"]["position"]["code"] == "middle"
    assert profile(db_url) == (None, None) and plans(db_url) == []
    saved = save(client, h, position="middle", pace=8)
    assert saved.status_code == 201 and saved.json()["position"]["code"] == "middle"
    assert profile(db_url) == (8, "middle")
    assert client.get("/api/me", headers=h).json()["target_position"] == "middle"


def test_middle_to_senior(client, h, db_url):
    middle = {code: r for code, _, r, _ in requirements(db_url, "middle")}
    answer_all(client, h, {code: max(middle.get(code, 0), 1) for code in LEVELS})
    assert complete(client, h).status_code == 200
    res = preview(client, h, position="middle")
    assert res.json()["next_position"]["code"] == "senior"
    plan = save(client, h, position="senior", pace=10)
    assert plan.status_code == 201
    assert plan.json()["daily_tasks"] and profile(db_url) == (10, "senior")
    assert client.get("/api/skill-map", headers=h).json()["position"]["code"] == "senior"


def test_no_next_position(client, h):
    answer_all(client, h, {code: 3 for code in LEVELS})
    assert complete(client, h).status_code == 200
    res = preview(client, h, position="senior")
    assert res.json()["status"] == "ready" and res.json()["next_position"] is None


def test_unknown_position(client, h, assessed):
    res = preview(client, h, position="lead")
    assert res.status_code == 422 and res.json()["detail"]["code"] == "unknown_position"


def test_dependency_cycle_in_directory(client, h, db_url, assessed):
    # testcases уже зависит от testing; обратная связь замыкает цикл.
    run(
        db_url,
        "INSERT INTO skill_prerequisite (skill_id, prerequisite_id) SELECT t.id, c.id FROM skills t, skills c "
        "WHERE t.code = 'testing' AND c.code = 'testcases'",
    )
    answer_all(client, h, {**LEVELS, "testing": 0, "testcases": 0})
    assert complete(client, h).status_code == 200
    res = preview(client, h)
    assert res.status_code == 500 and res.json()["detail"]["code"] == "dependency_cycle"
    assert save(client, h).status_code == 500 and plans(db_url) == []


def test_legacy_template_plan_does_not_break_progress(client, h):
    assert client.get("/api/plans/active", headers=h).json() == {"plan": None, "legacy_plan": False}
    state = {"plan": {"pace": "normal", "saved_at": "2026-12-01T10:00:00Z", "task_checks": {"1:0": True}}}
    assert client.put("/api/me/state", headers=h, json={"state": state}).status_code == 200
    assert client.get("/api/plans/active", headers=h).json() == {"plan": None, "legacy_plan": True}


def test_active_plan_wins_over_legacy(client, h, assessed):
    client.put("/api/me/state", headers=h, json={"state": {"plan": {"saved_at": "2026-12-01T10:00:00Z"}}})
    save(client, h)
    active = client.get("/api/plans/active", headers=h).json()
    assert active["plan"] is not None and active["legacy_plan"] is False


def test_notifier_dedup_key(client, db_url):
    with client:
        pool = client.app.state.pool
        uid = register(client).json()["user"]["id"]
        n = EmailNotifier(pool)
        to = Account(uid, "user@example.com", "Катя")
        assert n.send(to, "Тема", "Текст", "missing_materials", "missing_materials:1") is True
        assert n.send(to, "Тема", "Текст", "missing_materials", "missing_materials:1") is False
        assert n.send(to, "Тема", "Текст", "missing_materials", "missing_materials:2") is True
        assert n.send(to, "Тема", "Текст", "weekly_reminder") is True
        assert n.send(to, "Тема", "Текст", "weekly_reminder") is True
    assert len(outbox(db_url, "missing_materials")) == 2 and len(outbox(db_url, "weekly_reminder")) == 2


def test_plan_today_in_service_time_zone(client, h, assessed, monkeypatch):
    from app import config

    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 13, 18, 0, tzinfo=timezone.utc).astimezone(tz)

    monkeypatch.setattr(config, "datetime", Clock)
    plan = preview(client, h).json()["plan"]
    assert plan["created_at"] == "2026-12-14"
    first = plan["steps"][0]
    days = -(-first["labor_hours"] * 7 // 10)
    assert first["due_date"] == (date(2026, 12, 14) + timedelta(days=days)).isoformat()


# А4. Все уровни 0; api (необязательный) зависит от testing, bugreports (обязательный) - от sql (необязательного).
# F4: testing 40 ч, testcases 30, api 20, sql 25, bugreports 20, devtools 10.
F4_ORDER = ["testing", "testcases", "api", "sql", "bugreports", "devtools"]
HOURS = {"testing": 40, "testcases": 30, "api": 20, "sql": 25, "bugreports": 20, "devtools": 10}


@pytest.fixture
def reorder(client, h, db_url):
    run(
        db_url,
        "INSERT INTO skill_prerequisite (skill_id, prerequisite_id) SELECT s.id, p.id FROM skills s, skills p "
        "WHERE (s.code, p.code) IN (('api', 'testing'), ('bugreports', 'sql'))",
    )
    answer_all(client, h, zeros())
    assert complete(client, h).status_code == 200


def step_codes(plan):
    return [s["skill"]["code"] for s in plan["steps"]]


def expected_dues(start, order, pace=10):
    out, total = [], 0
    for code in order:
        total += HOURS[code]
        out.append((start + timedelta(days=-(-total * 7 // pace))).isoformat())
    return out


def test_reorder_default_and_prerequisites_in_steps(client, h, reorder):
    plan = preview(client, h).json()["plan"]
    assert step_codes(plan) == F4_ORDER and plan["custom_order"] is False
    pre = {s["skill"]["code"]: s["prerequisites"] for s in plan["steps"]}
    assert pre["api"] == ["testing"] and pre["bugreports"] == ["sql", "testing"] and pre["devtools"] == []


def test_reorder_preview_recalculates_without_saving(client, h, db_url, reorder):
    order = ["devtools", "testing", "testcases", "api", "sql", "bugreports"]
    res = preview(client, h, order=order)
    assert res.status_code == 200
    plan = res.json()["plan"]
    assert step_codes(plan) == order and plan["custom_order"] is True
    assert [s["order"] for s in plan["steps"]] == [1, 2, 3, 4, 5, 6]
    start = date.fromisoformat(plan["created_at"])
    assert [s["due_date"] for s in plan["steps"]] == expected_dues(start, order)
    assert plan["target_date"] == expected_dues(start, F4_ORDER)[-1]  # сумма часов та же
    assert plans(db_url) == [] and profile(db_url) == (None, None)


def test_reorder_with_pace(client, h, reorder):
    order = ["testing", "api", "testcases", "sql", "bugreports", "devtools"]
    plan = preview(client, h, order=order, pace=20).json()["plan"]
    assert step_codes(plan) == order and plan["pace"] == 20
    assert [s["due_date"] for s in plan["steps"]] == expected_dues(date.fromisoformat(plan["created_at"]), order, 20)


def test_reorder_saved_in_chosen_order(client, h, db_url, reorder):
    order = ["testing", "testcases", "sql", "api", "bugreports", "devtools"]
    shown = preview(client, h, order=order).json()["plan"]
    res = save(client, h, order=order)
    assert res.status_code == 201
    stored = q(db_url, "SELECT k.code FROM plan_steps s JOIN skills k ON k.id = s.skill_id ORDER BY s.step_order")
    assert [r[0] for r in stored] == order
    active = client.get("/api/plans/active", headers=h).json()["plan"]
    assert step_codes(active) == order
    assert [s["due_date"] for s in active["steps"]] == [s["due_date"] for s in shown["steps"]]


@pytest.mark.parametrize("order, reason", [
    (["api", "testing", "testcases", "sql", "bugreports", "devtools"], "prerequisite"),
    (["testing", "testcases", "api", "bugreports", "sql", "devtools"], "dependent"),
    (["testing", "api", "sql", "bugreports", "testcases", "devtools"], "mandatory_moved"),
    (["testing", "testcases", "api", "sql", "bugreports", "git"], "steps_changed"),
    (["testing", "testcases", "api", "sql", "bugreports", "devtools", "devtools"], "steps_changed"),
    (["testing", "testcases", "api", "sql", "bugreports"], "steps_changed"),
])
def test_reorder_forged_order_rejected(client, h, db_url, reorder, order, reason):
    for call in (preview, save):
        res = call(client, h, order=order)
        assert res.status_code == 422
        detail = res.json()["detail"]
        assert detail["code"] == "invalid_order" and detail["reason"] == reason and detail["message"]
    assert plans(db_url) == [] and profile(db_url) == (None, None) and outbox(db_url) == []


def test_reorder_error_names_skills(client, h, reorder):
    detail = preview(client, h, order=["testing", "testcases", "api", "bugreports", "sql", "devtools"]).json()["detail"]
    assert (detail["skill"], detail["other"]) == ("sql", "bugreports")
    assert "раньше" in detail["message"]
