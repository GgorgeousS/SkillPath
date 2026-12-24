"""Подбор направлений по областям интересов (ПЛ1)."""

from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List

PUBLISHED_DIRECTIONS = """
    SELECT d.id, d.code, d.title, d.entry_threshold, d.demand,
        COALESCE(array_agg(da.interest_area_id) FILTER (WHERE da.interest_area_id IS NOT NULL), '{}')
    FROM directions d
    JOIN statuses s ON s.id = d.status_id
    LEFT JOIN direction_interest_area da ON da.direction_id = d.id
    WHERE s.entity_type = 'direction' AND s.code = 'published'
    GROUP BY d.id
    ORDER BY d.id
"""


class MatchError(ValueError):
    pass


@dataclass(frozen=True)
class DirectionCandidate:
    id: int
    code: str
    title: str
    entry_threshold: int
    demand: int
    areas: FrozenSet[int]


def load_candidates(conn) -> List[DirectionCandidate]:
    return [
        DirectionCandidate(r[0], r[1], r[2], r[3], r[4], frozenset(r[5]))
        for r in conn.execute(PUBLISHED_DIRECTIONS).fetchall()
    ]


class DirectionMatcher:
    min_areas = 3
    max_results = 3

    def __init__(self, directions: Iterable[DirectionCandidate], known_areas: Iterable[int]):
        self._directions = list(directions)  # порядок справочника
        self._known = set(known_areas)
        self._selected: FrozenSet[int] = frozenset()

    def count_matches(self, direction: DirectionCandidate) -> int:
        # Пересечение оставляет только интересы, которые выбрал пользователь и которые есть у направления.
        return len(direction.areas & self._selected)

    def match(self, area_ids: Iterable[int]) -> List[Dict]:
        selected = frozenset(area_ids)
        if selected - self._known:
            raise MatchError("Неизвестная область интересов")
        if len(selected) < self.min_areas:
            raise MatchError("Выберите не менее трёх областей")
        self._selected = selected
        scored = [(self.count_matches(d), i, d) for i, d in enumerate(self._directions)]
        # Равенство совпадений: ниже порог входа, выше востребованность, порядок справочника.
        scored = sorted((x for x in scored if x[0] > 0), key=lambda x: (-x[0], x[2].entry_threshold, -x[2].demand, x[1]))
        return [{"code": d.code, "title": d.title, "matches": n} for n, _, d in scored[: self.max_results]]
