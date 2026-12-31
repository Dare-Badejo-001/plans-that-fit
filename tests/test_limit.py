import numpy as np
import pytest

from plans_that_fit import Labels, factor_limit, learn_limit, load_plant, make_demand, plan
from plans_that_fit.limit import FORMS, Limit

PLANT = "data/plant.toml"
COLORS = ("White", "Yellow", "Blue", "Charcoal")
WEIGHTS = np.array([1.0, 1.2, 0.9, 1.1])
CLEAN = np.array([0.02, 0.05, 0.04, 0.03])


def made_up(n, seed, clean=CLEAN, noise=0.0):
    """Weeks split by a limit we know: weights times size, plus a charge per color, up to 0.95."""
    rng = np.random.default_rng(seed)
    share = rng.dirichlet(np.ones(4), n) * (rng.random((n, 4)) < 0.75)
    targets = share * rng.uniform(0.4, 1.4, (n, 1)) * 100000
    used = targets / 100000 @ WEIGHTS + (targets > 0) @ clean + noise * rng.standard_normal(n)
    answers = tuple("possible" if u <= 0.95 else "impossible" for u in used)
    return Labels(COLORS, 100000, targets, answers)


def test_it_recovers_a_known_line():
    limit = learn_limit(made_up(1500, 1, clean=0 * CLEAN), "line")
    learned = np.array([limit.weights[p] for p in COLORS]) * 100000
    assert learned == pytest.approx(WEIGHTS / 0.95, rel=0.03)
    assert limit.report(made_up(1000, 2, clean=0 * CLEAN))["right"] > 0.98


def test_it_recovers_a_known_charge_per_color():
    limit = learn_limit(made_up(2000, 1), "line + colors")
    learned = np.array([limit.per_color[p] for p in COLORS])
    assert learned == pytest.approx(CLEAN / 0.95, abs=0.015)
    unseen = made_up(1000, 2)
    assert limit.report(unseen)["right"] > 0.98
    assert (
        limit.report(unseen)["right"]
        >= learn_limit(made_up(2000, 1), "line").report(unseen)["right"]
    )


@pytest.mark.parametrize("form", FORMS)
def test_asking_for_more_never_looks_easier(form):
    limit = learn_limit(made_up(400, 3, noise=0.2), form)  # noisy enough to tempt a bad sign
    assert all(w >= 0 for w in limit.weights.values())
    assert all(v >= 0 for v in limit.per_color.values())


def test_a_larger_margin_only_refuses_more():
    data = made_up(600, 4)
    targets, _ = data.settled()
    weeks = [dict(zip(COLORS, row, strict=True)) for row in targets]
    limits = [learn_limit(data, margin=margin) for margin in (-0.05, 0, 0.05, 0.1)]
    allowed = [{i for i, week in enumerate(weeks) if limit.allows(week)} for limit in limits]
    assert allowed[0] > allowed[1] > allowed[2] > allowed[3]


# Allowed: weeks 1, 2 and 4. Possible: weeks 1 and 3. Week 5 was never settled.
def test_the_error_report_by_hand():
    targets = np.array([[10.0], [20], [90], [30], [40]])
    answers = ("possible", "impossible", "possible", "impossible", "not settled")
    report = Limit("Half", {"White": 1.0}, 50).report(Labels(("White",), 100, targets, answers))
    assert report["false_promises"] == pytest.approx(2 / 3)
    assert report["missed_chances"] == pytest.approx(1 / 2)
    assert report["right"] == pytest.approx(1 / 4)
    assert report["weeks"] == 4 and report["not_settled"] == pytest.approx(0.2)


def test_nothing_to_learn_is_said_plainly():
    with pytest.raises(ValueError, match="same answer"):
        learn_limit(Labels(("White",), 100, np.array([[10.0], [20]]), ("possible",) * 2))


@pytest.mark.parametrize("form", FORMS)
def test_plans_respect_the_learned_limit(form):
    plant, limit = load_plant(PLANT), learn_limit(made_up(800, 5), form)
    for level in ("tight", "overloaded"):
        result = plan(plant, make_demand(plant, 6, level, seed=9003), limit)
        assert all(limit.allows(week) for week in result.production)
        assert max(limit.used(week) for week in result.production) > 0.99  # and use all of it


# One color costs half a week just to set up, so making both every week leaves no room. The plan
# must take turns.
def test_a_charge_per_color_makes_the_plan_skip_colors():
    plant = load_plant(PLANT)
    charge = Limit("Dear setups", dict.fromkeys(COLORS, 1e-5), 1.0, dict.fromkeys(COLORS, 0.45))
    demand = [{"White": 10000, "Blue": 10000}] * 4
    result = plan(plant, demand, charge)
    assert all(charge.allows(week) for week in result.production)
    assert any(sum(liters > 0 for liters in week.values()) == 1 for week in result.production)


def test_without_charges_the_plan_is_the_same_as_before():
    plant = load_plant(PLANT)
    demand = make_demand(plant, 6, "tight", seed=9003)
    limit = factor_limit(plant, 0.9)
    free = Limit("Same", limit.weights, limit.most, dict.fromkeys(COLORS, 0.0))
    assert plan(plant, demand, free).cost == pytest.approx(plan(plant, demand, limit).cost)
