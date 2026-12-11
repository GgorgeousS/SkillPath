import pytest

from app.services.direction_matcher import DirectionCandidate, DirectionMatcher, MatchError


def d(id, code, entry, demand, areas):
    return DirectionCandidate(id, code, code.upper(), entry, demand, frozenset(areas))


DIRECTIONS = [
    d(1, "fe", 1, 3, {1, 2}),
    d(2, "be", 2, 3, {3, 4, 5}),
    d(3, "qa", 1, 2, {6, 9}),
    d(4, "ux", 1, 2, {1, 2, 9}),
    d(5, "mob", 2, 2, {1, 3, 7}),
]
AREAS = range(1, 11)


def codes(result):
    return [r["code"] for r in result]


def test_counts_matches_and_sorts_by_count():
    result = DirectionMatcher(DIRECTIONS, AREAS).match([1, 2, 9])
    assert result == [
        {"code": "ux", "title": "UX", "matches": 3},
        {"code": "fe", "title": "FE", "matches": 2},
        {"code": "qa", "title": "QA", "matches": 1},
    ]


def test_tie_lower_entry_then_higher_demand_then_catalog_order():
    dirs = [
        d(1, "hard", 3, 3, {1}),
        d(2, "easy-low", 1, 1, {1}),
        d(3, "easy-high", 1, 3, {1}),
        d(4, "easy-high-2", 1, 3, {1}),
    ]
    assert codes(DirectionMatcher(dirs, AREAS).match([1, 5, 6])) == ["easy-high", "easy-high-2", "easy-low"]


def test_at_most_three_results():
    dirs = [d(i, "d%d" % i, 1, 1, {1}) for i in range(1, 6)]
    assert codes(DirectionMatcher(dirs, AREAS).match([1, 2, 3])) == ["d1", "d2", "d3"]


def test_only_matching_directions_without_filling():
    assert codes(DirectionMatcher(DIRECTIONS, AREAS).match([6, 7, 8])) == ["qa", "mob"]
    assert DirectionMatcher(DIRECTIONS, AREAS).match([8, 10, 4]) == [{"code": "be", "title": "BE", "matches": 1}]


def test_no_matches_returns_empty():
    assert DirectionMatcher(DIRECTIONS, range(1, 12)).match([8, 10, 11]) == []


@pytest.mark.parametrize("areas", [[], [1], [1, 2], [1, 1, 1], [2, 2, 3]])
def test_less_than_three_areas(areas):
    with pytest.raises(MatchError, match="не менее трёх"):
        DirectionMatcher(DIRECTIONS, AREAS).match(areas)


@pytest.mark.parametrize("areas", [[1, 2, 99], [0, 1, 2, 3], [99]])
def test_unknown_area(areas):
    with pytest.raises(MatchError, match="Неизвестная область интересов"):
        DirectionMatcher(DIRECTIONS, AREAS).match(areas)


def test_count_matches_uses_last_selection():
    m = DirectionMatcher(DIRECTIONS, AREAS)
    m.match([1, 2, 3])
    assert m.count_matches(DIRECTIONS[4]) == 2
    assert m.count_matches(DIRECTIONS[2]) == 0
