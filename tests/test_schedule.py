import random
from dataclasses import replace

import pytest
from plants import tiny

from plans_that_fit import audit, load_plant, schedule
from plans_that_fit.schedule import _coarser, _onto, _read, build
from plans_that_fit.solver import solve

PLANT = "data/plant.toml"


def ask(plant, targets, **options):
    """Schedule a week, and always get the second opinion."""
    week = schedule(plant, targets, time_limit=options.pop("time_limit", 20), **options)
    if week.tasks:
        met = targets if week.status == "possible" else None
        assert audit(plant, week.tasks, met) == []
    return week


# Worked out by hand. The filler waits 4 hours for the first mix, so 24 hours leave 20 for
# filling: five batches of 1,000 liters.
def test_one_color_fills_the_week():
    assert ask(tiny(), {"Light": 5000}).status == "possible"
    week = ask(tiny(), {"Light": 5500})
    assert week.status == "impossible"
    assert week.shortfall["Light"] == pytest.approx(500, abs=1)
    assert week.best_proven


# Two colors need one 4-hour clean, which costs one batch: four are left. The mixer keeps up,
# because it also makes four batches and one clean before the last fill starts at hour 20.
def test_a_second_color_costs_one_clean():
    assert ask(tiny(), {"Light": 2000, "Dark": 2000}).status == "possible"
    assert ask(tiny(), {"Light": 3000, "Dark": 2000}).status == "impossible"


def test_without_cleaning_the_second_color_is_free():
    assert ask(tiny(clean=0), {"Light": 3000, "Dark": 2000}).status == "possible"


# Cleaning from dark to light takes 12 hours here, so only light first leaves time for both.
def test_the_quicker_order_is_chosen():
    week = ask(tiny(back=12), {"Light": 2000, "Dark": 2000})
    assert week.status == "possible"
    fills = [t.product for t in week.tasks if t.machine == "Filler"]
    assert fills == ["Light", "Light", "Dark", "Dark"]


# Here the filler takes 2,000 liters over 8 hours, so in a 16-hour week it runs once, starting at
# hour 8. The first mix (hour 4) must wait in the tank. The second goes straight to the filler.
def test_a_small_tank_limits_filling():
    slow = tiny(week=16)
    slow.machines["Filler"] = replace(slow.machines["Filler"], hours=8, largest=2000)
    assert ask(slow, {"Light": 2000}).status == "possible"
    small_tank = replace(slow, tank_liters=500)
    assert ask(small_tank, {"Light": 1500}).status == "possible"
    assert ask(small_tank, {"Light": 1600}).status == "impossible"


def test_nothing_to_make():
    week = ask(tiny(), {})
    assert week.status == "possible"
    assert week.shortfall == {"Light": 0, "Dark": 0}


def test_running_out_of_time_is_never_called_impossible():
    plant = load_plant(PLANT)
    week = schedule(
        plant,
        {"White": 30000, "Yellow": 22000, "Blue": 22000, "Charcoal": 22000},
        time_limit=0.02,
        closest=False,
    )
    assert week.status == "not settled"
    assert week.tasks == [] and week.shortfall is None and not week.best_proven


# The "facts" added for speed, and the choices ruled out in advance, must never change an answer.
# Solve random small weeks with and without them. Many are chosen to have few or no hours to spare.
def test_the_added_facts_change_no_answer():
    rng = random.Random(4)
    seen = set()
    ruled_out = 0
    for _ in range(60):
        plant = tiny(
            week=rng.choice([24, 28, 30, 32]),
            colors=rng.choice([("Light", "Dark"), ("Light", "Middle", "Dark")]),
            clean=rng.choice([0, 2, 4]),
            back=rng.choice([4, 6]),
            tank=rng.choice([500, 1500]),
            mixers=rng.choice([1, 2]),
        )
        targets = {p: rng.choice([0, 300, 1000, 1700, 2300, 3100]) for p in plant.products}
        with_facts = build(plant, targets, allow_shortfall=False)
        without = build(plant, targets, allow_shortfall=False)
        without.enough_batches.deactivate()
        without.reached.deactivate()
        for part in (without.x, without.first, without.change):
            for choice in part.values():
                ruled_out += choice.fixed
                choice.unfix()
        answers = {solve(m, 20).status for m in (with_facts, without)}
        assert len(answers) == 1, (plant, targets, answers)
        expected = "possible" if answers == {"found"} else "impossible"
        assert ask(plant, targets, closest=False).status == expected
        seen |= answers
    assert seen == {"found", "impossible"}  # the sample covers both cases
    assert ruled_out > 100


def test_asking_for_less_is_never_harder():
    rng = random.Random(7)
    plant = tiny(clean=4, back=6)
    for _ in range(12):
        targets = {p: rng.randrange(0, 3000) for p in plant.products}
        if ask(plant, targets, closest=False).status == "possible":
            less = {p: liters * rng.random() for p, liters in targets.items()}
            assert ask(plant, less, closest=False).status == "possible"


def test_longer_cleaning_never_reduces_the_shortfall():
    targets = {"Light": 2800, "Dark": 2600}
    totals = [sum(ask(tiny(clean=c), targets).shortfall.values()) for c in (0, 2, 4, 8)]
    assert totals == sorted(totals) and totals[0] < totals[-1]


def test_tidying_keeps_the_answer_and_wastes_nothing():
    week = ask(tiny(week=40), {"Light": 2000, "Dark": 1000}, tidy=True)
    assert week.status == "possible"
    assert len(week.tasks) == 6  # three mixes and three fills, the fewest that can do it


def test_bad_targets_explain_themselves():
    with pytest.raises(ValueError, match="Unknown product 'Pink'"):
        schedule(tiny(), {"Pink": 5})
    with pytest.raises(ValueError, match="zero or more"):
        schedule(tiny(), {"Light": -5})


@pytest.mark.slow
def test_the_real_plant_passes_the_audit():
    plant = load_plant(PLANT)
    for targets in (
        {"White": 100000},
        {"White": 60000, "Blue": 30000},
        {"White": 30000, "Yellow": 15000, "Blue": 20000, "Charcoal": 15000},
    ):
        assert ask(plant, targets, time_limit=40).status == "possible"


# 110,000 liters in four colors is more than the line can do. The best answer known is 10,000
# short, so an answer more than twice as bad means the search has got worse.
@pytest.mark.slow
def test_an_overloaded_week_gets_a_sensible_answer():
    targets = {"White": 40000, "Yellow": 20000, "Blue": 30000, "Charcoal": 20000}
    week = ask(load_plant(PLANT), targets, time_limit=40)
    assert week.status == "impossible"
    assert 6000 <= sum(week.shortfall.values()) <= 20000


# The coarser clock is only a shortcut, so whatever it finds must obey the real plant's rules.
def test_a_schedule_from_the_coarser_clock_works_on_the_real_plant():
    plant = load_plant(PLANT)
    coarse = _coarser(plant)
    assert coarse.step_hours == 4
    assert coarse.machines["Large mixer"].hours == 8  # 6 hours, rounded up
    targets = {"White": 30000, "Yellow": 10000, "Blue": 15000, "Charcoal": 10000}
    model = build(coarse, targets, allow_shortfall=False)
    assert solve(model, 30).status == "found"
    moved = _onto(plant, _read(coarse, model))
    assert audit(plant, moved, targets) == []


def test_short_weeks_keep_their_own_clock():
    plant = tiny()
    assert _coarser(plant) is plant
