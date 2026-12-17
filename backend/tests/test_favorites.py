import psycopg

from .conftest import auth_header, register, requires_db

pytestmark = requires_db


def test_favorites_are_private_idempotent_and_deleted_with_account(client, db_url):
    a = register(client).json()
    first = auth_header(a["token"])
    second = auth_header(register(client, "other@example.com").json()["token"])
    url = "/api/me/favorites"
    material = client.get("/api/directory").json()["materials"][0]["id"]
    item = f"{url}/{material}"
    assert client.get(url).status_code == 401
    assert client.put(item).status_code == 401
    assert client.delete(item).status_code == 401
    for _ in range(2):
        assert client.put(item, headers=first).status_code == 204
        assert client.delete(item, headers=second).status_code == 204
    assert client.get(url, headers=first).json() == {"material_ids": [material]}
    assert client.get(url, headers=second).json() == {"material_ids": []}
    for _ in range(2):
        assert client.delete(item, headers=first).status_code == 204
    assert client.get(url, headers=first).json() == {"material_ids": []}
    assert client.put(item, headers=first).status_code == 204
    assert client.delete("/api/me", headers=first).status_code == 204
    with psycopg.connect(db_url) as conn:
        assert conn.execute("SELECT count(*) FROM favorite_materials").fetchone()[0] == 0


def test_unavailable_material_cannot_be_added_and_can_be_removed(client, db_url):
    headers = auth_header(register(client).json()["token"])
    url = "/api/me/favorites"
    material = client.get("/api/directory").json()["materials"][0]["id"]
    item = f"{url}/{material}"
    assert client.put(f"{url}/9223372036854775807", headers=headers).status_code == 404
    assert client.put(item, headers=headers).status_code == 204
    with psycopg.connect(db_url) as conn:
        conn.execute(
            "UPDATE materials SET status_id = (SELECT id FROM statuses WHERE entity_type = 'material' AND code = 'archived') WHERE id = %s",
            (material,),
        )
    assert client.put(item, headers=headers).status_code == 404
    assert material not in {m["id"] for m in client.get("/api/directory").json()["materials"]}
    assert client.delete(item, headers=headers).status_code == 204
    assert client.get(url, headers=headers).json() == {"material_ids": []}
