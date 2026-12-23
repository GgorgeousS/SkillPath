import psycopg

from .conftest import requires_db

pytestmark = requires_db


def test_directory_public_and_complete(client):
    res = client.get("/api/directory")
    assert res.status_code == 200
    assert "no-cache" in res.headers["cache-control"]
    data = res.json()

    assert len(data["directions"]) == 8
    material_ids = {m["id"] for m in data["materials"]}
    for d in data["directions"]:
        assert [p["code"] for p in d["positions"]] == ["junior", "middle", "senior"], d["code"]
        assert d["typical_tasks"] and d["interest_areas"], d["code"]
        for p in d["positions"]:
            assert set(p["requirements"]) == set(d["skills"]), d["code"]
        middle, senior = [p["requirements"] for p in d["positions"][1:]]
        assert all(senior[k]["required_level"] >= r["required_level"] for k, r in middle.items())
        assert any(senior[k]["required_level"] > r["required_level"] and senior[k]["mandatory"]
                   for k, r in middle.items())
        for skill, pre in d["prerequisites"]:
            assert skill in d["skills"] and pre in d["skills"], d["code"]
        for code in d["skills"]:
            s = data["skills"][code]
            assert s["description"] and s["materials"], code
            assert set(s["materials"]) <= material_ids, code
    assert len(data["interest_areas"]) == 10

    fe = next(d for d in data["directions"] if d["code"] == "frontend")
    junior = fe["positions"][0]["requirements"]
    assert junior["spa"] == {"required_level": 2, "mandatory": True}
    assert junior["typescript"] == {"required_level": 0, "mandatory": False}
    assert ["css", "html"] in fe["prerequisites"]
    # Зависимость «Node.js после JavaScript» не относится к Backend: JavaScript в нём нет.
    be = next(d for d in data["directions"] if d["code"] == "backend")
    assert not any(s == "node" for s, _ in be["prerequisites"])


def test_directory_hides_drafts_and_archived(client, db_url):
    with psycopg.connect(db_url, autocommit=True) as c:
        status = lambda t, code: c.execute(
            "SELECT id FROM statuses WHERE entity_type = %s AND code = %s", (t, code)
        ).fetchone()[0]
        d = c.execute(
            "INSERT INTO directions (code, title, entry_threshold, demand, status_id) VALUES ('draft-dir', 'Черновик', 1, 1, %s) RETURNING id",
            (status("direction", "draft"),),
        ).fetchone()[0]
        s = c.execute(
            "INSERT INTO skills (code, title, section, weight, hours_per_level) VALUES ('draft-skill', 'Черновой навык', 'Основы', 1, 10) RETURNING id"
        ).fetchone()[0]
        c.execute("INSERT INTO direction_skill (direction_id, skill_id) VALUES (%s, %s)", (d, s))
        m = c.execute(
            "INSERT INTO materials (title, type, url, difficulty, status_id) VALUES ('Старый', 'article', 'https://old', 1, %s) RETURNING id",
            (status("material", "archived"),),
        ).fetchone()[0]
        c.execute("INSERT INTO skill_material (skill_id, material_id) SELECT id, %s FROM skills WHERE code = 'html'", (m,))

    data = client.get("/api/directory").json()
    assert "draft-dir" not in [d["code"] for d in data["directions"]]
    assert "draft-skill" not in data["skills"]
    assert m not in data["skills"]["html"]["materials"]
    assert m not in [x["id"] for x in data["materials"]]
