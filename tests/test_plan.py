from dataclasses import replace

import pytest
from plants import tiny

from plans_that_fit import check, factor_limit, load_plant, make_demand, plan, rough_limit
from plans_that_fit.check import cost_of
from plans_that_fit.limit import rough_capacity
from plans_that_fit.plan import Plan

PLANT = "data/plant.toml"


# 24 hours, 4-hour batches of 1,000 liters, one mixer and one filler: 6,000 liters.
def test_rough_capacity_by_hand():
    assert rough_capacity(tiny()) == 6000
    assert rough_capacity(load_plant(PLANT)) == 120000  # the filling line, as docs/DATA.md says
    assert factor_limit(tiny(), 0.5).most == 3000


# Capacity is 6,000 a week. Orders of 5,000 then 8,000 need 1,000 made early and kept a week.
# Making 13,000 costs 13,000 and storing 1,000 liters for a week costs 0.1 each: 100.
def test_a_two_week_plan_by_hand():
    plant = tiny(colors=("Light",))
    demand = [{"Light": 5000}, {"Light": 8000}]
    # The second week needs 2,000 more than it can make, but only 1,000 fits in the first.
    result = plan(plant, [{"Light": 5000}, {"Light": 7000}], rough_limit(plant))
    assert [w["Light"] for w in result.production] == pytest.approx([6000, 6000])
    assert result.cost == pytest.approx(12000 + 100)
    # With 8,000 ordered, 1,000 stays late: 1,000 for being late and 1,000 still to be made.
    late = plan(plant, demand, rough_limit(plant))
    assert late.cost == pytest.approx(12000 + 100 + 1000 + 1000)


def test_the_plan_does_not_stop_producing_at_the_end():
    plant = load_plant(PLANT)
    demand = make_demand(plant, 6, "comfortable", seed=1)
    result = plan(plant, demand, rough_limit(plant))
    made = sum(sum(week.values()) for week in result.production)
    assert made == pytest.approx(sum(sum(week.values()) for week in demand), abs=10)


def test_plan_and_checker_count_cost_the_same_way():
    plant = load_plant(PLANT)
    for level in ("comfortable", "tight", "overloaded"):
        demand = make_demand(plant, 8, level, seed=3)
        for limit in (rough_limit(plant), factor_limit(plant, 0.8)):
            result = plan(plant, demand, limit)
            assert cost_of(plant, demand, result.production) == pytest.approx(result.cost, abs=20)
            assert all(limit.allows(week) for week in result.production)


def test_demand_repeats_and_hits_its_level():
    plant = load_plant(PLANT)
    first = make_demand(plant, 12, "tight", seed=5)
    assert first == make_demand(plant, 12, "tight", seed=5)
    assert first != make_demand(plant, 12, "tight", seed=6)
    total = sum(sum(week.values()) for week in first)
    assert total == pytest.approx(0.9 * 120000 * 12, rel=0.002)
    with pytest.raises(ValueError, match="Unknown level"):
        make_demand(plant, 12, "busy", seed=1)


# A week holds five batches in practice (see test_schedule), not the six that rough capacity
# promises. Ordering 6,000 a week for two weeks leaves 1,000 late, then 2,000.
def test_an_impossible_plan_costs_more_on_the_floor():
    plant = tiny(colors=("Light",))
    demand = [{"Light": 6000}, {"Light": 6000}]
    promised = plan(plant, demand, rough_limit(plant))
    assert promised.cost == pytest.approx(12000)
    real = check(plant, demand, promised, time_limit=20)
    assert real.weeks_held == 0 and real.not_settled == 0
    assert [w["Light"] for w in real.made] == pytest.approx([5000, 5000], abs=1)
    # Made 10,000, late 1,000 then 2,000, and 2,000 still to be made.
    assert real.real_cost == pytest.approx(10000 + 3000 + 2000, abs=5)


def test_a_plan_that_fits_costs_what_it_promised():
    plant = tiny(colors=("Light",))
    demand = [{"Light": 4000}, {"Light": 4500}]
    promised = plan(plant, demand, factor_limit(plant, 0.8))
    real = check(plant, demand, promised, time_limit=20)
    assert real.weeks_held == 2
    assert real.real_cost == pytest.approx(promised.cost, abs=5)


def test_weeks_nobody_could_settle_do_not_count_as_held():
    plant = replace(load_plant(PLANT))
    hard = {"White": 30000, "Yellow": 22000, "Blue": 22000, "Charcoal": 22000}
    made_up = Plan(rough_limit(plant), [hard], 0.0)
    real = check(plant, [hard], made_up, time_limit=0.02)
    assert real.not_settled == 1 and real.weeks_held == 0
