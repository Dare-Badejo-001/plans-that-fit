"""The checker is only useful if it catches mistakes, so break a good schedule in every way."""

from dataclasses import replace

import pytest
from plants import tiny

from plans_that_fit import Batch, audit

PLANT = tiny(week=24, clean=4, tank=1000)
GOOD = [
    Batch("Mixer 1", "Light", 0, 4, 1000),
    Batch("Filler", "Light", 4, 8, 1000),
    Batch("Mixer 1", "Dark", 8, 12, 800),
    Batch("Filler", "Dark", 12, 16, 800),
]


def test_a_good_schedule_passes():
    assert audit(PLANT, GOOD, {"Light": 1000, "Dark": 800}) == []


@pytest.mark.parametrize(
    ("index", "change", "complaint"),
    [
        (0, {"end": 6}, "takes 6 hours"),
        (3, {"start": 22, "end": 26}, "outside the week"),
        (0, {"liters": 1200}, "outside the machine's limits"),
        (3, {"liters": 50}, "outside the machine's limits"),
        (2, {"start": 6, "end": 10}, "cleaning needs 4 hours"),
        (3, {"start": 6, "end": 10}, "cleaning needs 4 hours"),
        (1, {"start": 2, "end": 6}, "short at hour 2"),
        (2, {"liters": 700}, "Dark tank"),
    ],
)
def test_each_mistake_is_caught(index, change, complaint):
    bad = [replace(t, **change) if n == index else t for n, t in enumerate(GOOD)]
    assert any(complaint in problem for problem in audit(PLANT, bad))


def test_an_overflowing_tank_is_caught():
    tasks = [Batch("Mixer 1", "Light", 0, 4, 900), Batch("Mixer 1", "Light", 4, 8, 900)]
    assert any("overflows at hour 8" in problem for problem in audit(PLANT, tasks))


def test_a_missed_target_is_caught():
    assert audit(PLANT, GOOD, {"Light": 1500}) == ["Light: 500 liters below target"]
