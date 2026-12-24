"""Учебные занятия по дням с сохранением выполненной работы."""

from datetime import timedelta

from .curriculum import JAVASCRIPT, topics


def topic_work(step, minutes, credited=0):
    titles = topics(step[2], step[5], step[6])
    if not titles:
        return []
    # Считаем длительность по исходному объёму, затем пропускаем уже выполненные минуты.
    total = minutes + credited
    work = []
    for index, title in enumerate(titles):
        duration = (index + 1) * total // len(titles) - index * total // len(titles)
        taken = min(credited, duration)
        credited -= taken
        if duration > taken:
            work.append((step[0], title, duration - taken, False, None))
    return work


def upgrade_topics(conn, plan_id, pace, steps, start):
    changed = False
    for step in steps:
        if step[11] or not topics(step[2], step[5], step[6]):
            continue
        generic = [label + ": " + step[3] for label in ("Изучить материалы", "Практика", "Проверить результат")]
        if step[2] == "javascript":
            generic += [title for _, title, _ in JAVASCRIPT]
        pending = conn.execute(
            "SELECT COALESCE(sum(minutes),0)::int FROM daily_tasks WHERE step_id=%s AND NOT done AND title=ANY(%s)",
            (step[0], generic),
        ).fetchone()[0]
        if not pending:
            continue
        credited = conn.execute(
            "SELECT COALESCE(sum(minutes),0)::int FROM daily_tasks WHERE step_id=%s AND done AND title=ANY(%s)",
            (step[0], generic),
        ).fetchone()[0]
        conn.execute("DELETE FROM daily_tasks WHERE step_id=%s AND NOT done AND title=ANY(%s)", (step[0], generic))
        distribute(conn, topic_work(step, pending, credited), pace, start)
        changed = True
    if changed:
        reschedule(conn, plan_id, pace, start)


def distribute(conn, work, pace, start, reserved=None):
    reserved = reserved or {}
    day = 0
    used = 0
    for step_id, title, minutes, done, done_at in work:
        while minutes:
            # Берём разницу накопленных минут. Так при делении 600 минут на 7 дней не теряется остаток.
            budget = (day + 1) * pace * 60 // 7 - day * pace * 60 // 7
            available = max(0, budget - reserved.get(start + timedelta(days=day), 0) - used)
            if not available:
                day += 1
                used = 0
                continue
            duration = min(minutes, available)
            conn.execute(
                "INSERT INTO daily_tasks (step_id, title, minutes, scheduled_on, done, done_at) VALUES (%s,%s,%s,%s,%s,%s)",
                (step_id, title, duration, start + timedelta(days=day), done, done_at),
            )
            minutes -= duration
            used += duration


def ensure(conn, plan_id, pace, steps, start):
    # Одна транзакция и блокировка плана защищают первый запуск старых планов от дублей.
    version = conn.execute("SELECT daily_curriculum_version FROM career_plans WHERE id = %s FOR UPDATE", (plan_id,)).fetchone()[0]
    if conn.execute(
        "SELECT 1 FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id WHERE s.plan_id=%s LIMIT 1", (plan_id,)
    ).fetchone():
        if version < 2:
            upgrade_topics(conn, plan_id, pace, steps, start)
            conn.execute("UPDATE career_plans SET daily_curriculum_version=2 WHERE id=%s", (plan_id,))
        return
    work = []
    for step in steps:
        minutes = step[7] * 60
        concrete = topic_work(step, minutes)
        if concrete and not step[11]:
            work.extend(concrete)
            continue
        study = minutes * 2 // 5
        practice = minutes * 2 // 5
        for label, duration in (("Изучить материалы", study), ("Практика", practice),
                                ("Проверить результат", minutes - study - practice)):
            title = label + ": " + step[3]
            if step[11]:
                completed_on = step[12].date() if step[12] else start
                conn.execute(
                    "INSERT INTO daily_tasks (step_id,title,minutes,scheduled_on,done,done_at) VALUES (%s,%s,%s,%s,true,%s)",
                    (step[0], title, duration, completed_on, step[12]),
                )
            else:
                work.append((step[0], title, duration, False, None))
    distribute(conn, work, pace, start)
    conn.execute("UPDATE career_plans SET daily_curriculum_version=2 WHERE id=%s", (plan_id,))


def rows(conn, plan_id):
    return conn.execute(
        """SELECT t.id, t.step_id, t.title, t.minutes, t.scheduled_on, t.done, t.done_at
           FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id
           WHERE s.plan_id=%s ORDER BY t.scheduled_on, s.step_order, t.id""", (plan_id,)
    ).fetchall()


def reschedule(conn, plan_id, pace, start):
    reserved = dict(conn.execute(
        """SELECT scheduled_on, sum(minutes)::int FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id
           WHERE s.plan_id=%s AND t.done GROUP BY scheduled_on""", (plan_id,)
    ).fetchall())
    work = conn.execute(
        """SELECT t.step_id, t.title, sum(t.minutes)::int, false, NULL::timestamptz
           FROM daily_tasks t JOIN plan_steps s ON s.id=t.step_id
           WHERE s.plan_id=%s AND NOT t.done GROUP BY t.step_id, t.title, s.step_order
           ORDER BY s.step_order, min(t.id)""", (plan_id,)
    ).fetchall()
    conn.execute("DELETE FROM daily_tasks WHERE NOT done AND step_id IN (SELECT id FROM plan_steps WHERE plan_id=%s)", (plan_id,))
    distribute(conn, work, pace, start, reserved)
