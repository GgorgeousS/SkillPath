from datetime import date
from decimal import Decimal

import pytest

from app.services.plan_builder import (
    DependencyCycle, Gap, InvalidOrder, InvalidPace, Material, NoGaps, PlanBuilder, Position, Skill, SkillAssessment, SkillRequirement,
)

TODAY = date(2026, 12, 14)


def skill(sid, code, weight=1, hours=10, pre=(), materials=None, order=None):
    mats = materials if materials is not None else (Material(sid * 100, "Материал " + code, "article", "https://x/" + code, 1),)
    return Skill(sid, code, code.upper(), "Раздел", Decimal(str(weight)), hours, frozenset(pre), tuple(mats), sid if order is None else order)


def req(s, required, mandatory=True):
    return SkillRequirement(s, required, mandatory)


def position(*reqs):
    return Position(1, "junior", "Джун", tuple(reqs))


def codes(items):
    return [x.skill.code for x in items]


def test_find_gaps_only_below_required():
    a, b, c, d = skill(1, "a"), skill(2, "b"), skill(3, "c"), skill(4, "d")
    p = position(req(a, 2), req(b, 2), req(c, 1), req(d, 3))
    gaps = PlanBuilder().find_gaps(SkillAssessment(7, {1: 2, 2: 1, 3: 3}), p)
    assert codes(gaps) == ["b", "d"]
    assert [g.size for g in gaps] == [1, 3]  # навык без ответа - уровень 0


def test_order_prerequisites_before_dependents():
    html, css, js, spa = skill(1, "html", 1), skill(2, "css", 1, pre=[1]), skill(3, "js", 1, pre=[1]), skill(4, "spa", 5, pre=[2, 3])
    gaps = [Gap(req(spa, 2), 0), Gap(req(js, 2), 0), Gap(req(css, 2), 0), Gap(req(html, 2), 0)]
    order = codes(PlanBuilder().order_skills(gaps))
    assert order.index("html") < order.index("css") < order.index("spa")
    assert order.index("js") < order.index("spa")
    assert order[0] == "html"


def test_order_priority_weight_times_gap_among_independent():
    a, b, c = skill(1, "a", 1), skill(2, "b", 2), skill(3, "c", 3)
    gaps = [Gap(req(a, 3), 0), Gap(req(b, 2), 1), Gap(req(c, 1), 0)]  # 3, 2, 3
    assert codes(PlanBuilder().order_skills(gaps)) == ["a", "c", "b"]


def test_order_ties_mandatory_then_directory_order():
    a, b, c = skill(1, "a", 1, order=0), skill(2, "b", 1, order=1), skill(3, "c", 1, order=2)
    gaps = [Gap(req(a, 2, mandatory=False), 0), Gap(req(b, 2, mandatory=True), 0), Gap(req(c, 2, mandatory=False), 0)]
    assert codes(PlanBuilder().order_skills(gaps)) == ["b", "a", "c"]


def test_order_decimal_weights_exact():
    # 0,10 x 3 = 0,15 x 2: равенство, обязательный «y» первым.
    x, y = skill(1, "x", "0.10"), skill(2, "y", "0.15")
    gaps = [Gap(req(x, 3, mandatory=False), 0), Gap(req(y, 2, mandatory=True), 0)]
    assert codes(PlanBuilder().order_skills(gaps)) == ["y", "x"]


def test_order_ignores_prerequisite_outside_gaps():
    # html освоен - css не ждёт его и идёт по приоритету.
    css, git = skill(2, "css", 1, pre=[1]), skill(3, "git", 5)
    gaps = [Gap(req(css, 2), 0), Gap(req(git, 1), 0)]
    assert codes(PlanBuilder().order_skills(gaps)) == ["git", "css"]


def test_order_dependency_cycle_is_error():
    a, b, c = skill(1, "a", pre=[3]), skill(2, "b", pre=[1]), skill(3, "c", pre=[2])
    free = skill(4, "free")
    with pytest.raises(DependencyCycle) as e:
        PlanBuilder().order_skills([Gap(req(a, 1), 0), Gap(req(b, 1), 0), Gap(req(c, 1), 0), Gap(req(free, 1), 0)])
    assert e.value.codes == ["a", "b", "c"]
    assert "a, b, c" in str(e.value)


def test_build_steps_labor_optional_result_materials():
    m_easy = Material(11, "Лёгкий", "article", "https://x/1", 1)
    m_hard = Material(10, "Сложный", "course", "https://x/2", 3)
    a = skill(1, "a", 2, hours=15, materials=(m_hard, m_easy))
    b = skill(2, "b", 1, hours=20, materials=())
    plan = PlanBuilder().build(SkillAssessment(5, {1: 1}), position(req(a, 3, True), req(b, 2, False)), 10, TODAY)
    s1, s2 = plan.steps
    assert (s1.order, s1.skill.code, s1.level, s1.target_level, s1.labor_hours, s1.optional) == (1, "a", 1, 3, 30, False)
    assert (s2.order, s2.skill.code, s2.level, s2.target_level, s2.labor_hours, s2.optional) == (2, "b", 0, 2, 40, True)
    assert s1.expected_result == "A: уровень 3 - уверенно владею"
    assert s2.expected_result == "B: уровень 2 - применяю на практике"
    assert [m.title for m in s1.materials] == ["Лёгкий", "Сложный"]
    assert s2.materials == () and [s.code for s in plan.skills_without_materials] == ["b"]
    assert plan.assessment_id == 5 and plan.pace == 10 and plan.created_on == TODAY


def test_distribute_steps_dates_and_target():
    a, b, c = skill(1, "a", 3, hours=10), skill(2, "b", 2, hours=5), skill(3, "c", 1, hours=1)
    plan = PlanBuilder().build(SkillAssessment(1, {}), position(req(a, 2), req(b, 1), req(c, 1)), 10, TODAY)
    # 20 ч → 14 дней, 25 ч → 17,5 → 18 дней, 26 ч → 18,2 → 19 дней
    assert [s.due_date for s in plan.steps] == [date(2026, 12, 28), date(2027, 1, 1), date(2027, 1, 2)]
    assert plan.target_date == date(2027, 1, 2)
    assert (plan.total_hours, plan.weeks) == (26, 3)


def test_distribute_does_not_depend_on_run_day():
    p = position(req(skill(1, "a", hours=40), 1))
    first = PlanBuilder().build(SkillAssessment(1, {}), p, 40, date(2026, 1, 1))
    later = PlanBuilder().build(SkillAssessment(1, {}), p, 40, date(2027, 3, 1))
    assert first.target_date == date(2026, 1, 8) and later.target_date == date(2027, 3, 8)


def test_distribute_empty_plan():
    from app.services.plan_builder import CareerPlan

    plan = PlanBuilder().distribute_steps(CareerPlan(1, position(), 10, TODAY), TODAY)
    assert plan.target_date is None and plan.total_hours == 0 and plan.weeks == 0


@pytest.mark.parametrize("pace", [PlanBuilder.MIN_PACE, PlanBuilder.MAX_PACE])
def test_pace_bounds_accepted(pace):
    plan = PlanBuilder().build(SkillAssessment(1, {}), position(req(skill(1, "a"), 1)), pace, TODAY)
    assert plan.pace == pace


@pytest.mark.parametrize("pace", [0, 1, 41, -5])
def test_pace_out_of_range(pace):
    with pytest.raises(InvalidPace):
        PlanBuilder().build(SkillAssessment(1, {}), position(req(skill(1, "a"), 1)), pace, TODAY)


def test_no_gaps():
    with pytest.raises(NoGaps):
        PlanBuilder().build(SkillAssessment(1, {1: 3}), position(req(skill(1, "a"), 2)), 10, TODAY)


# А4: a -> o1 -> m (o1 необязательный, m обязательный и зависит от o1); o2 необязательный, b обязательный.
# F4: a (6), b (2), o1 (1), m (5, ждёт o1), o2 (0,5). Часы 20 + 10 + 10 + 10 + 10.
def reorder_case():
    a = skill(1, "a", 3)
    o1 = skill(2, "o1", 1, pre=[1])
    m = skill(3, "m", 5, pre=[2])
    o2 = skill(4, "o2", "0.5")
    b = skill(5, "b", 2)
    p = position(req(a, 2), req(o1, 1, False), req(m, 1), req(o2, 1, False), req(b, 1))
    return SkillAssessment(7, {}), p


def build_order(order, pace=10):
    a, p = reorder_case()
    return PlanBuilder().build(a, p, pace, TODAY, order)


def dues(plan):
    return [(s.skill.code, (s.due_date - TODAY).days) for s in plan.steps]


def test_order_default_is_f4():
    plan = build_order(None)
    assert [s.skill.code for s in plan.steps] == ["a", "b", "o1", "m", "o2"] and plan.custom_order is False
    same = build_order(["a", "b", "o1", "m", "o2"])
    assert dues(same) == dues(plan) and same.custom_order is False


def test_order_move_optional_up_recalculates_due_dates():
    plan = build_order(["o2", "a", "b", "o1", "m"])
    assert dues(plan) == [("o2", 7), ("a", 21), ("b", 28), ("o1", 35), ("m", 42)]
    assert [s.order for s in plan.steps] == [1, 2, 3, 4, 5] and plan.custom_order is True
    assert plan.target_date == build_order(None).target_date  # сумма часов та же - дата цели прежняя


def test_order_move_optional_between_mandatory():
    plan = build_order(["a", "o1", "b", "m", "o2"])
    assert dues(plan) == [("a", 14), ("o1", 21), ("b", 28), ("m", 35), ("o2", 42)]


def test_order_swap_two_optional():
    plan = build_order(["a", "b", "o2", "o1", "m"])
    assert dues(plan) == [("a", 14), ("b", 21), ("o2", 28), ("o1", 35), ("m", 42)]


def test_order_reorder_keeps_pace():
    plan = build_order(["o2", "a", "b", "o1", "m"], pace=20)
    assert dues(plan) == [("o2", 4), ("a", 11), ("b", 14), ("o1", 18), ("m", 21)]


def test_order_optional_before_its_prerequisite_rejected():
    with pytest.raises(InvalidOrder) as e:
        build_order(["o1", "a", "b", "m", "o2"])
    assert (e.value.reason, e.value.skill, e.value.other) == ("prerequisite", "o1", "a")
    assert e.value.message == "«O1» нельзя поставить раньше «A»: сначала нужен «A»"


def test_order_optional_after_dependent_mandatory_rejected():
    with pytest.raises(InvalidOrder) as e:
        build_order(["a", "b", "m", "o1", "o2"])
    assert (e.value.reason, e.value.skill, e.value.other) == ("dependent", "o1", "m")
    assert e.value.message == "«O1» должен идти раньше «M»: «M» от него зависит"


def test_order_optional_after_dependent_optional_rejected():
    a, o1 = skill(1, "a"), skill(2, "o1", pre=[3])
    o0 = skill(3, "o0")
    p = position(req(a, 1), req(o1, 1, False), req(o0, 1, False))
    with pytest.raises(InvalidOrder) as e:
        PlanBuilder().build(SkillAssessment(1, {}), p, 10, TODAY, ["a", "o1", "o0"])
    assert (e.value.reason, e.value.skill, e.value.other) == ("prerequisite", "o1", "o0")


def test_order_mandatory_moved_rejected():
    with pytest.raises(InvalidOrder) as e:
        build_order(["b", "a", "o1", "m", "o2"])
    assert e.value.reason == "mandatory_moved" and e.value.message == "Порядок обязательных шагов менять нельзя"


@pytest.mark.parametrize("order", [
    ["a", "b", "o1", "m"],                    # пропущен шаг
    ["a", "b", "o1", "m", "o2", "x"],         # чужой навык
    ["a", "b", "o1", "m", "o2", "o2"],        # повтор
    ["a", "b", "o1", "m", "x"],               # подмена
    [],
])
def test_order_other_steps_rejected(order):
    with pytest.raises(InvalidOrder) as e:
        build_order(order)
    assert e.value.reason == "steps_changed" and e.value.message == "План изменился, постройте его заново"
