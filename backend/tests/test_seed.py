import psycopg
import pytest

from app.migrate import apply_migrations

from .conftest import requires_db

pytestmark = requires_db


@pytest.fixture(scope="module")
def conn():
    from .conftest import TEST_DATABASE_URL, _reset_schema

    _reset_schema(TEST_DATABASE_URL)
    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as c:
        apply_migrations(c)
        yield c


def rows(conn, sql):
    return conn.execute(sql).fetchall()


def test_directions_published_with_attributes(conn):
    dirs = rows(conn, """
        SELECT d.code, d.entry_threshold, d.demand, d.version, s.code, d.description, d.typical_tasks
        FROM directions d JOIN statuses s ON s.id = d.status_id
    """)
    assert len(dirs) >= 5
    for code, entry, demand, version, status, desc, tasks in dirs:
        assert status == "published" and version == 2, code
        assert 1 <= entry <= 3 and 1 <= demand <= 3, code
        assert desc and tasks, code


def test_interest_areas_linked(conn):
    assert rows(conn, "SELECT count(*) FROM interest_areas")[0][0] >= 8
    assert rows(conn, """
        SELECT a.title FROM interest_areas a
        LEFT JOIN direction_interest_area l ON l.interest_area_id = a.id WHERE l.direction_id IS NULL
    """) == []
    poor = rows(conn, """
        SELECT d.code FROM directions d LEFT JOIN direction_interest_area l ON l.direction_id = d.id
        GROUP BY d.code HAVING count(l.interest_area_id) < 2
    """)
    assert poor == []


def test_skills_have_sections_and_directions(conn):
    skills = rows(conn, "SELECT code, section, weight, hours_per_level, description FROM skills")
    assert len(skills) >= 40
    assert {s[1] for s in skills} == {"Основы", "Языки и технологии", "Инструменты", "Практики"}
    assert [s[0] for s in skills if not s[4].strip()] == []
    assert rows(conn, """
        SELECT s.code FROM skills s LEFT JOIN direction_skill ds ON ds.skill_id = s.id WHERE ds.direction_id IS NULL
    """) == []
    small = rows(conn, "SELECT direction_id FROM direction_skill GROUP BY direction_id HAVING count(*) < 18")
    assert small == []  # расширение справочника, 9.20
    # Юниорская карта навыков не пустая и не перегруженная: 10-16 тем с уровнем > 0.
    sizes = rows(conn, """
        SELECT d.code, count(*) FROM skill_requirements r
        JOIN positions p ON p.id = r.position_id AND p.code = 'junior'
        JOIN directions d ON d.id = p.direction_id WHERE r.required_level > 0 GROUP BY d.code
    """)
    assert len(sizes) == 8 and all(10 <= n <= 16 for _, n in sizes), sizes


def test_every_direction_has_all_three_positions(conn):
    codes = rows(conn, """
        SELECT d.code, array_agg(p.code ORDER BY p.code) FROM directions d
        JOIN positions p ON p.direction_id = d.id GROUP BY d.code
    """)
    assert len(codes) == rows(conn, "SELECT count(*) FROM directions")[0][0]
    assert all(c[1] == ["junior", "middle", "senior"] for c in codes)


def test_requirements_cover_direction_skills_exactly(conn):
    # Каждая пара (позиция, навык направления) имеет требование, и нет требований к навыкам вне направления.
    missing = rows(conn, """
        SELECT p.id, ds.skill_id FROM positions p JOIN direction_skill ds ON ds.direction_id = p.direction_id
        EXCEPT SELECT position_id, skill_id FROM skill_requirements
    """)
    extra = rows(conn, """
        SELECT position_id, skill_id FROM skill_requirements
        EXCEPT SELECT p.id, ds.skill_id FROM positions p JOIN direction_skill ds ON ds.direction_id = p.direction_id
    """)
    assert missing == [] and extra == []


def test_middle_not_lower_than_junior_and_mandatory_rules(conn):
    lower = rows(conn, """
        SELECT j.skill_id FROM skill_requirements j
        JOIN positions pj ON pj.id = j.position_id AND pj.code = 'junior'
        JOIN positions pm ON pm.direction_id = pj.direction_id AND pm.code = 'middle'
        JOIN skill_requirements m ON m.position_id = pm.id AND m.skill_id = j.skill_id
        WHERE m.required_level < j.required_level
    """)
    assert lower == []
    assert rows(conn, "SELECT id FROM skill_requirements WHERE mandatory AND required_level = 0") == []
    without_mandatory = rows(conn, """
        SELECT p.id FROM positions p LEFT JOIN skill_requirements r ON r.position_id = p.id AND r.mandatory
        GROUP BY p.id HAVING count(r.id) = 0
    """)
    assert without_mandatory == []
    # Правило F3 видно на данных: у джунов есть навыки с требуемым уровнем 0.
    assert rows(conn, """
        SELECT count(*) FROM skill_requirements r JOIN positions p ON p.id = r.position_id
        WHERE p.code = 'junior' AND r.required_level = 0
    """)[0][0] > 0


def test_prerequisites_acyclic(conn):
    edges = rows(conn, "SELECT skill_id, prerequisite_id FROM skill_prerequisite")
    assert edges
    graph = {}
    for skill, pre in edges:
        graph.setdefault(skill, []).append(pre)
    state = {}

    def visit(node):
        if state.get(node) == "done":
            return
        assert state.get(node) != "active", "цикл через навык %s" % node
        state[node] = "active"
        for nxt in graph.get(node, []):
            visit(nxt)
        state[node] = "done"

    for node in list(graph):
        visit(node)


def test_materials_published_and_linked(conn):
    assert rows(conn, """
        SELECT s.code FROM skills s WHERE NOT EXISTS (
            SELECT 1 FROM skill_material sm JOIN materials m ON m.id = sm.material_id
            JOIN statuses st ON st.id = m.status_id
            WHERE sm.skill_id = s.id AND st.code = 'published')
    """) == []
    assert rows(conn, """
        SELECT m.id FROM materials m LEFT JOIN skill_material sm ON sm.material_id = m.id WHERE sm.skill_id IS NULL
    """) == []
    types = {r[0] for r in rows(conn, "SELECT DISTINCT type FROM materials")}
    assert types == {"article", "course", "video", "documentation"}
    assert rows(conn, "SELECT url FROM materials WHERE url NOT LIKE 'https://%'") == []
