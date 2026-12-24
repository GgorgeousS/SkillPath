"""Построение карьерного плана (ПЛ5, F4). Порядок вызовов - docs/05-interactions.md; без обращений к БД."""

import heapq
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Dict, FrozenSet, List, Mapping, Optional, Sequence, Tuple

LEVEL_TITLES = {1: "базовые знания", 2: "применяю на практике", 3: "уверенно владею"}
LAG_DAYS = 14  # ПЛ6: «Отстаёт от плана» - срок невыполненного шага прошёл больше двух недель назад


def due_dates(hours: Sequence[int], pace: int, start: date) -> List[date]:
    """Шаги идут подряд с темпом pace ч/нед: срок шага - день, когда набираются его часы."""
    out, total = [], 0
    for h in hours:
        total += h
        out.append(start + timedelta(days=-(-total * 7 // pace)))
    return out


def forecast_date(remaining_hours: int, pace: int, today: date) -> Optional[date]:
    """ПЛ6: прогноз - оставшиеся часы по темпу от сегодняшнего дня; график плана не меняется."""
    return due_dates([remaining_hours], pace, today)[0] if remaining_hours > 0 else None


def lag_days(pending_due: Sequence[Optional[date]], today: date) -> int:
    """На сколько дней просрочен самый ранний срок невыполненного шага (0 - не просрочен)."""
    dues = [d for d in pending_due if d is not None]
    return max(0, (today - min(dues)).days) if dues else 0


def is_lagging(pending_due: Sequence[Optional[date]], today: date) -> bool:
    return lag_days(pending_due, today) > LAG_DAYS


class InvalidPace(ValueError):
    """ПЛ5 А1: темп вне диапазона PlanBuilder.MIN_PACE - MAX_PACE."""


class NoGaps(Exception):
    """ПЛ5 А2: навыков ниже требуемого уровня нет."""


class InvalidOrder(ValueError):
    """ПЛ5 А4: присланный порядок шагов нарушает правила - план строится только по проверенному порядку."""

    def __init__(self, reason: str, message: str, skill: Optional[str] = None, other: Optional[str] = None):
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.skill = skill
        self.other = other


class NothingToRecalculate(Exception):
    """Все шаги плана выполнены - пересчитывать нечего."""


class DependencyCycle(Exception):
    """Зависимости навыков образуют цикл - упорядочить шаги нельзя."""

    def __init__(self, codes: Sequence[str]):
        super().__init__("Цикл зависимостей навыков: " + ", ".join(codes))
        self.codes = list(codes)


@dataclass(frozen=True)
class Material:
    id: int
    title: str
    type: str
    url: str
    difficulty: int


@dataclass(frozen=True)
class Skill:
    id: int
    code: str
    title: str
    section: str
    weight: Decimal
    hours_per_level: int
    prerequisites: FrozenSet[int] = frozenset()
    materials: Tuple[Material, ...] = ()
    order: int = 0  # порядок справочника - последний критерий при равном приоритете


@dataclass(frozen=True)
class SkillRequirement:
    skill: Skill
    required_level: int
    mandatory: bool


@dataclass(frozen=True)
class Position:
    id: int
    code: str
    title: str
    requirements: Tuple[SkillRequirement, ...]


@dataclass(frozen=True)
class Gap:
    requirement: SkillRequirement
    level: int

    @property
    def skill(self) -> Skill:
        return self.requirement.skill

    @property
    def size(self) -> int:
        return self.requirement.required_level - self.level

    @property
    def priority(self) -> Decimal:
        return Decimal(str(self.skill.weight)) * self.size


@dataclass(frozen=True)
class SkillAssessment:
    id: int
    levels: Mapping[int, int]  # skill_id -> уровень 0-3

    def get_gaps(self, position: Position) -> List[Gap]:
        out = []
        for req in position.requirements:
            level = self.levels.get(req.skill.id, 0)
            if level < req.required_level:
                out.append(Gap(req, level))
        return out


@dataclass
class PlanStep:
    order: int
    skill: Skill
    level: int
    target_level: int
    labor_hours: int
    optional: bool
    expected_result: str
    materials: Tuple[Material, ...]
    due_date: Optional[date] = None
    done: bool = False


@dataclass
class SavedStep:
    """Шаг сохранённого плана для пересчёта (CareerPlan.recalculate)."""
    id: int
    skill: Skill
    target_level: int
    labor_hours: int
    optional: bool
    done: bool
    due_date: Optional[date] = None


@dataclass
class CareerPlan:
    assessment_id: int
    position: Position
    pace: int
    created_on: date
    steps: List[PlanStep] = field(default_factory=list)
    target_date: Optional[date] = None
    custom_order: bool = False  # порядок необязательных шагов изменён пользователем (А4)

    @property
    def total_hours(self) -> int:
        return sum(s.labor_hours for s in self.steps)

    @property
    def weeks(self) -> int:
        return -(-self.total_hours // self.pace)

    @property
    def skills_without_materials(self) -> List[Skill]:
        return [s.skill for s in self.steps if not s.materials]


class PlanBuilder:
    MIN_PACE = 2
    MAX_PACE = 40

    def check_pace(self, pace: int) -> None:
        if not (self.MIN_PACE <= pace <= self.MAX_PACE):
            raise InvalidPace(pace)

    def build(self, assessment: SkillAssessment, position: Position, pace: int, today: date,
              order: Optional[Sequence[str]] = None) -> CareerPlan:
        """build(a, p, pace, today, order): пробелы → порядок F4 (или проверенный порядок А4) → шаги → календарь."""
        self.check_pace(pace)
        gaps = self.find_gaps(assessment, position)
        if not gaps:
            raise NoGaps()
        ordered = self.order_skills(gaps)
        plan = CareerPlan(assessment.id, position, pace, today)
        if order is not None:
            custom = self.check_order(ordered, order)
            plan.custom_order = custom != ordered
            ordered = custom
        for i, gap in enumerate(ordered, start=1):
            req = gap.requirement
            plan.steps.append(PlanStep(
                order=i,
                skill=gap.skill,
                level=gap.level,
                target_level=req.required_level,
                labor_hours=gap.skill.hours_per_level * gap.size,
                optional=not req.mandatory,
                expected_result="%s: уровень %d - %s" % (gap.skill.title, req.required_level, LEVEL_TITLES[req.required_level]),
                materials=tuple(sorted(gap.skill.materials, key=lambda m: (m.difficulty, m.id))),
            ))
        self.distribute_steps(plan, today)
        return plan

    def find_gaps(self, assessment: SkillAssessment, position: Position) -> List[Gap]:
        return assessment.get_gaps(position)

    def order_skills(self, gaps: Sequence[Gap]) -> List[Gap]:
        """F4: предварительные навыки раньше зависимых; среди доступных - вес × разрыв,
        при равенстве обязательный, затем порядок справочника. Зависимость от навыка вне пробелов не учитывается."""
        by_id: Dict[int, Gap] = {g.skill.id: g for g in gaps}
        waiting = {sid: {p for p in g.skill.prerequisites if p in by_id} for sid, g in by_id.items()}
        dependents: Dict[int, List[int]] = {sid: [] for sid in by_id}
        for sid, pre in waiting.items():
            for p in pre:
                dependents[p].append(sid)

        def key(g: Gap):
            return (-g.priority, not g.requirement.mandatory, g.skill.order, g.skill.id)

        # В очередь попадают только навыки, для которых уже разобраны все предварительные шаги.
        ready = [(key(by_id[sid]), sid) for sid, pre in waiting.items() if not pre]
        heapq.heapify(ready)
        out: List[Gap] = []
        while ready:
            _, sid = heapq.heappop(ready)
            out.append(by_id[sid])
            for nxt in dependents[sid]:
                waiting[nxt].discard(sid)
                if not waiting[nxt]:
                    heapq.heappush(ready, (key(by_id[nxt]), nxt))
        if len(out) < len(by_id):
            left = sorted(by_id[sid].skill.code for sid in by_id if sid not in {g.skill.id for g in out})
            raise DependencyCycle(left)
        return out

    def check_order(self, recommended: Sequence[Gap], order: Sequence[str]) -> List[Gap]:
        """А4: двигаются только необязательные шаги; каждый шаг - после своих предварительных навыков из плана."""
        by_code = {g.skill.code: g for g in recommended}
        if len(order) != len(set(order)) or set(order) != set(by_code):
            raise InvalidOrder("steps_changed", "План изменился, постройте его заново")
        mandatory = [g.skill.code for g in recommended if g.requirement.mandatory]
        if [c for c in order if by_code[c].requirement.mandatory] != mandatory:
            raise InvalidOrder("mandatory_moved", "Порядок обязательных шагов менять нельзя")
        code_of = {g.skill.id: g.skill.code for g in recommended}
        pos = {c: i for i, c in enumerate(order)}
        for c in order:
            gap = by_code[c]
            for pid in sorted(gap.skill.prerequisites):
                pre = code_of.get(pid)
                if pre is None or pos[pre] < pos[c]:
                    continue
                t, pt = gap.skill.title, by_code[pre].skill.title
                if gap.requirement.mandatory:
                    raise InvalidOrder("dependent", "«%s» должен идти раньше «%s»: «%s» от него зависит" % (pt, t, t), pre, c)
                raise InvalidOrder("prerequisite", "«%s» нельзя поставить раньше «%s»: сначала нужен «%s»" % (t, pt, pt), c, pre)
        return [by_code[c] for c in order]

    def distribute_steps(self, plan: CareerPlan, today: date) -> CareerPlan:
        for step, due in zip(plan.steps, due_dates([s.labor_hours for s in plan.steps], plan.pace, today)):
            step.due_date = due
        plan.target_date = plan.steps[-1].due_date if plan.steps else None
        return plan

    def recalculate(self, steps: Sequence[SavedStep], pace: int, today: date,
                    order: Optional[Sequence[str]] = None) -> List[SavedStep]:
        """recalculate(pace): выполненные шаги остаются на своих местах; невыполненные - в порядке order
        (правила А4) на освободившихся местах, сроки - от сегодняшнего дня."""
        self.check_pace(pace)
        pending = [s for s in steps if not s.done]
        if not pending:
            raise NothingToRecalculate()
        if order is not None:
            gaps = [Gap(SkillRequirement(s.skill, s.target_level, not s.optional), 0) for s in pending]
            by_code = {s.skill.code: s for s in pending}
            pending = [by_code[g.skill.code] for g in self.check_order(gaps, order)]
        for s, due in zip(pending, due_dates([s.labor_hours for s in pending], pace, today)):
            s.due_date = due
        queue = iter(pending)
        return [s if s.done else next(queue) for s in steps]
