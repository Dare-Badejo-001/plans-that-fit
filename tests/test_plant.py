from pathlib import Path

import pytest

from plans_that_fit import load_plant

PLANT = "data/plant.toml"


def test_the_plant_file_loads():
    plant = load_plant(PLANT)
    assert plant.steps == 60
    assert list(plant.products) == ["White", "Yellow", "Blue", "Charcoal"]
    assert plant.cleaning_hours["Charcoal", "White"] == 8


def test_cleaning_times_scale_and_round_up():
    assert load_plant(PLANT, 0).cleaning_hours["Charcoal", "White"] == 0
    half = load_plant(PLANT, 0.5).cleaning_hours
    assert half["White", "Blue"] == 2 and half["Yellow", "White"] == 4  # 3 hours rounds up
    assert load_plant(PLANT, 2).cleaning_hours["Charcoal", "White"] == 16


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('job = "fill"', 'job = "pour"', "Filling line: job is 'pour'"),
        ("hours = 6", "hours = 5", "whole number of 2-hour steps"),
        ("smallest = 2000", "smallest = 9000", "smallest must be above zero"),
        ("Blue = 0,", "Blue = 2,", "same product must be 0"),
        ("Yellow = 6, Blue = 0", "Blue = 0", "every pair of products"),
        ("White = 8, Yellow = 6", "White = 7, Yellow = 6", "cleaning from Blue to White"),
        ("tank_liters = 6000", "", "tank_liters"),
    ],
)
def test_mistakes_in_the_file_are_named(tmp_path, old, new, message):
    text = Path(PLANT).read_text()
    assert old in text
    bad = tmp_path / "plant.toml"
    bad.write_text(text.replace(old, new, 1))
    with pytest.raises(ValueError, match=message):
        load_plant(bad)
