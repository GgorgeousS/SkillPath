from app.services.directory import build_directory


def sample_rows():
    # Направление 1 опубликовано (навыки 10, 11), навык 12 - только в неопубликованном направлении 2.
    return {
        "directions": [(1, "fe", "Frontend", "Описание", "Задача 1\nЗадача 2\n", 1, 3, 2)],
        "direction_skills": [(1, 10), (1, 11), (2, 12)],
        "skills": [
            (10, "html", "HTML", "Основы", 2, 15, "Разметка"),
            (11, "css", "CSS", "Основы", 2, 20, "Стили"),
            (12, "go", "Go", "Языки", 3, 40, ""),
        ],
        "positions": [(100, 1, "junior", "Джун"), (101, 1, "middle", "Мидл"), (102, 2, "junior", "Джун")],
        "requirements": [
            (100, 10, 2, True), (100, 11, 0, False), (101, 10, 3, True), (101, 11, 2, True), (102, 12, 1, True),
        ],
        "prerequisites": [(11, 10), (11, 12)],
        "areas": [(5, "Веб", "Сайты"), (6, "Системы", "")],
        "direction_areas": [(1, 5), (2, 6)],
        "materials": [(50, "MDN HTML", "documentation", "https://a", 1, None, None),
                      (51, "CSS курс", "course", "https://b", 2, "Русский", 120)],
        "skill_materials": [(10, 50), (11, 51), (11, 52), (12, 51)],
    }


def test_direction_fields_and_positions():
    data = build_directory(sample_rows())
    assert len(data["directions"]) == 1
    d = data["directions"][0]
    assert d["code"] == "fe" and d["version"] == 2 and d["entry_threshold"] == 1 and d["demand"] == 3
    assert d["typical_tasks"] == ["Задача 1", "Задача 2"]
    assert d["skills"] == ["html", "css"]
    assert [p["code"] for p in d["positions"]] == ["junior", "middle"]
    assert d["positions"][0]["requirements"] == {
        "html": {"required_level": 2, "mandatory": True},
        "css": {"required_level": 0, "mandatory": False},
    }
    assert d["interest_areas"] == [5]


def test_skills_ordered_by_junior_importance():
    rows = sample_rows()
    # css обязателен для джуна, html - нет: css идёт первым, хотя его id больше.
    rows["requirements"] = [(100, 10, 1, False), (100, 11, 1, True), (101, 10, 2, True), (101, 11, 2, True)]
    assert build_directory(rows)["directions"][0]["skills"] == ["css", "html"]
    rows["requirements"] = [(100, 10, 1, False), (100, 11, 2, False)]
    assert build_directory(rows)["directions"][0]["skills"] == ["css", "html"]


def test_prerequisites_only_inside_direction():
    d = build_directory(sample_rows())["directions"][0]
    assert d["prerequisites"] == [["css", "html"]]


def test_skills_and_materials_only_from_published():
    data = build_directory(sample_rows())
    assert set(data["skills"]) == {"html", "css"}
    assert data["skills"]["html"] == {
        "code": "html", "title": "HTML", "section": "Основы", "weight": 2.0,
        "hours_per_level": 15, "description": "Разметка", "materials": [50],
    }
    # Материал 52 не опубликован (нет в выборке materials), поэтому не отдаётся.
    assert data["skills"]["css"]["materials"] == [51]
    assert [m["id"] for m in data["materials"]] == [50, 51]


def test_interest_areas_list_published_directions_only():
    areas = build_directory(sample_rows())["interest_areas"]
    assert areas == [
        {"id": 5, "title": "Веб", "description": "Сайты", "directions": ["fe"]},
        {"id": 6, "title": "Системы", "description": "", "directions": []},
    ]


def test_empty_directory():
    rows = {k: [] for k in sample_rows()}
    assert build_directory(rows) == {"directions": [], "skills": {}, "materials": [], "interest_areas": []}
