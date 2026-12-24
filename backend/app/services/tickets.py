from . import audit


class TicketNotFound(Exception):
    pass


class InvalidTicketTransition(Exception):
    pass


def list_tickets(conn, *, before, limit, account_id=None, status=None, unread_only=False):
    rows = conn.execute(
        """
        SELECT f.id, f.subject, f.message, s.code, f.answer, f.answered_at, f.created_at, f.name, f.email,
               f.answered_at IS NOT NULL AND f.answer_read_at IS NULL, faq.id, faq.question, faq.answer
        FROM feedback f JOIN statuses s ON s.id = f.status_id
        LEFT JOIN faq_entries faq ON faq.ticket_id = f.id AND %(owner)s::bigint IS NULL
        WHERE f.id < COALESCE(%(before)s, 9223372036854775807)
          AND (%(owner)s::bigint IS NULL OR f.account_id = %(owner)s)
          AND (%(status)s::text IS NULL OR s.code = %(status)s)
          AND (NOT %(unread_only)s OR (f.answered_at IS NOT NULL AND f.answer_read_at IS NULL))
        ORDER BY f.id DESC LIMIT %(limit)s
        """,
        {"before": before, "limit": limit, "owner": account_id, "status": status, "unread_only": unread_only},
    ).fetchall()
    result = []
    for row in rows:
        (ticket_id, subject, message, code, answer, answered_at, created_at, name, email,
         unread_reply, faq_id, faq_question, faq_answer) = row
        item = dict(id=ticket_id, subject=subject, message=message, status=code,
                    answer=answer, answered_at=answered_at, created_at=created_at)
        if account_id is None:
            item.update(name=name, email=email, faq_id=faq_id, faq_question=faq_question, faq_answer=faq_answer)
        else:
            item["unread_reply"] = unread_reply
        result.append(item)
    return result


def unread_reply_count(conn, account_id):
    return conn.execute(
        "SELECT count(*) FROM feedback WHERE account_id = %s AND answered_at IS NOT NULL AND answer_read_at IS NULL",
        (account_id,),
    ).fetchone()[0]


def mark_reply_read(conn, account_id, ticket_id):
    row = conn.execute(
        """
        UPDATE feedback SET answer_read_at = COALESCE(answer_read_at, now())
        WHERE account_id = %s AND id = %s AND answered_at IS NOT NULL
        RETURNING id
        """,
        (account_id, ticket_id),
    ).fetchone()
    if not row:
        raise TicketNotFound()


def list_faq(conn):
    rows = conn.execute("SELECT id, question, answer FROM faq_entries ORDER BY id").fetchall()
    return [dict(id=entry_id, q=question, a=answer) for entry_id, question, answer in rows]


# Вопрос и ответ для публичного раздела хранятся отдельно от личной переписки.
def publish_faq(conn, ticket_id, actor_id, question, answer):
    ticket = conn.execute("SELECT answered_at FROM feedback WHERE id = %s FOR UPDATE", (ticket_id,)).fetchone()
    if not ticket:
        raise TicketNotFound()
    if ticket[0] is None:
        raise InvalidTicketTransition()
    changed = conn.execute(
        """
        INSERT INTO faq_entries (ticket_id, question, answer) VALUES (%s, %s, %s)
        ON CONFLICT (ticket_id) DO UPDATE SET question = EXCLUDED.question, answer = EXCLUDED.answer
        WHERE (faq_entries.question, faq_entries.answer) IS DISTINCT FROM (EXCLUDED.question, EXCLUDED.answer)
        RETURNING id
        """,
        (ticket_id, question, answer),
    ).fetchone()
    if changed:
        audit.record(conn, actor_id, "faq.publish", "faq", changed[0], details={"ticket_id": ticket_id})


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
