"""The summary of the comparison, on numbers worked out by hand."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "experiments"))
from summary import summarize


def row(method, seed, cost, at_best, held):
    return {
        "cleaning": "1",
        "level": "tight",
        "seed": seed,
        "method": method,
        "weeks": "10",
        "weeks_held": str(held),
        "held_within_1_percent": str(held),
        "not_settled": "0",
        "colors_per_week": "4",
        "promised_cost": "80",
        "real_cost": str(cost),
        "real_cost_at_best": str(at_best),
    }


def test_each_method_is_compared_on_the_same_demand():
    rows = [
        row("Safety factor", "1", 100, 95, 5),
        row("Safety factor", "2", 200, 170, 5),
        row("Learned, line", "1", 90, 88, 10),  # cheaper, even if the doubt goes against it
        row("Learned, line", "2", 180, 160, 6),  # cheaper, but the doubt could undo it
    ]
    factor, learned = summarize(rows)
    assert factor["cost_against_factor"] == 0
    assert learned["cost_against_factor"] == pytest.approx(-0.10)
    assert (learned["cheaper_in"], learned["surely_cheaper_in"]) == (2, 1)
    assert (learned["dearer_in"], learned["surely_dearer_in"]) == (0, 0)
    assert learned["weeks_held"] == 0.8
