import psycopg
import pytest

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


@pytest.fixture
def areas(client, db_url):
    with psycopg.connect(db_url) as c:
        return {title: i for i, title in c.execute("SELECT id, title FROM interest_areas")}


def ids(areas, *titles):
    return [areas[t] for t in titles]


@pytest.fixture
def h(client):
    return auth_header(register(client).json()["token"])


def test_match_requires_login(client, areas):
    assert client.post("/api/directions/match", json={"area_ids": list(areas.values())[:3]}).status_code == 401


def test_match_on_directory(client, areas, h):
    res = client.post("/api/directions/match", headers=h, json={"area_ids": ids(areas, "Интерфейсы сайтов и приложений", "Дизайн и визуальная эстетика", "Исследования и работа с людьми")})
    assert res.status_code == 200
    # QA, Mobile и Data Analyst - по 1 совпадению; выше QA: порог входа 1.
    assert res.json()["directions"] == [
        {"code": "uiux", "title": "Веб-дизайнер (UI/UX)", "matches": 3},
        {"code": "frontend", "title": "Frontend-разработчик", "matches": 2},
        {"code": "qa", "title": "Тестировщик (QA Manual)", "matches": 1},
    ]


def test_match_validation(client, areas, h):
    one = ids(areas, "Мобильные приложения")
    for body, text in (
        ({"area_ids": one * 3}, "Выберите не менее трёх областей"),
        ({"area_ids": one + [999999, 999998]}, "Неизвестная область интересов"),
    ):
        res = client.post("/api/directions/match", headers=h, json=body)
        assert res.status_code == 422 and res.json()["detail"] == text
    assert client.post("/api/directions/match", headers=h, json={}).status_code == 422


def test_match_ignores_draft_direction(client, areas, db_url, h):
    with psycopg.connect(db_url, autocommit=True) as c:
        status = c.execute("SELECT id FROM statuses WHERE entity_type = 'direction' AND code = 'draft'").fetchone()[0]
        d = c.execute("INSERT INTO directions (code, title, entry_threshold, demand, status_id) VALUES ('draft-dir', 'Черновик', 1, 3, %s) RETURNING id", (status,)).fetchone()[0]
        c.execute("INSERT INTO direction_interest_area (direction_id, interest_area_id) SELECT %s, id FROM interest_areas", (d,))
    res = client.post("/api/directions/match", headers=h, json={"area_ids": list(areas.values())[:3]})
    assert "draft-dir" not in [x["code"] for x in res.json()["directions"]]


def test_save_direction_and_areas(client, areas):
    token = register(client).json()["token"]
    h = auth_header(token)
    assert client.get("/api/me", headers=h).json()["target_direction"] is None
    chosen = ids(areas, "Качество и проверка продуктов", "Исследования и работа с людьми", "Данные и аналитика")
    res = client.put("/api/me/direction", headers=h, json={"direction": "qa", "area_ids": chosen + chosen[:1]})
    assert res.status_code == 200
    assert res.json() == {"target_direction": "qa", "interest_areas": sorted(chosen)}
    me = client.get("/api/me", headers=h).json()
    assert (me["target_direction"], me["interest_areas"]) == ("qa", sorted(chosen))

    # Повторный выбор заменяет области; без area_ids (ПЛ2, ПЛ11) области не меняются.
    other = ids(areas, "Мобильные приложения", "Серверная логика и API", "Интерфейсы сайтов и приложений")
    client.put("/api/me/direction", headers=h, json={"direction": "mobile", "area_ids": other})
    assert client.put("/api/me/direction", headers=h, json={"direction": "backend"}).json() == {"target_direction": "backend", "interest_areas": None}
    me = client.get("/api/me", headers=h).json()
    assert (me["target_direction"], me["interest_areas"]) == ("backend", sorted(other))


def test_save_direction_validation(client, areas, db_url):
    h = auth_header(register(client).json()["token"])
    with psycopg.connect(db_url, autocommit=True) as c:
        status = c.execute("SELECT id FROM statuses WHERE entity_type = 'direction' AND code = 'draft'").fetchone()[0]
        c.execute("INSERT INTO directions (code, title, entry_threshold, demand, status_id) VALUES ('draft-dir', 'Черновик', 1, 3, %s)", (status,))
    three = list(areas.values())[:3]
    cases = (
        ({"direction": "nope", "area_ids": three}, "Неизвестное направление"),
        ({"direction": "draft-dir"}, "Неизвестное направление"),
        ({"direction": "qa", "area_ids": three[:1] * 3}, "Выберите не менее трёх областей"),
        ({"direction": "qa", "area_ids": three[:2] + [999999]}, "Неизвестная область интересов"),
    )
    for body, text in cases:
        res = client.put("/api/me/direction", headers=h, json=body)
        assert res.status_code == 422 and res.json()["detail"] == text, body
    me = client.get("/api/me", headers=h).json()
    assert (me["target_direction"], me["interest_areas"]) == (None, [])


def test_save_direction_requires_login(client):
    assert client.put("/api/me/direction", json={"direction": "qa"}).status_code == 401
