import hashlib
from pathlib import Path

import numpy as np
import pytest
from plants import tiny

from plans_that_fit import load_plant, sample
from plans_that_fit.sample import pick_targets

PLANT = "data/plant.toml"
FROZEN = "b5ee387fce15cb8a829137b88757e16dd0f4aea57401c9c263962e3d64ecb71f"


def test_the_plant_is_still_the_frozen_one():
    """Changing the plant after the freeze needs a dated note in docs/EXPERIMENTS.md."""
    assert hashlib.sha256(Path(PLANT).read_bytes()).hexdigest() == FROZEN


def test_targets_repeat_and_spread_over_the_range():
    plant = load_plant(PLANT)
    first = pick_targets(plant, 2000, seed=7)
    assert np.array_equal(first, pick_targets(plant, 2000, seed=7))
    assert not np.array_equal(first, pick_targets(plant, 2000, seed=8))
    share = first.sum(axis=1) / 120000
    assert share.min() >= 0.395 and share.max() <= 1.055
    assert abs(share.mean() - 0.725) < 0.01
    colors = (first > 0).sum(axis=1)
    for count, odds in ((4, 0.55), (3, 0.25), (2, 0.15), (1, 0.05)):
        assert abs((colors == count).mean() - odds) < 0.02
    assert np.ptp(first.mean(axis=0)) < 2500  # no color is favored


# By hand: the tiny plant fills at most 5,000 liters of one color in a week.
def test_answers_match_the_hand_calculation():
    labels = sample(tiny(colors=("Light",)), 30, seed=1)
    possible = np.array(labels.answers) == "possible"
    assert np.array_equal(possible, labels.targets[:, 0] <= 5000)
    assert labels.not_settled == 0 and 0 < possible.sum() < 30


def refuse(ask, jobs):
    raise AssertionError("This should have been read from the file.")


def test_saved_answers_are_used_only_for_the_same_settings(tmp_path):
    plant, path = tiny(colors=("Light",)), tmp_path / "labels.csv"
    first = sample(plant, 8, seed=1, save_to=path)
    assert sample(plant, 8, seed=1, save_to=path, run=refuse).answers == first.answers
    with pytest.raises(AssertionError):
        sample(plant, 8, seed=2, save_to=path, run=refuse)
    with pytest.raises(AssertionError):
        sample(tiny(colors=("Light",), week=28), 8, seed=1, save_to=path, run=refuse)


def test_borrowed_answers_agree_with_solving():
    easy, hard = tiny(clean=0, week=40), tiny(clean=8, week=40)
    with_less, with_more = sample(easy, 25, seed=3), sample(hard, 25, seed=3)
    middle = tiny(clean=4, week=40)
    solved = sample(middle, 25, seed=3)
    asked = []

    def count(ask, jobs):
        asked.extend(jobs)
        return map(ask, jobs)

    borrowed = sample(middle, 25, 3, run=count, less_cleaning=with_less, more_cleaning=with_more)
    assert borrowed.answers == solved.answers
    assert len(asked) < 25


def test_not_settled_weeks_are_left_out_of_training():
    labels = sample(
        tiny(colors=("Light",)), 4, seed=1, run=lambda ask, jobs: ["not settled"] * len(jobs)
    )
    assert labels.not_settled == 1
    assert len(labels.settled()[0]) == 0
