import pytest
from plants import tiny

from plans_that_fit import (
    audit,
    check,
    factor_limit,
    load_plant,
    make_demand,
    plan,
    rough_limit,
    together,
)
from plans_that_fit.check import cost_of


# The floor makes at most 5,000 a week. With 6,000 ordered twice, 1,000 is late, then 2,000.
# Making 10,000, late charges of 3,000, and 2,000 still to be made: 15,000.
def test_the_reference_by_hand():
    plant = tiny(colors=("Light",))
    best = together(plant, [{"Light": 6000}, {"Light": 6000}], time_limit=30)
    assert best.cost == pytest.approx(15000, abs=5)
    assert best.at_least <= best.cost + 1


def test_the_reference_is_never_worse_than_another_method():
    plant = tiny(week=32, clean=4, back=6)
    demand = [{"Light": 4000, "Dark": 1500}, {"Light": 1000, "Dark": 5000}, {"Light": 4500}]
    others = [
        check(plant, demand, plan(plant, demand, limit), time_limit=20)
        for limit in (rough_limit(plant), factor_limit(plant, 0.7))
    ]
    best = together(plant, demand, time_limit=30)
    assert best.at_least <= best.cost + 1
    for other in others:
        assert best.cost <= other.real_cost + 1
        # It must also accept that method's schedules as a place to start.
        again = together(plant, demand, 5, start=[week.tasks for week in other.weeks])
        assert again.cost <= other.real_cost + 1


def test_every_week_of_the_reference_has_a_real_schedule():
    plant = load_plant("data/plant.toml")
    demand = make_demand(plant, 2, "tight", seed=9003)
    start = check(plant, demand, plan(plant, demand, factor_limit(plant, 0.8)), time_limit=4)
    best = together(plant, demand, time_limit=8, start=[week.tasks for week in start.weeks])
    assert best.at_least <= best.cost <= start.real_cost + 1
    for targets, tasks in zip(best.production, best.schedules, strict=True):
        assert audit(plant, tasks, targets) == []
    assert cost_of(plant, demand, best.production) == pytest.approx(best.cost, abs=20)
