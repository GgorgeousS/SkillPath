from psycopg.types.json import Jsonb


# Отделяем автора действия от записи, которую он изменил.
def record(conn, actor_id, action, entity_type, entity_id=None, *, details=None):
    conn.execute(
        """
        INSERT INTO audit_log (actor_id, action, entity_type, entity_id, details)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (actor_id, action, entity_type, entity_id, Jsonb(details or {})),
    )


def list_events(conn, before, limit):
    rows = conn.execute(
        """
        SELECT id, actor_id, action, entity_type, entity_id, details, created_at
        FROM audit_log WHERE id < COALESCE(%s, 9223372036854775807)
        ORDER BY id DESC LIMIT %s
        """,
        (before, limit),
    ).fetchall()
    return [
        dict(id=r[0], actor_id=r[1], action=r[2], entity_type=r[3], entity_id=r[4], details=r[5], created_at=r[6])
        for r in rows
    ]
