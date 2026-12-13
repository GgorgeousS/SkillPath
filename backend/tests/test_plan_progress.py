from datetime import date, timedelta

import pytest

from app.services.plan_builder import (
    InvalidOrder, InvalidPace, NothingToRecalculate, PlanBuilder, SavedStep, due_dates, forecast_date, is_lagging,
    lag_days,
)
from app.services.reminders import compose_reminder
from app.services.skill_map import merge_levels

from .test_plan_builder import TODAY, skill


def test_due_dates_cumulative():
    assert due_dates([20, 10, 5], 10, TODAY) == [TODAY + timedelta(days=d) for d in (14, 21, 25)]


def test_forecast_from_remaining_hours():
    assert forecast_date(105, 10, TODAY) == TODAY + timedelta(days=74)
    assert forecast_date(0, 10, TODAY) is None


@pytest.mark.parametrize("days_ago, lag, lagging", [(14, 14, False), (15, 15, True), (0, 0, False), (-3, 0, False)])
def test_lag_boundary_two_weeks(days_ago, lag, lagging):
    dues = [TODAY - timedelta(days=days_ago), TODAY + timedelta(days=30), None]
    assert lag_days(dues, TODAY) == lag and is_lagging(dues, TODAY) is lagging


def test_lag_without_dates():
    assert lag_days([], TODAY) == 0 and lag_days([None], TODAY) == 0 and not is_lagging([], TODAY)


def test_reminder_uses_same_lag_rule():
    def text(days_ago):
        return compose_reminder("Катя", [("JavaScript", TODAY - timedelta(days=days_ago), False)], None, TODAY)
    assert "отстаёте" not in text(14) and "отстаёте" in text(15)


def test_current_level_is_max_of_assessment_and_steps():
    assert merge_levels({1: 2, 2: 0, 3: 3}, {2: 1, 3: 2, 4: 2}) == {1: 2, 2: 1, 3: 3, 4: 2}


# Сохранённый план: a (выполнен), o1 (необязательный, ждёт a), b, o2 (необязательный); m (обязательный) ждёт o2.
def saved_plan(done=("a",)):
    a, o1, b, o2, m = skill(1, "a"), skill(2, "o1", pre=[1]), skill(3, "b"), skill(4, "o2"), skill(5, "m", pre=[4])
    old = TODAY - timedelta(days=30)
    rows = [(a, 20, False), (o1, 10, True), (b, 10, False), (o2, 5, True), (m, 15, False)]
    return [SavedStep(i, s, 1, h, opt, s.code in done, old) for i, (s, h, opt) in enumerate(rows, start=1)]


def view(steps):
    return [(s.skill.code, s.done, (s.due_date - TODAY).days) for s in steps]


def test_recalculate_pace_from_today_done_steps_untouched():
    new = PlanBuilder().recalculate(saved_plan(), 20, TODAY)
    # 10 + 10 + 5 + 15 ч при 20 ч/нед: 4, 7, 9, 14 дней; выполненный шаг и его срок не меняются
    assert view(new) == [("a", True, -30), ("o1", False, 4), ("b", False, 7), ("o2", False, 9), ("m", False, 14)]


def test_recalculate_order_keeps_done_step_in_place():
    steps = saved_plan(done=("b",))
    new = PlanBuilder().recalculate(steps, 10, TODAY, ["a", "o2", "o1", "m"])
    assert [s.skill.code for s in new] == ["a", "o2", "b", "o1", "m"]
    assert new[2].done and (new[2].due_date - TODAY).days == -30


def test_recalculate_without_changes_reschedules_from_today():
    new = PlanBuilder().recalculate(saved_plan(), 10, TODAY)
    assert [(s.due_date - TODAY).days for s in new if not s.done] == [7, 14, 18, 28]


def test_recalculate_optional_after_mandatory_allowed():
    new = PlanBuilder().recalculate(saved_plan(), 10, TODAY, ["b", "o1", "o2", "m"])
    assert [s.skill.code for s in new] == ["a", "b", "o1", "o2", "m"]


@pytest.mark.parametrize("order, reason", [
    (["o1", "m", "o2", "b"], "mandatory_moved"),
    (["o1", "b", "m", "o2"], "dependent"),
    (["a", "o1", "b", "o2", "m"], "steps_changed"),  # выполненный шаг двигать нельзя
    (["o1", "b", "o2"], "steps_changed"),
])
def test_recalculate_invalid_order(order, reason):
    with pytest.raises(InvalidOrder) as e:
        PlanBuilder().recalculate(saved_plan(), 10, TODAY, order)
    assert e.value.reason == reason


def test_recalculate_invalid_pace_and_nothing_left():
    with pytest.raises(InvalidPace):
        PlanBuilder().recalculate(saved_plan(), 41, TODAY)
    with pytest.raises(NothingToRecalculate):
        PlanBuilder().recalculate(saved_plan(done=("a", "o1", "b", "o2", "m")), 10, TODAY)
