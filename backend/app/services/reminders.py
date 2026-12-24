"""Еженедельные напоминания о карьерном плане (F5)."""

import logging
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Sequence, Tuple

from ..config import today as service_today
from .notifier import Account, Notifier
from .plan_builder import is_lagging

log = logging.getLogger("skillpath.notifier")

WEEKLY_KIND = "weekly_reminder"
REPEAT_DAYS = 7
SUBJECT = "SkillPath: еженедельное напоминание о плане"

# Последний активный план аккаунта; recent - напоминание уже было за REPEAT_DAYS дней.
CANDIDATES = """
    SELECT DISTINCT ON (a.id) a.id, a.email, a.name, p.id, p.target_date,
        EXISTS (
            SELECT 1 FROM email_outbox o
            WHERE o.account_id = a.id AND o.kind = %(kind)s
              AND (NOT %(live)s OR o.delivery_status IN ('accepted', 'sending'))
              AND (o.created_at AT TIME ZONE 'Asia/Krasnoyarsk')::date
                  > (now() AT TIME ZONE 'Asia/Krasnoyarsk')::date - %(days)s
        ) AS recent
    FROM accounts a
    JOIN statuses sa ON sa.id = a.status_id
    JOIN career_plans p ON p.account_id = a.id
    JOIN statuses sp ON sp.id = p.status_id
    WHERE a.reminders_on AND (NOT %(live)s OR a.email_verified_at IS NOT NULL)
      AND sa.entity_type = 'account' AND sa.code = 'active'
      AND sp.entity_type = 'plan' AND sp.code = 'active'
    ORDER BY a.id, p.created_at DESC, p.id DESC
"""

STEPS = """
    SELECT s.plan_id, k.title, s.due_date, s.done
    FROM plan_steps s JOIN skills k ON k.id = s.skill_id
    WHERE s.plan_id = ANY(%s)
    ORDER BY s.plan_id, s.step_order
"""

# (название навыка, срок, выполнен)
Step = Tuple[str, Optional[date], bool]


@dataclass
class ReminderResult:
    sent: int = 0
    skipped: int = 0
    failed: int = 0


def _fmt(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def compose_reminder(name: str, steps: Sequence[Step], target_date: Optional[date], today: date) -> str:
    done = sum(1 for s in steps if s[2])
    pending = [s for s in steps if not s[2]]
    lines = ["Здравствуйте, %s!" % name if name else "Здравствуйте!", ""]
    lines.append("Прогресс по карьерному плану: выполнено %d из %d шагов." % (done, len(steps)))
    if pending:
        title, due, _ = pending[0]
        lines.append("Следующий шаг: %s" % title + (" (срок - %s)." % _fmt(due) if due else "."))
    if target_date:
        lines.append("Дата цели: %s." % _fmt(target_date))
    if is_lagging([s[1] for s in pending], today):
        lines += ["", "Вы отстаёте от плана больше чем на 2 недели. Можно изменить темп в разделе «План»."]
    lines += ["", "Отключить напоминания можно в профиле."]
    return "\n".join(lines)


class ReminderService:
    def __init__(self, pool):
        self._pool = pool

    def send_weekly_reminders(self, notifier: Notifier, today: Optional[date] = None, *, live: bool = False) -> ReminderResult:
        today = today or service_today()
        result = ReminderResult()
        with self._pool.connection(timeout=5) as conn:
            rows = conn.execute(CANDIDATES, {"kind": WEEKLY_KIND, "days": REPEAT_DAYS, "live": live}).fetchall()
            steps: Dict[int, List[Step]] = {}
            for plan_id, title, due, done in conn.execute(STEPS, ([r[3] for r in rows],)):
                steps.setdefault(plan_id, []).append((title, due, done))

        for account_id, email, name, plan_id, target_date, recent in rows:
            plan_steps = steps.get(plan_id, [])
            # Не напоминаем о закрытом плане и пропускаем тех, для кого уже отмечена недавняя отправка.
            if recent or all(s[2] for s in plan_steps):
                result.skipped += 1
                continue
            text = compose_reminder(name, plan_steps, target_date, today)
            try:
                ok = notifier.send(Account(account_id, email, name), SUBJECT, text, WEEKLY_KIND)
            except Exception as e:
                log.error("Напоминание не отправлено: account_id=%s error=%s", account_id, type(e).__name__)
                ok = False
            if ok:
                result.sent += 1
            else:
                result.failed += 1
        log.info("Напоминания: отправлено %d, пропущено %d, ошибок %d", result.sent, result.skipped, result.failed)
        return result
