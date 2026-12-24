"""Процент готовности по формуле F3 (ПЛ12). Расчёт в рациональных числах, без float."""

import math
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from typing import Iterable, Mapping, Union

Number = Union[int, Decimal, Fraction, str]


class NoRequirements(Exception):
    """У позиции нет навыков с требуемым уровнем > 0."""


@dataclass(frozen=True)
class Requirement:
    skill_id: int
    weight: Number
    required_level: int


class ReadinessCalculator:
    @staticmethod
    def round(value: Fraction) -> int:
        # Половина - вверх: 62,5 -> 63.
        return math.floor(value + Fraction(1, 2))

    def calculate(self, levels: Mapping[int, int], requirements: Iterable[Requirement]) -> int:
        """Г = Σ(wᵢ · min(lᵢ, rᵢ) / rᵢ) / Σwᵢ · 100; только rᵢ > 0; нет ответа - lᵢ = 0."""
        # Нулевой уровень требования исключаем из обеих сумм. Он не должен снижать готовность.
        used = [r for r in requirements if r.required_level > 0]
        if not used:
            raise NoRequirements()
        total = sum(Fraction(r.weight) for r in used)
        got = sum(
            Fraction(r.weight) * Fraction(min(levels.get(r.skill_id, 0), r.required_level), r.required_level)
            for r in used
        )
        return self.round(got / total * 100)
