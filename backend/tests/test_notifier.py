import logging
from datetime import date, timedelta

import psycopg
import pytest
from psycopg_pool import ConnectionPool

from app.migrate import apply_migrations
from app.services.notifier import Account, EmailNotifier, Notifier
from app.services.reminders import SUBJECT, WEEKLY_KIND, ReminderService, compose_reminder

from .conftest import requires_db

TODAY = date(2026, 12, 9)


# --- Модульные: текст напоминания и сбой журнала (без БД) ---

def test_compose_progress_next_step_and_target():
    steps = [("HTML", TODAY - timedelta(days=3), True), ("CSS", TODAY + timedelta(days=4), False), ("JS", None, False)]
    text = compose_reminder("Катя", steps, date(2027, 3, 1), TODAY)
    assert text.startswith("Здравствуйте, Катя!")
    assert "выполнено 1 из 3 шагов" in text
    assert "Следующий шаг: CSS (срок - 13.12.2026)." in text
    assert "Дата цели: 01.03.2027." in text
    assert "отстаёте" not in text
    assert "Отключить напоминания можно в профиле." in text


def test_compose_lag_more_than_two_weeks():
    late = [("CSS", TODAY - timedelta(days=15), False)]
    assert "отстаёте от плана больше чем на 2 недели" in compose_reminder("К", late, None, TODAY)
    exactly = [("CSS", TODAY - timedelta(days=14), False)]
    assert "отстаёте" not in compose_reminder("К", exactly, None, TODAY)


def test_compose_without_name_due_and_target():
    text = compose_reminder("", [("SQL", None, False)], None, TODAY)
    assert text.startswith("Здравствуйте!")
    assert "Следующий шаг: SQL." in text
    assert "Дата цели" not in text


class BrokenPool:
    def connection(self, timeout=None):
        raise psycopg.OperationalError("connection to secret@host failed")


def test_send_db_failure_returns_false_and_hides_details(caplog):
    with caplog.at_level(logging.ERROR, logger="skillpath.notifier"):
        ok = EmailNotifier(BrokenPool()).send(Account(5, "kate@example.com", "К"), "Тема", "Секретный текст", "test")
    assert ok is False
    assert "account_id=5 kind=test error=OperationalError" in caplog.text
    assert "kate@example.com" not in caplog.text and "Секретный" not in caplog.text and "secret@host" not in caplog.text


class RecordingNotifier(Notifier):
    def __init__(self, fail_for=()):
        self.sent = []
        self.fail_for = set(fail_for)

    def send(self, to, subject, text, kind):
        if to.email in self.fail_for:
            raise RuntimeError("smtp down")
        self.sent.append((to, subject, text, kind))
        return True


# --- С базой данных ---

def _status(conn, entity, code):
    return conn.execute("SELECT id FROM statuses WHERE entity_type = %s AND code = %s", (entity, code)).fetchone()[0]


def _one(conn, sql, params=()):
    return conn.execute(sql, params).fetchone()[0]


@pytest.fixture
def conn(db_url):
    with psycopg.connect(db_url, autocommit=True) as c:
        apply_migrations(c)
        yield c


@pytest.fixture
def pool(conn, db_url):
    p = ConnectionPool(db_url, min_size=1, max_size=2, open=True)
    yield p
    p.close()


@pytest.fixture
def make_user(conn):
    direction = _one(conn, "INSERT INTO directions (code, title, entry_threshold, demand, status_id) VALUES ('t-fe', 'Тест', 2, 3, %s) RETURNING id",
                     (_status(conn, "direction", "published"),))
    position = _one(conn, "INSERT INTO positions (direction_id, code, title) VALUES (%s, 'junior', 'Джун') RETURNING id", (direction,))
    skills = [
        _one(conn, "INSERT INTO skills (code, title, section, weight, hours_per_level) VALUES (%s, %s, 'Основы', 1, 10) RETURNING id", (code, title))
        for code, title in (("t-html", "HTML"), ("t-css", "CSS"))
    ]

    def make(email, reminders_on=True, account_status="active", plan_status="active", done=(True, False), due_days=(-7, 3)):
        account = _one(conn, "INSERT INTO accounts (email, name, password_hash, status_id, reminders_on) VALUES (%s, 'Катя', 'h', %s, %s) RETURNING id",
                       (email, _status(conn, "account", account_status), reminders_on))
        if plan_status is None:
            return account
        assessment = _one(conn, "INSERT INTO skill_assessments (account_id, direction_id, position_id, directory_version, status_id) VALUES (%s, %s, %s, 1, %s) RETURNING id",
                          (account, direction, position, _status(conn, "assessment", "completed")))
        plan = _one(conn, "INSERT INTO career_plans (account_id, assessment_id, position_id, pace, target_date, status_id) VALUES (%s, %s, %s, 10, %s, %s) RETURNING id",
                    (account, assessment, position, TODAY + timedelta(days=60), _status(conn, "plan", plan_status)))
        for i, (skill, is_done, days) in enumerate(zip(skills, done, due_days), start=1):
            conn.execute("INSERT INTO plan_steps (plan_id, skill_id, step_order, labor_hours, target_level, done, due_date) VALUES (%s, %s, %s, 10, 1, %s, %s)",
                         (plan, skill, i, is_done, TODAY + timedelta(days=days)))
        return account

    return make


@requires_db
def test_send_writes_outbox_and_log(pool, conn, make_user, caplog):
    account = make_user("a@x.ru", plan_status=None)
    with caplog.at_level(logging.INFO, logger="skillpath.notifier"):
        assert EmailNotifier(pool).send(Account(account, "a@x.ru", "Катя"), "Тема", "Текст письма", "test") is True
    row = conn.execute("SELECT id, account_id, to_email, subject, body, kind FROM email_outbox").fetchone()
    assert row[1:] == (account, "a@x.ru", "Тема", "Текст письма", "test")
    assert "id=%d account_id=%d kind=test subject='Тема'" % (row[0], account) in caplog.text
    assert "a@x.ru" not in caplog.text and "Текст письма" not in caplog.text


@requires_db
def test_send_constraint_error_returns_false(pool, conn):
    assert EmailNotifier(pool).send(Account(999999, "a@x.ru"), "Тема", "Текст", "test") is False
    assert conn.execute("SELECT count(*) FROM email_outbox").fetchone()[0] == 0


@requires_db
def test_weekly_reminders_only_to_eligible_accounts(pool, make_user):
    make_user("ok@x.ru")
    make_user("off@x.ru", reminders_on=False)
    make_user("blocked@x.ru", account_status="blocked")
    make_user("archived@x.ru", plan_status="archived")
    make_user("completed@x.ru", plan_status="completed")
    make_user("noplan@x.ru", plan_status=None)
    make_user("alldone@x.ru", done=(True, True))
    notifier = RecordingNotifier()
    result = ReminderService(pool).send_weekly_reminders(notifier, TODAY)
    assert [s[0].email for s in notifier.sent] == ["ok@x.ru"]
    assert (result.sent, result.skipped, result.failed) == (1, 1, 0)
    to, subject, text, kind = notifier.sent[0]
    assert (to.name, subject, kind) == ("Катя", SUBJECT, WEEKLY_KIND)
    assert "выполнено 1 из 2 шагов" in text and "Следующий шаг: CSS (срок - 12.12.2026)." in text


@requires_db
def test_weekly_reminders_not_repeated_within_seven_days(pool, conn, make_user):
    make_user("a@x.ru")
    late = make_user("b@x.ru", due_days=(-30, -20))
    service = ReminderService(pool)
    first = service.send_weekly_reminders(EmailNotifier(pool), TODAY)
    assert (first.sent, first.skipped) == (2, 0)
    body = conn.execute("SELECT body FROM email_outbox WHERE account_id = %s", (late,)).fetchone()[0]
    assert "отстаёте от плана" in body
    again = service.send_weekly_reminders(EmailNotifier(pool), TODAY)
    assert (again.sent, again.skipped) == (0, 2)
    conn.execute("UPDATE email_outbox SET created_at = now() - interval '7 days' WHERE account_id = %s", (late,))
    third = service.send_weekly_reminders(EmailNotifier(pool), TODAY)
    assert (third.sent, third.skipped) == (1, 1)
    assert conn.execute("SELECT count(*) FROM email_outbox WHERE kind = %s", (WEEKLY_KIND,)).fetchone()[0] == 3


@requires_db
def test_weekly_reminders_continue_after_failure(pool, make_user):
    make_user("a@x.ru")
    make_user("b@x.ru")
    make_user("c@x.ru")
    notifier = RecordingNotifier(fail_for={"b@x.ru"})
    result = ReminderService(pool).send_weekly_reminders(notifier, TODAY)
    assert [s[0].email for s in notifier.sent] == ["a@x.ru", "c@x.ru"]
    assert (result.sent, result.skipped, result.failed) == (2, 0, 1)


@requires_db
def test_weekly_job(client, conn, make_user, monkeypatch):
    from unittest.mock import Mock

    path = "/api/jobs/weekly-reminders"
    secret = "x" * 40
    headers = {"Authorization": "Bearer " + secret}
    monkeypatch.setenv("REMINDER_JOB_SECRET", secret)
    assert client.post(path).status_code == 403
    assert client.post(path, headers=headers).status_code == 503
    sender = Mock()
    sender.send.side_effect = [None, "accepted-id", "next-week"]
    monkeypatch.setattr(client.app.state, "auth_mailer", sender)
    uid = make_user("demo@example.com")
    make_user("unverified@example.com")
    conn.execute("UPDATE accounts SET email_verified_at = now() WHERE id = %s", (uid,))
    def run():
        return client.post(path, headers=headers).json()

    assert run()["failed"] == 1
    assert run()["sent"] == 1
    assert run()["skipped"] == 1
    conn.execute("UPDATE email_outbox SET created_at = now() - interval '6 days'")
    assert run()["sent"] == 0
    conn.execute("UPDATE email_outbox SET created_at = now() - interval '7 days'")
    assert run()["sent"] == 1
    assert [call.args[0] for call in sender.send.call_args_list] == ["demo@example.com"] * 3
