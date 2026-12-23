import copy
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi import HTTPException

from app.services import accounts, directory_manage
from app.services.directory_models import PublishIn

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


@pytest.fixture
def manager(client, db_url):
    data = register(client, email="manager@example.com").json()
    with psycopg.connect(db_url) as conn:
        accounts.set_role(conn, data["user"]["id"], "content_manager")
    return auth_header(data["token"])


def current(client, manager):
    response = client.get("/api/manage/catalogue", headers=manager)
    assert response.status_code == 200, response.text
    return response.json()


def save(client, manager, kind, item, data=None, state=None):
    state = state or current(client, manager)
    return client.put("/api/manage/drafts", headers=manager, json={
        "entity_type": kind, "entity_key": str(item["id"]), "data": data or item["data"],
        "revision": 0, "base_revision": state["base_revision"],
    })


def publish(client, manager, draft):
    state = current(client, manager)
    item = next(d for d in state["drafts"] if d["id"] == draft["id"])
    return client.post(f"/api/manage/drafts/{draft['id']}/publish", headers=manager, json={
        "revision": draft["revision"], "direction_ids": [d["id"] for d in item["affected"]],
    })


def test_permissions_are_exact(client, db_url, manager):
    assert client.get("/api/manage/catalogue").status_code == 401
    for role in ("user", "admin"):
        data = register(client, email=f"{role}@example.com").json()
        with psycopg.connect(db_url) as conn:
            accounts.set_role(conn, data["user"]["id"], role)
        headers = auth_header(data["token"])
        assert client.get("/api/manage/catalogue", headers=headers).status_code == 403
        assert client.post("/api/manage/drafts/1/publish", headers=headers,
                           json={"revision": 1, "direction_ids": []}).status_code == 403


def test_shared_skill_draft_is_invisible_and_publish_versions_every_direction(client, db_url, manager):
    state = current(client, manager)
    skill = next(r for r in state["catalogue"]["skill"] if r["data"]["code"] == "git")
    directions = [r for r in state["catalogue"]["direction"] if skill["id"] in r["data"]["skills"]]
    public = client.get("/api/directory").json()
    changed = {**skill["data"], "title": "Git updated", "weight": 2.5}
    response = save(client, manager, "skill", skill, changed, state)
    assert response.status_code == 200, response.text
    draft = response.json()
    assert client.get("/api/directory").json() == public
    stale_confirmation = client.post(f"/api/manage/drafts/{draft['id']}/publish", headers=manager,
                                      json={"revision": 1, "direction_ids": []})
    assert stale_confirmation.status_code == 409
    assert publish(client, manager, draft).status_code == 200
    published = client.get("/api/directory").json()
    assert published["skills"]["git"]["title"] == "Git updated"
    assert published["skills"]["git"]["weight"] == 2.5
    for direction in directions:
        code = direction["data"]["code"]
        assert next(d for d in published["directions"] if d["code"] == code)["version"] == direction["version"] + 1
        for version in (direction["version"], direction["version"] + 1):
            snap = client.get(f"/api/manage/directions/{direction['id']}/versions/{version}", headers=manager).json()
            git = next(s for s in snap["skills"] if s["code"] == "git")
            assert git["title"] == ("Git updated" if version > direction["version"] else skill["data"]["title"])
    assert current(client, manager)["drafts"] == []
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM audit_log WHERE action = 'directory.publish'").fetchone()[0] == 1


def test_cycles_and_invalid_references_are_rejected(client, manager):
    state = current(client, manager)
    skills = state["catalogue"]["skill"]
    child = next(s for s in skills if s["data"]["prerequisites"])
    parent = next(s for s in skills if s["id"] == child["data"]["prerequisites"][0])
    response = save(client, manager, "skill", parent, {**parent["data"], "prerequisites": [child["id"]]})
    assert response.status_code == 422 and "цикл" in response.json()["detail"]
    assert save(client, manager, "skill", parent, {**parent["data"], "prerequisites": [999999]}).status_code == 422
    assert save(client, manager, "skill", parent, {**parent["data"], "code": "different-code"}).status_code == 422
    assert save(client, manager, "skill", parent, {**parent["data"], "weight": -1}).status_code == 422
    assert current(client, manager)["drafts"] == []


def test_optimistic_conflict_and_discard(client, manager):
    state = current(client, manager)
    item = state["catalogue"]["area"][0]
    draft = save(client, manager, "area", item).json()
    assert save(client, manager, "area", item).status_code == 409
    payload = dict(entity_type="area", entity_key=str(item["id"]), data={**item["data"], "title": "Changed area"},
                   revision=1, base_revision=state["base_revision"])
    revised = client.put("/api/manage/drafts", headers=manager, json=payload).json()
    assert revised["revision"] == 2
    assert publish(client, manager, draft).status_code == 409
    assert client.delete(f"/api/manage/drafts/{draft['id']}?revision=1", headers=manager).status_code == 409
    assert client.delete(f"/api/manage/drafts/{draft['id']}?revision=2", headers=manager).status_code == 204
    assert current(client, manager)["drafts"] == []


def test_other_publication_invalidates_old_draft(client, manager):
    state = current(client, manager)
    first, second = state["catalogue"]["area"][:2]
    draft1 = save(client, manager, "area", first, {**first["data"], "title": "First update"}, state).json()
    draft2 = save(client, manager, "area", second, {**second["data"], "title": "Second update"}, state).json()
    assert publish(client, manager, draft1).status_code == 200
    assert publish(client, manager, draft2).status_code == 409


def test_new_skill_material_area_and_direction_publish(client, manager):
    state = current(client, manager)
    data = dict(code="new-topic", title="New topic", description="New topic description", section="Основы",
                weight=1, hours_per_level=10, prerequisites=[], materials=[])
    draft = save(client, manager, "skill", {"id": "new:topic", "data": data}).json()
    skill_id = publish(client, manager, draft).json()["id"]
    material = dict(title="New article", type="article", url="https://example.com/material", difficulty=1,
                    status="published", skills=[skill_id])
    material.update(language="English", duration_minutes=25)
    draft = save(client, manager, "material", {"id": "new:material", "data": material}).json()
    assert publish(client, manager, draft).status_code == 200
    area = dict(title="New area", description="New interest area")
    draft = save(client, manager, "area", {"id": "new:area", "data": area}).json()
    area_id = publish(client, manager, draft).json()["id"]
    direction = dict(code="new-direction", title="New direction", description="New direction description",
                     typical_tasks="First task", entry_threshold=1, demand=2, status="published", skills=[skill_id],
                     areas=[area_id], positions=[dict(code=code, title=code, requirements=[
                         dict(skill_id=skill_id, required_level=level, mandatory=True)])
                         for code, level in (("junior", 1), ("middle", 2), ("senior", 3))])
    draft = save(client, manager, "direction", {"id": "new:direction", "data": direction}).json()
    direction_id = publish(client, manager, draft).json()["id"]
    public = client.get("/api/directory").json()
    assert next(d for d in public["directions"] if d["code"] == "new-direction")["version"] == 1
    assert public["skills"]["new-topic"]["materials"]
    published_material = next(m for m in public["materials"] if m["title"] == "New article")
    assert (published_material["language"], published_material["duration_minutes"]) == ("English", 25)
    assert client.get(f"/api/manage/directions/{direction_id}/versions/1", headers=manager).status_code == 200


def test_archives_and_removal_preserve_history(client, db_url, manager):
    state = current(client, manager)
    direction = state["catalogue"]["direction"][0]
    removed = direction["data"]["skills"][-1]
    data = copy.deepcopy(direction["data"])
    data["skills"].remove(removed)
    for position in data["positions"]:
        position["requirements"] = [r for r in position["requirements"] if r["skill_id"] != removed]
    draft = save(client, manager, "direction", direction, data).json()
    assert publish(client, manager, draft).status_code == 200
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT id FROM skills WHERE id = %s", (removed,)).fetchone()
    current_direction = next(r for r in current(client, manager)["catalogue"]["direction"] if r["id"] == direction["id"])
    draft = save(client, manager, "direction", current_direction, {**current_direction["data"], "status": "archived"}).json()
    assert publish(client, manager, draft).status_code == 200
    assert direction["data"]["code"] not in {d["code"] for d in client.get("/api/directory").json()["directions"]}
    history = client.get(f"/api/manage/directions/{direction['id']}/versions", headers=manager).json()["items"]
    assert len(history) == direction["version"] + 2


def test_material_archive_changes_visibility_after_publish(client, manager):
    material = current(client, manager)["catalogue"]["material"][0]
    draft = save(client, manager, "material", material, {**material["data"], "status": "archived"}).json()
    assert material["id"] in {m["id"] for m in client.get("/api/directory").json()["materials"]}
    assert publish(client, manager, draft).status_code == 200
    assert material["id"] not in {m["id"] for m in client.get("/api/directory").json()["materials"]}


def test_publish_rolls_back_changes_snapshot_and_audit(client, db_url, manager):
    area = current(client, manager)["catalogue"]["area"][0]
    draft = save(client, manager, "area", area, {**area["data"], "title": "Rolled back"}).json()
    before = current(client, manager)
    body = PublishIn(revision=1, direction_ids=[r["id"] for r in before["drafts"][0]["affected"]])
    with psycopg.connect(db_url) as conn:
        actor_id = conn.execute("SELECT id FROM accounts WHERE email = 'manager@example.com'").fetchone()[0]
        directory_manage.publish(conn, draft["id"], body, actor_id)
        conn.rollback()
    assert current(client, manager) == before
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM audit_log WHERE action = 'directory.publish'").fetchone()[0] == 0


def test_parallel_publications_only_apply_once(client, db_url, manager):
    area = current(client, manager)["catalogue"]["area"][0]
    draft = save(client, manager, "area", area, {**area["data"], "title": "Parallel update"}).json()
    state = current(client, manager)
    body = PublishIn(revision=1, direction_ids=[r["id"] for r in state["drafts"][0]["affected"]])
    with psycopg.connect(db_url) as conn:
        actor_id = conn.execute("SELECT id FROM accounts WHERE email = 'manager@example.com'").fetchone()[0]

    def run(_):
        try:
            with psycopg.connect(db_url) as conn:
                directory_manage.publish(conn, draft["id"], body, actor_id)
            return 200
        except HTTPException as error:
            return error.status_code

    with ThreadPoolExecutor(2) as executor:
        assert sorted(executor.map(run, range(2))) == [200, 404]


def test_completed_assessment_keeps_answers_readiness_and_version(client, db_url, manager):
    from .test_assessments_complete import LEVELS, answer_all, complete
    user = register(client, email="student@example.com").json()
    headers = auth_header(user["token"])
    client.put("/api/me/direction", headers=headers, json={"direction": "qa"})
    answer_all(client, headers, LEVELS)
    response = complete(client, headers)
    assert response.status_code == 200
    assessment_id = response.json()["id"]
    with psycopg.connect(db_url) as conn:
        before = conn.execute("SELECT directory_version, readiness FROM skill_assessments WHERE id = %s", (assessment_id,)).fetchone()
        answers = conn.execute("SELECT skill_id, level FROM assessment_answers WHERE assessment_id = %s ORDER BY skill_id", (assessment_id,)).fetchall()
    skill = next(r for r in current(client, manager)["catalogue"]["skill"] if r["data"]["code"] == "testing")
    draft = save(client, manager, "skill", skill, {**skill["data"], "weight": 2.75}).json()
    assert publish(client, manager, draft).status_code == 200
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT directory_version, readiness FROM skill_assessments WHERE id = %s", (assessment_id,)).fetchone() == before
        assert conn.execute("SELECT skill_id, level FROM assessment_answers WHERE assessment_id = %s ORDER BY skill_id", (assessment_id,)).fetchall() == answers


def test_public_directory_reads_one_version_during_publication(client, db_url, monkeypatch):
    from app.services import directory

    before = client.get("/api/directory").json()

    def publish_between_queries(conn):
        rows = {"directions": conn.execute(directory.PUBLISHED_DIRECTIONS).fetchall()}
        with psycopg.connect(db_url) as writer:
            writer.execute("UPDATE skills SET title = 'Concurrent change' WHERE code = 'git'")
            writer.execute("UPDATE directions SET version = version + 1")
        for name, query in directory.QUERIES.items():
            rows[name] = conn.execute(query).fetchall()
        return rows

    monkeypatch.setattr(directory, "fetch_rows", publish_between_queries)
    response = client.get("/api/directory")
    assert response.status_code == 200 and response.json() == before
