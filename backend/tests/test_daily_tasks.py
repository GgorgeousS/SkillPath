from concurrent.futures import ThreadPoolExecutor
from datetime import date

import psycopg
import pytest

from .conftest import auth_header, register, requires_db
from .test_plans_api import assessed, h, save
from .test_assessments_complete import answer_all, complete, requirements

pytestmark = requires_db


def current(client, h):
    return client.get("/api/plans/active", headers=h).json()["plan"]


def mark(client, h, task, done=True):
    return client.put(f"/api/plans/active/tasks/{task}", headers=h, json={"done": done})


@pytest.mark.parametrize("pace", [2, 10, 40])
def test_daily_budget_and_hours(client, h, assessed, pace):
    plan = save(client, h, pace=pace).json()
    tasks = plan["daily_tasks"]
    assert sum(t["minutes"] for t in tasks) == plan["total_hours"] * 60
    start = date.fromisoformat(tasks[0]["date"])
    days = {}
    for task in tasks:
        days[task["date"]] = days.get(task["date"], 0) + task["minutes"]
        assert task["minutes"] > 0
    for scheduled, minutes in days.items():
        day = (date.fromisoformat(scheduled) - start).days
        assert minutes <= (day + 1) * pace * 60 // 7 - day * pace * 60 // 7
    assert current(client, h)["daily_tasks"] == tasks


def test_task_progress_persists_and_step_waits_for_all_tasks(client, h, assessed):
    plan = save(client, h).json()
    first = plan["daily_tasks"][0]
    changed = mark(client, h, first["id"]).json()
    assert changed["daily_progress"]["done"] == 1
    assert changed["daily_progress"]["minutes_left"] == plan["total_hours"] * 60 - first["minutes"]
    assert changed["progress"]["hours_left"] < plan["progress"]["hours_left"]
    assert not changed["steps"][0]["done"]
    assert current(client, h)["daily_tasks"][0]["done"]
    for task in plan["daily_tasks"]:
        if task["skill_code"] == first["skill_code"]:
            assert mark(client, h, task["id"]).status_code == 200
    assert current(client, h)["steps"][0]["done"]
    assert mark(client, h, first["id"], False).status_code == 200
    assert not current(client, h)["steps"][0]["done"]


def test_task_privacy_idempotence_and_parallel_mark(client, h, assessed):
    plan = save(client, h).json()
    task = plan["daily_tasks"][0]["id"]
    other = auth_header(register(client, "other@example.com").json()["token"])
    assert mark(client, other, task).status_code == 409
    assert client.put(f"/api/plans/active/tasks/{task}", json={"done": True}).status_code == 401
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: mark(client, h, task).status_code, range(2))) == [200, 200]
    assert current(client, h)["daily_progress"]["done"] == 1
    assert mark(client, h, 999999999).status_code == 404


def test_recalculate_preserves_done_work_and_minutes(client, h, assessed):
    plan = save(client, h).json()
    first = plan["daily_tasks"][0]
    mark(client, h, first["id"])
    before = current(client, h)
    dry = client.patch("/api/plans/active", headers=h, json={"pace": 2, "dry_run": True})
    assert dry.status_code == 200
    assert current(client, h)["daily_tasks"] == before["daily_tasks"]
    res = client.patch("/api/plans/active", headers=h, json={"pace": 2})
    assert res.status_code == 200
    tasks = res.json()["daily_tasks"]
    assert next(t for t in tasks if t["id"] == first["id"]) == next(t for t in before["daily_tasks"] if t["id"] == first["id"])
    assert sum(t["minutes"] for t in tasks) == plan["total_hours"] * 60


def test_old_plan_backfilled_once_and_completed_steps_preserved(client, h, assessed, db_url):
    plan = save(client, h).json()
    code = plan["steps"][0]["skill"]["code"]
    client.put(f"/api/plans/active/steps/{code}", headers=h, json={"done": True})
    with psycopg.connect(db_url) as conn:
        conn.execute("DELETE FROM daily_tasks")
    restored = current(client, h)
    assert all(t["done"] for t in restored["daily_tasks"] if t["skill_code"] == code)
    assert restored["daily_tasks"] == current(client, h)["daily_tasks"]


def test_last_task_completes_plan_and_completed_plan_is_read_only(client, h, assessed):
    plan = save(client, h).json()
    first_code = plan["steps"][0]["skill"]["code"]
    for step in plan["steps"][1:]:
        client.put("/api/plans/active/steps/" + step["skill"]["code"], headers=h, json={"done": True})
    tasks = [t for t in plan["daily_tasks"] if t["skill_code"] == first_code]
    for task in tasks:
        response = mark(client, h, task["id"])
        assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["daily_progress"]["percent"] == 100
    assert result["daily_progress"]["minutes_left"] == 0
    assert mark(client, h, tasks[-1]["id"], False).status_code == 409


def javascript_plan(client, h, db_url, level=0, position="junior"):
    client.put("/api/me/direction", headers=h, json={"direction": "frontend"})
    levels = {code: required for code, _, required, _ in requirements(db_url, position, "frontend")}
    levels["javascript"] = level
    answer_all(client, h, levels)
    assert complete(client, h).status_code == 200
    result = save(client, h, position=position)
    assert result.status_code == 201, result.text
    return result.json()


@pytest.mark.parametrize("level,position,first", [
    (0, "junior", "Переменные"), (1, "junior", "Преобразование массива через map"), (2, "middle", "Цепочка прототипов"),
])
def test_javascript_topics_follow_level_and_order(client, h, db_url, level, position, first):
    plan = javascript_plan(client, h, db_url, level, position)
    tasks = [t for t in plan["daily_tasks"] if t["skill_code"] == "javascript"]
    titles = list(dict.fromkeys(t["title"] for t in tasks))
    assert titles[0].startswith(first)
    assert any("Практика" in title or "практика" in title for title in titles)
    if level < 2:
        assert titles.index("Объявление class") < titles.index("Дерево DOM")
    assert all(t["topic_url"].startswith("https://learn.javascript.ru/") for t in tasks)
    assert sum(t["minutes"] for t in plan["daily_tasks"]) == plan["total_hours"] * 60
    changed = mark(client, h, tasks[0]["id"]).json()
    done = next(t for t in changed["daily_tasks"] if t["id"] == tasks[0]["id"])
    assert done["done"]
    response = client.patch("/api/plans/active", headers=h, json={"pace": 2})
    assert response.status_code == 200
    tasks_after = response.json()["daily_tasks"]
    assert next(t for t in tasks_after if t["id"] == done["id"]) == done
    assert list(dict.fromkeys(t["title"] for t in tasks_after if t["skill_code"] == "javascript" and not t["done"])) == list(dict.fromkeys(t["title"] for t in tasks if t["id"] != done["id"]))


def test_existing_generic_javascript_upgraded_once_preserves_completed(client, h, db_url):
    plan = javascript_plan(client, h, db_url)
    with psycopg.connect(db_url) as conn:
        step_id, minutes = conn.execute(
            "SELECT t.step_id,sum(t.minutes)::int FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id JOIN skills k ON k.id=s.skill_id WHERE s.plan_id=%s AND k.code='javascript' GROUP BY t.step_id", (plan["id"],)
        ).fetchone()
        conn.execute("DELETE FROM daily_tasks WHERE step_id=%s", (step_id,))
        conn.execute("UPDATE career_plans SET daily_curriculum_version=0 WHERE id=%s", (plan["id"],))
        done_id = conn.execute(
            "INSERT INTO daily_tasks(step_id,title,minutes,scheduled_on,done,done_at) VALUES(%s,'Изучить материалы: JavaScript',85,current_date,true,now()) RETURNING id", (step_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO daily_tasks(step_id,title,minutes,scheduled_on) VALUES(%s,'Практика: JavaScript',%s,current_date)", (step_id, minutes - 85)
        )
    changed = current(client, h)
    done = next(t for t in changed["daily_tasks"] if t["id"] == done_id)
    assert done["done"] and done["minutes"] == 85
    assert any(t["title"] == "Объявление class" for t in changed["daily_tasks"])
    assert not any(t["title"] == "Практика: JavaScript" for t in changed["daily_tasks"])
    assert sum(t["minutes"] for t in changed["daily_tasks"]) == plan["total_hours"] * 60
    assert current(client, h)["daily_tasks"] == changed["daily_tasks"]
    assert changed["daily_progress"]["minutes_left"] == plan["total_hours"] * 60 - 85


def test_daily_lesson_has_small_topics_and_practice(client, h, db_url):
    plan = javascript_plan(client, h, db_url)
    days = {}
    for task in plan["daily_tasks"]:
        days.setdefault(task["date"], []).append(task)
        assert task["topic_section"]
    assert len(days) == 56
    for tasks in days.values():
        assert len(tasks) == 4
        assert any("практика" in t["title"].lower() for t in tasks)
        assert all(t["minutes"] <= 22 for t in tasks)
    assert [t["title"] for t in next(iter(days.values()))] == [
        "Переменные let", "Константы const", "Имена переменных",
        "Практика: сохранить имя, возраст и город пользователя",
    ]


def test_previous_topic_plan_upgraded_once_without_losing_done(client, h, db_url):
    plan = javascript_plan(client, h, db_url)
    with psycopg.connect(db_url) as conn:
        step_id = conn.execute("SELECT id FROM plan_steps WHERE plan_id=%s", (plan["id"],)).fetchone()[0]
        conn.execute("DELETE FROM daily_tasks WHERE step_id=%s", (step_id,))
        conn.execute("UPDATE career_plans SET daily_curriculum_version=0 WHERE id=%s", (plan["id"],))
        done_id = conn.execute(
            "INSERT INTO daily_tasks(step_id,title,minutes,scheduled_on,done,done_at) VALUES(%s,'Переменные let и const, типы данных и преобразования',85,current_date,true,now()) RETURNING id", (step_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO daily_tasks(step_id,title,minutes,scheduled_on) VALUES(%s,'Практика: написать функцию расчёта стоимости со скидкой',%s,current_date)",
            (step_id, plan["total_hours"] * 60 - 85),
        )
    result = current(client, h)
    completed = next(t for t in result["daily_tasks"] if t["id"] == done_id)
    assert completed["done"] and completed["minutes"] == 85
    assert result["daily_progress"]["minutes_left"] == plan["total_hours"] * 60 - 85
    assert sum(t["minutes"] for t in result["daily_tasks"]) == plan["total_hours"] * 60
    assert current(client, h)["daily_tasks"] == result["daily_tasks"]
    assert current(client, h)["daily_tasks"] == result["daily_tasks"]


def test_every_catalog_path_has_level_specific_topics(client, db_url):
    from app.services.curriculum import topics, section

    with psycopg.connect(db_url) as conn:
        skills = conn.execute("SELECT code FROM skills").fetchall()
        paths = conn.execute("""
            SELECT DISTINCT d.code, p.code FROM directions d JOIN positions p ON p.direction_id=d.id
            JOIN skill_requirements r ON r.position_id=p.id WHERE r.required_level>0
        """).fetchall()
    assert len(paths) == 24
    assert len(skills) >= 138
    for (code,) in skills:
        for level in range(3):
            lessons = topics(code, level, level + 1)
            assert lessons and all(section(title) for title in lessons), (code, level)
            assert any("практика" in title.lower() for title in lessons), code
            assert not set(lessons).intersection(topics(code, 0, level)), code


def test_mobile_v1_preserves_done_and_replaces_generic_tasks(client, h, db_url):
    client.put("/api/me/direction", headers=h, json={"direction": "mobile"})
    levels = {code: required for code, _, required, _ in requirements(db_url, "junior", "mobile")}
    levels["kotlin"] = 0
    answer_all(client, h, levels)
    assert complete(client, h).status_code == 200
    plan = save(client, h, position="junior").json()
    tasks = plan["daily_tasks"]
    assert "main" in tasks[0]["title"]
    assert all(t["topic_section"] for t in tasks)
    with psycopg.connect(db_url) as conn:
        conn.execute("UPDATE career_plans SET daily_curriculum_version=1 WHERE id=%s", (plan["id"],))
        conn.execute("""UPDATE daily_tasks SET title='Изучить материалы: Kotlin'
                        WHERE step_id IN (SELECT id FROM plan_steps WHERE plan_id=%s)""", (plan["id"],))
        conn.execute("UPDATE daily_tasks SET done=true, done_at=now() WHERE id=%s", (tasks[0]["id"],))
    updated = current(client, h)
    done = [t for t in updated["daily_tasks"] if t["done"]]
    assert [t["id"] for t in done] == [tasks[0]["id"]]
    assert updated["daily_progress"]["minutes_left"] == plan["total_hours"] * 60 - tasks[0]["minutes"]
    assert all(t["topic_section"] for t in updated["daily_tasks"] if not t["done"])
    assert updated["daily_tasks"] == current(client, h)["daily_tasks"]
