import pytest
from app.core.mixing import mix_lab

BASE = (50.0, 20.0, 30.0)
ADDED = (70.0, -10.0, 5.0)

def test_zero_percent_returns_base():
    assert mix_lab(BASE, ADDED, 0) == BASE

def test_fifty_percent_midpoint():
    assert mix_lab(BASE, ADDED, 0.5) == (60.0, 5.0, 17.5)

def test_hundred_percent_returns_added():
    assert mix_lab(BASE, ADDED, 1) == ADDED

@pytest.mark.parametrize("p", [-0.01, 1.01, float("nan"), float("inf")])
def test_invalid_proportion_rejected(p):
    with pytest.raises(ValueError):
        mix_lab(BASE, ADDED, p)

def test_bad_lab_rejected():
    with pytest.raises(ValueError):
        mix_lab((50, 2), ADDED, 0.2)

def test_interpolation_direction_is_linear():
    result = mix_lab(BASE, ADDED, 0.1)
    assert result == pytest.approx((52.0, 17.0, 27.5))


def test_best_proportion():
    from app.core.mixing import best_proportion
    a, b = (20, 10, 5), (80, -10, 15)
    for p in (0, 0.314, 0.9, 1):
        assert best_proportion(a, b, mix_lab(a, b, p)) == pytest.approx((p, 0))
    assert best_proportion(a, a, b)[0] == 0


def test_multicolor_fit():
    from app.core.mixing import fit_proportions
    labs = [(20, 0, 0), (80, 0, 0), (20, 50, 0), (20, 0, 50)]
    units, prediction, distance = fit_proportions(labs, (32, 15, 20))
    assert units == [100, 200, 300, 400]
    assert prediction == pytest.approx((32, 15, 20))
    assert distance == pytest.approx(0)


@pytest.mark.parametrize("count", range(1, 11))
def test_fit_constraints(count):
    from app.core.mixing import fit_proportions
    labs = [(i * 9, 20, -20) for i in range(count)]
    units, prediction, distance = fit_proportions(labs, (99, 20, -20))
    assert len(units) == count and sum(units) == 1000 and min(units) >= 0
    assert prediction == pytest.approx(labs[-1])
    assert distance > 0


def test_fit_duplicates_and_limits():
    from app.core.mixing import fit_proportions
    for count in (0, 11):
        with pytest.raises(ValueError):
            fit_proportions([BASE] * count, BASE)
    assert fit_proportions([BASE] * 10, BASE)[0] == [1000] + [0] * 9
