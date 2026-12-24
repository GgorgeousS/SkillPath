"""Чтение опубликованного справочника одной выдачей (GET /api/directory)."""

from typing import Any, Dict, List

PUBLISHED_DIRECTIONS = """
    SELECT d.id, d.code, d.title, d.description, d.typical_tasks, d.entry_threshold, d.demand, d.version
    FROM directions d JOIN statuses s ON s.id = d.status_id
    WHERE s.entity_type = 'direction' AND s.code = 'published'
    ORDER BY d.id
"""

QUERIES = {
    "direction_skills": "SELECT direction_id, skill_id FROM direction_skill ORDER BY direction_id, skill_id",
    "skills": "SELECT id, code, title, section, weight, hours_per_level, description FROM skills ORDER BY id",
    "positions": "SELECT id, direction_id, code, title FROM positions ORDER BY direction_id, id",
    "requirements": "SELECT position_id, skill_id, required_level, mandatory FROM skill_requirements",
    "prerequisites": "SELECT skill_id, prerequisite_id FROM skill_prerequisite ORDER BY skill_id, prerequisite_id",
    "areas": "SELECT id, title, description FROM interest_areas ORDER BY id",
    "direction_areas": "SELECT direction_id, interest_area_id FROM direction_interest_area",
    "materials": """
        SELECT m.id, m.title, m.type, m.url, m.difficulty, m.language, m.duration_minutes
        FROM materials m JOIN statuses s ON s.id = m.status_id
        WHERE s.entity_type = 'material' AND s.code = 'published'
        ORDER BY m.id
    """,
    "skill_materials": "SELECT skill_id, material_id FROM skill_material ORDER BY skill_id, material_id",
}


def fetch_rows(conn) -> Dict[str, List[tuple]]:
    rows = {"directions": conn.execute(PUBLISHED_DIRECTIONS).fetchall()}
    for name, sql in QUERIES.items():
        rows[name] = conn.execute(sql).fetchall()
    return rows


# Собираем связанные строки из разных таблиц в один ответ для клиента.
def build_directory(rows: Dict[str, List[tuple]]) -> Dict[str, Any]:
    """Собирает ответ: только опубликованные направления и материалы, навыки этих направлений,
    зависимости - только между навыками одного направления."""
    skill_code = {r[0]: r[1] for r in rows["skills"]}
    skills_of: Dict[int, List[int]] = {}
    for direction_id, skill_id in rows["direction_skills"]:
        skills_of.setdefault(direction_id, []).append(skill_id)
    prereqs_of: Dict[int, List[int]] = {}
    for skill_id, pre_id in rows["prerequisites"]:
        prereqs_of.setdefault(skill_id, []).append(pre_id)
    reqs_of: Dict[int, Dict[str, Dict[str, Any]]] = {}
    for position_id, skill_id, level, mandatory in rows["requirements"]:
        reqs_of.setdefault(position_id, {})[skill_code[skill_id]] = {"required_level": level, "mandatory": mandatory}
    positions_of: Dict[int, List[Dict[str, Any]]] = {}
    for position_id, direction_id, code, title in rows["positions"]:
        positions_of.setdefault(direction_id, []).append(
            {"code": code, "title": title, "requirements": reqs_of.get(position_id, {})}
        )
    areas_of: Dict[int, List[int]] = {}
    for direction_id, area_id in rows["direction_areas"]:
        areas_of.setdefault(direction_id, []).append(area_id)

    directions = []
    used_skills = set()
    direction_codes = {}
    for d_id, code, title, description, tasks, entry, demand, version in rows["directions"]:
        junior = next((p["requirements"] for p in positions_of.get(d_id, []) if p["code"] == "junior"), {})

        def importance(skill_id: int, junior=junior):
            r = junior.get(skill_code[skill_id], {"required_level": 0, "mandatory": False})
            return (not r["mandatory"], -r["required_level"], skill_id)

        # Порядок навыков: обязательные для джуна, затем по убыванию требуемого уровня.
        own = sorted(skills_of.get(d_id, []), key=importance)
        own_set = set(own)
        used_skills.update(own)
        direction_codes[d_id] = code
        directions.append({
            "code": code,
            "title": title,
            "description": description,
            "typical_tasks": [t for t in tasks.split("\n") if t.strip()],
            "entry_threshold": entry,
            "demand": demand,
            "version": version,
            "skills": [skill_code[s] for s in own],
            "prerequisites": [
                [skill_code[s], skill_code[p]] for s in own for p in prereqs_of.get(s, []) if p in own_set
            ],
            "positions": positions_of.get(d_id, []),
            "interest_areas": sorted(areas_of.get(d_id, [])),
        })

    materials = {
        mid: dict(id=mid, title=title, type=kind, url=url, difficulty=difficulty,
                  language=language, duration_minutes=duration)
        for mid, title, kind, url, difficulty, language, duration in rows["materials"]
    }
    materials_of: Dict[int, List[int]] = {}
    for skill_id, material_id in rows["skill_materials"]:
        if skill_id in used_skills and material_id in materials:
            materials_of.setdefault(skill_id, []).append(material_id)
    used_materials = {m for ids in materials_of.values() for m in ids}

    skills = {}
    for s_id, code, title, section, weight, hours, description in rows["skills"]:
        if s_id in used_skills:
            skills[code] = {
                "code": code,
                "title": title,
                "section": section,
                "weight": float(weight),
                "hours_per_level": hours,
                "description": description,
                "materials": materials_of.get(s_id, []),
            }

    areas = []
    for a_id, title, description in rows["areas"]:
        codes = [direction_codes[d] for d, ids in areas_of.items() if a_id in ids and d in direction_codes]
        areas.append({"id": a_id, "title": title, "description": description, "directions": sorted(codes)})

    return {
        "directions": directions,
        "skills": skills,
        "materials": [materials[m] for m in sorted(used_materials)],
        "interest_areas": areas,
    }


def load_directory(conn) -> Dict[str, Any]:
    return build_directory(fetch_rows(conn))
