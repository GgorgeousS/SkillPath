import hashlib
import json

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from . import accounts, audit
from .directory_models import MODELS

TABLES = {"direction": "directions", "skill": "skills", "area": "interest_areas", "material": "materials"}


def lock(conn, actor_id):
    conn.execute("SELECT pg_advisory_xact_lock(73524, 3)")
    actor = accounts.locked_status(conn, actor_id)
    if not actor or actor[0] != "content_manager" or actor[1] not in ("active", "unconfirmed"):
        raise HTTPException(403, "Недостаточно прав")


def catalogue(conn):
    status_codes = dict(conn.execute("SELECT id, code FROM statuses"))
    links = {}
    for name, table, owner, child in (
        ("prerequisites", "skill_prerequisite", "skill_id", "prerequisite_id"),
        ("materials", "skill_material", "skill_id", "material_id"),
        ("material_skills", "skill_material", "material_id", "skill_id"),
        ("skills", "direction_skill", "direction_id", "skill_id"),
        ("areas", "direction_interest_area", "direction_id", "interest_area_id"),
    ):
        grouped = {}
        for parent_id, child_id in conn.execute(f"SELECT {owner}, {child} FROM {table} ORDER BY {owner}, {child}"):
            grouped.setdefault(parent_id, []).append(child_id)
        links[name] = grouped
    requirements = {}
    for position_id, skill_id, level, mandatory in conn.execute(
            "SELECT position_id, skill_id, required_level, mandatory FROM skill_requirements ORDER BY position_id, skill_id"):
        requirements.setdefault(position_id, []).append(dict(skill_id=skill_id, required_level=level, mandatory=mandatory))
    positions = {}
    for position_id, direction_id, code, title in conn.execute("SELECT id, direction_id, code, title FROM positions ORDER BY id"):
        positions.setdefault(direction_id, []).append(dict(code=code, title=title, requirements=requirements.get(position_id, [])))
    result = {}
    for kind, table in TABLES.items():
        rows = conn.execute(f"SELECT to_jsonb(t) FROM {table} t ORDER BY t.id").fetchall()
        result[kind] = []
        for (row,) in rows:
            entity_id = row.pop("id")
            version = row.pop("version", None)
            if kind in ("direction", "material"):
                row["status"] = status_codes[row.pop("status_id")]
            if kind == "skill":
                row["prerequisites"] = links["prerequisites"].get(entity_id, [])
                row["materials"] = links["materials"].get(entity_id, [])
            elif kind == "material":
                row["skills"] = links["material_skills"].get(entity_id, [])
                # Пустые новые поля не меняют отпечаток черновиков до миграции 012.
                for field in ("language", "duration_minutes"):
                    if row[field] is None:
                        del row[field]
            elif kind == "direction":
                row["skills"] = links["skills"].get(entity_id, [])
                row["areas"] = links["areas"].get(entity_id, [])
                row["positions"] = positions.get(entity_id, [])
            result[kind].append({"id": entity_id, "version": version, "data": row})
    return result


# Сравниваем снимок исходных данных с текущим, чтобы не затереть чужую публикацию.
def fingerprint(content):
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def drafts(conn):
    return [dict(id=r[0], entity_type=r[1], entity_key=r[2], data=r[3], base_revision=r[4], revision=r[5],
                 author_id=r[6], updated_at=r[7]) for r in conn.execute(
        "SELECT id, entity_type, entity_key, data, base_revision, revision, author_id, updated_at FROM directory_drafts ORDER BY id")]


def impacted(content, kind, key, data):
    entity_id = int(key) if key.isdigit() else None
    skills = set()
    if kind == "skill":
        skills.add(entity_id)
    elif kind == "material":
        skills.update(data["skills"])
        old = next((r for r in content["material"] if r["id"] == entity_id), None)
        if old:
            skills.update(old["data"]["skills"])
    return [dict(id=r["id"], title=r["data"]["title"], version=r["version"]) for r in content["direction"] if
            (kind == "direction" and r["id"] == entity_id)
            or (kind == "area" and entity_id in r["data"]["areas"])
            or bool(skills.intersection(r["data"]["skills"]))]


def validate_references(content, kind, key, data):
    entity_id = int(key) if key.isdigit() else None
    ids = {k: {r["id"] for r in rows} for k, rows in content.items()}
    if entity_id is not None and entity_id not in ids[kind]:
        raise HTTPException(404, "Запись справочника не найдена")
    old = next((r["data"] for r in content[kind] if r["id"] == entity_id), None)
    if old and "code" in old and old["code"] != data["code"]:
        raise HTTPException(422, "Код существующей записи менять нельзя")
    for field, referenced in (("skills", "skill"), ("areas", "area"), ("materials", "material"), ("prerequisites", "skill")):
        if field in data and not set(data[field]) <= ids[referenced]:
            raise HTTPException(422, "Выбрана отсутствующая запись справочника")
    if "code" in data and any(r["id"] != entity_id and r["data"]["code"] == data["code"] for r in content[kind]):
        raise HTTPException(409, "Код уже используется")
    if kind == "area" and any(r["id"] != entity_id and r["data"]["title"] == data["title"] for r in content[kind]):
        raise HTTPException(409, "Область с таким названием уже есть")
    if kind == "direction" and old:
        if not {p["code"] for p in old["positions"]} <= {p["code"] for p in data["positions"]}:
            raise HTTPException(422, "Существующие позиции сохраняются для истории оценок и планов")
    if kind == "skill":
        graph = {r["id"]: r["data"]["prerequisites"] for r in content["skill"]}
        graph[entity_id or -1] = data["prerequisites"]
        pending = set(graph)
        while pending:
            roots = {node for node in pending if not pending.intersection(graph[node])}
            if not roots:
                raise HTTPException(422, "Зависимости навыков образуют цикл")
            pending -= roots


def save_draft(conn, body, actor_id):
    lock(conn, actor_id)
    content = catalogue(conn)
    if fingerprint(content) != body.base_revision:
        raise HTTPException(409, "Опубликованный справочник изменился. Обновите данные и создайте черновик заново.")
    data = MODELS[body.entity_type].model_validate(body.data).model_dump(mode="json")
    validate_references(content, body.entity_type, body.entity_key, data)
    row = conn.execute(
        "SELECT id, revision FROM directory_drafts WHERE entity_type = %s AND entity_key = %s FOR UPDATE",
        (body.entity_type, body.entity_key),
    ).fetchone()
    if (row and row[1] != body.revision) or (not row and body.revision != 0):
        raise HTTPException(409, "Черновик изменён другим сотрудником. Откройте его заново.")
    if row:
        conn.execute(
            "UPDATE directory_drafts SET data = %s, revision = revision + 1, author_id = %s, updated_at = now() WHERE id = %s",
            (Jsonb(data), actor_id, row[0]),
        )
        draft_id = row[0]
    else:
        draft_id = conn.execute(
            "INSERT INTO directory_drafts (entity_type, entity_key, data, base_revision, author_id) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            (body.entity_type, body.entity_key, Jsonb(data), body.base_revision, actor_id),
        ).fetchone()[0]
    audit.record(conn, actor_id, "directory.draft", body.entity_type, int(body.entity_key) if body.entity_key.isdigit() else None,
                 details={"draft_id": draft_id})
    return next(d for d in drafts(conn) if d["id"] == draft_id)


def draft_by_id(conn, draft_id):
    draft = next((d for d in drafts(conn) if d["id"] == draft_id), None)
    if not draft:
        raise HTTPException(404, "Черновик не найден")
    return draft


def write_entity(conn, kind, key, data):
    entity_id = int(key) if key.isdigit() else None
    table = TABLES[kind]
    fields = {k: v for k, v in data.items() if k not in ("skills", "areas", "positions", "prerequisites", "materials", "status")}
    if "status" in data:
        fields["status_id"] = conn.execute("SELECT id FROM statuses WHERE entity_type = %s AND code = %s",
                                          (kind, data["status"])).fetchone()[0]
    columns = list(fields)
    if entity_id is None:
        entity_id = conn.execute(
            f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))}) RETURNING id",
            list(fields.values()),
        ).fetchone()[0]
    else:
        conn.execute(f"UPDATE {table} SET " + ", ".join(f"{field} = %s" for field in columns) + " WHERE id = %s",
                     list(fields.values()) + [entity_id])
    if kind == "direction":
        conn.execute("DELETE FROM direction_skill WHERE direction_id = %s", (entity_id,))
        conn.execute("DELETE FROM direction_interest_area WHERE direction_id = %s", (entity_id,))
        for skill in data["skills"]:
            conn.execute("INSERT INTO direction_skill VALUES (%s, %s)", (entity_id, skill))
        for area in data["areas"]:
            conn.execute("INSERT INTO direction_interest_area VALUES (%s, %s)", (entity_id, area))
        for position in data["positions"]:
            position_id = conn.execute(
                "INSERT INTO positions (direction_id, code, title) VALUES (%s, %s, %s) "
                "ON CONFLICT (direction_id, code) DO UPDATE SET title = EXCLUDED.title RETURNING id",
                (entity_id, position["code"], position["title"]),
            ).fetchone()[0]
            conn.execute("DELETE FROM skill_requirements WHERE position_id = %s", (position_id,))
            for requirement in position["requirements"]:
                conn.execute("INSERT INTO skill_requirements (position_id, skill_id, required_level, mandatory) VALUES (%s, %s, %s, %s)",
                             (position_id, requirement["skill_id"], requirement["required_level"], requirement["mandatory"]))
    elif kind == "skill":
        conn.execute("DELETE FROM skill_prerequisite WHERE skill_id = %s", (entity_id,))
        conn.execute("DELETE FROM skill_material WHERE skill_id = %s", (entity_id,))
        for pre in data["prerequisites"]:
            conn.execute("INSERT INTO skill_prerequisite VALUES (%s, %s)", (entity_id, pre))
        for material in data["materials"]:
            conn.execute("INSERT INTO skill_material VALUES (%s, %s)", (entity_id, material))
    elif kind == "material":
        conn.execute("DELETE FROM skill_material WHERE material_id = %s", (entity_id,))
        for skill in data["skills"]:
            conn.execute("INSERT INTO skill_material VALUES (%s, %s)", (skill, entity_id))
    return entity_id


def publish(conn, draft_id, body, actor_id):
    lock(conn, actor_id)
    draft = draft_by_id(conn, draft_id)
    content = catalogue(conn)
    if draft["revision"] != body.revision or draft["base_revision"] != fingerprint(content):
        raise HTTPException(409, "Черновик или справочник изменился. Откройте актуальные данные.")
    kind, key, data = draft["entity_type"], draft["entity_key"], draft["data"]
    validate_references(content, kind, key, data)
    affected = impacted(content, kind, key, data)
    if set(body.direction_ids) != {d["id"] for d in affected}:
        raise HTTPException(409, "Подтвердите обновлённый список затронутых направлений")
    entity_id = write_entity(conn, kind, key, data)
    for direction in affected:
        conn.execute("UPDATE directions SET version = version + 1 WHERE id = %s", (direction["id"],))
    ids = [d["id"] for d in affected]
    if kind == "direction" and not key.isdigit():
        ids.append(entity_id)
    for direction_id in ids:
        conn.execute(
            "INSERT INTO direction_versions (direction_id, version, content, published_by) "
            "SELECT id, version, directory_snapshot(id), %s FROM directions WHERE id = %s",
            (actor_id, direction_id),
        )
    conn.execute("DELETE FROM directory_drafts WHERE id = %s", (draft_id,))
    audit.record(conn, actor_id, "directory.publish", kind, entity_id, details={"direction_ids": ids})
    return {"id": entity_id, "direction_ids": ids}
