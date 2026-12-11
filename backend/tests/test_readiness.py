import math
from decimal import Decimal
from fractions import Fraction

import pytest

from app.services.readiness import NoRequirements, ReadinessCalculator, Requirement

calc = ReadinessCalculator()


def req(skill, weight, required):
    return Requirement(skill, weight, required)


def test_manual_example():
    # A: 2·1/2 = 1; B: 1·3/3 = 1; C: 3·0/1 = 0; Σw = 6 -> 2/6 = 33,3 % -> 33.
    reqs = [req(1, 2, 2), req(2, 1, 3), req(3, 3, 1)]
    assert calc.calculate({1: 1, 2: 3, 3: 0}, reqs) == 33


def test_level_above_required_is_capped():
    assert calc.calculate({1: 3, 2: 0}, [req(1, 1, 1), req(2, 1, 1)]) == 50


def test_skills_with_zero_requirement_are_ignored():
    reqs = [req(1, 2, 2), req(2, 5, 0)]
    assert calc.calculate({1: 2, 2: 0}, reqs) == 100
    assert calc.calculate({1: 1, 2: 3}, reqs) == 50


def test_weights_matter():
    levels = {1: 3, 2: 0}
    assert calc.calculate(levels, [req(1, 3, 3), req(2, 1, 3)]) == 75
    assert calc.calculate(levels, [req(1, 1, 3), req(2, 3, 3)]) == 25


def test_unanswered_skill_counts_as_zero():
    assert calc.calculate({1: 2}, [req(1, 1, 2), req(2, 1, 2)]) == 50


def test_all_and_nothing():
    reqs = [req(1, 2, 2), req(2, 1, 3)]
    assert calc.calculate({1: 3, 2: 3}, reqs) == 100
    assert calc.calculate({}, reqs) == 0


def test_half_rounds_up_and_below_half_down():
    # 5 / 8 = 62,5 % -> 63; 1·2/3 / 1 = 66,67 -> 67; 1/3 -> 33.
    assert calc.calculate({1: 1}, [req(1, 5, 1), req(2, 3, 1)]) == 63
    assert calc.calculate({1: 2}, [req(1, 1, 3)]) == 67
    assert calc.calculate({1: 1}, [req(1, 1, 3)]) == 33
    assert ReadinessCalculator.round(Fraction(125, 2)) == 63
    assert ReadinessCalculator.round(Fraction(249, 4)) == 62
    assert ReadinessCalculator.round(Fraction(0)) == 0


def test_exact_half_with_decimal_weights_not_lost_in_float():
    weights = ["0.1", "0.1", "0.6"]
    levels = {1: 0, 2: 1, 3: 1}
    # Во float этот случай даёт 87,4999… и округляется вниз до 87.
    naive = sum(float(w) * min(levels[i], 1) for i, w in enumerate(weights, 1)) / sum(float(w) for w in weights) * 100
    assert naive < 87.5 and math.floor(naive + 0.5) == 87
    reqs = [req(i, Decimal(w), 1) for i, w in enumerate(weights, 1)]
    assert calc.calculate(levels, reqs) == 88
    assert calc.calculate(levels, [req(i, w, 1) for i, w in enumerate(weights, 1)]) == 88


@pytest.mark.parametrize("reqs", [[], [req(1, 1, 0), req(2, 2, 0)]])
def test_no_requirements(reqs):
    with pytest.raises(NoRequirements):
        calc.calculate({1: 3}, reqs)
