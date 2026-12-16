from . import audit


class TicketNotFound(Exception):
    pass


class InvalidTicketTransition(Exception):
    pass


def list_tickets(conn, *, before, limit, account_id=None, status=None):
    rows = conn.execute(
        """
        SELECT f.id, f.subject, f.message, s.code, f.answer, f.answered_at, f.created_at, f.name, f.email
        FROM feedback f JOIN statuses s ON s.id = f.status_id
        WHERE f.id < COALESCE(%(before)s, 9223372036854775807)
          AND (%(owner)s::bigint IS NULL OR f.account_id = %(owner)s)
          AND (%(status)s::text IS NULL OR s.code = %(status)s)
        ORDER BY f.id DESC LIMIT %(limit)s
        """,
        {"before": before, "limit": limit, "owner": account_id, "status": status},
    ).fetchall()
    result = []
    for ticket_id, subject, message, code, answer, answered_at, created_at, name, email in rows:
        item = dict(id=ticket_id, subject=subject, message=message, status=code,
                    answer=answer, answered_at=answered_at, created_at=created_at)
        if account_id is None:
            item.update(name=name, email=email)
        result.append(item)
    return result


def update_ticket(conn, ticket_id, actor_id, status, answer):
    row = conn.execute(
        """
        SELECT f.account_id, s.code, f.answer
        FROM feedback f JOIN statuses s ON s.id = f.status_id
        WHERE f.id = %s FOR UPDATE OF f
        """,
        (ticket_id,),
    ).fetchone()
    if not row:
        raise TicketNotFound()
    owner, before, previous_answer = row
    if status == before and (answer is None or answer == previous_answer):
        return
    if before == "new" and status == "in_progress" and answer is None:
        pass
    elif before == "in_progress" and status == "closed" and answer is not None:
        pass
    else:
        raise InvalidTicketTransition()

    conn.execute(
        """
        UPDATE feedback
        SET status_id = (SELECT id FROM statuses WHERE entity_type = 'ticket' AND code = %(status)s),
            answer = %(answer)s,
            answered_by = CASE WHEN %(answer)s::text IS NOT NULL THEN %(actor)s END,
            answered_at = CASE WHEN %(answer)s::text IS NOT NULL THEN now() END
        WHERE id = %(id)s
        """,
        {"id": ticket_id, "status": status, "answer": answer, "actor": actor_id},
    )
    if answer is not None:
        subject = f"SkillPath: ответ на обращение № {ticket_id}"
        message = ("Ответ доступен в личном кабинете SkillPath." if owner is not None else answer)
        conn.execute(
            """
            INSERT INTO email_outbox (account_id, to_email, subject, body, kind)
            SELECT f.account_id, COALESCE(a.email, f.email), %s, %s, 'ticket_reply'
            FROM feedback f LEFT JOIN accounts a ON a.id = f.account_id WHERE f.id = %s
            """,
            (subject, message, ticket_id),
        )
    audit.record(conn, actor_id, "ticket.reply" if answer is not None else "ticket.status",
                 "ticket", ticket_id, details={"before": before, "after": status})
