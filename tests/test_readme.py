"""The numbers in the README must come from the saved results."""

import csv
from pathlib import Path

ROOT = Path(__file__).parent.parent
README = " ".join((ROOT / "README.md").read_text().split())
COLORS = "Learned, line + colors"


def table(name):
    with open(ROOT / "results" / name, newline="") as file:
        return list(csv.DictReader(file))


RUNS = ("", "repeat/")  # the first run, and the whole experiment again


def busy(method, run=""):
    """High demand, with cleaning."""
    return [
        r
        for r in table(run + "summary.csv")
        if r["method"] == method and r["level"] != "comfortable" and r["cleaning"] != "0"
    ]


def saved_at_worst(run):
    """The middle saving in each case, if every doubt about the schedules goes against it."""
    rows = {
        (r["cleaning"], r["level"], r["seed"], r["method"]): r
        for r in table(run + "comparison.csv")
    }
    middles = {}
    for case in busy(COLORS, run):
        key = case["cleaning"], case["level"]
        change = sorted(
            1 - float(r["real_cost"]) / float(rows[*k[:3], "Safety factor"]["real_cost_at_best"])
            for k, r in rows.items()
            if k[:2] == key and k[3] == COLORS
        )
        middles[key] = (change[4] + change[5]) / 2
    return middles


def test_the_main_saving():
    cases = [r for run in RUNS for r in busy(COLORS, run)]
    saved = [-float(r["cost_against_factor"]) for r in cases]
    assert f"cut real cost by {min(saved):.0%} to {max(saved):.0%}" in README
    assert all(int(r["cheaper_in"]) == 10 == int(r["sets"]) for r in cases)


def test_the_saving_if_every_doubt_goes_against_it():
    middles = [saving for run in RUNS for saving in saved_at_worst(run).values()]
    assert f"still {min(middles):.0%} to {max(middles):.0%}" in README


def test_what_changed_in_the_repeat():
    case = "0.5", "tight"
    saved = [
        -float(r["cost_against_factor"])
        for run in RUNS
        for r in busy(COLORS, run)
        if (r["cleaning"], r["level"]) == case
    ]
    tight, overloaded = (
        [saved_at_worst(run)["0.5", level] for run in RUNS] for level in ("tight", "overloaded")
    )
    assert f"from {saved[0]:.0%} to {saved[1]:.0%}" in README
    assert f"from {tight[0]:.0%} to {tight[1]:.0%} with tight" in README
    assert f"from {overloaded[0]:.0%} to {overloaded[1]:.0%} with overloaded" in README
    picked = [
        r["value"]
        for run in RUNS
        for r in table(run + "tuning.csv")
        if r["cleaning"] == "0.5" and r["method"] == "Safety factor" and r["chosen"] == "True"
    ]
    assert picked == ["0.85", "1.0"]


def test_the_simpler_limit():
    worst = max(float(r["cost_against_factor"]) for run in RUNS for r in busy("Learned, line", run))
    assert f"up to {worst:.0%} worse" in README


def test_the_cheapest_plans_missed():
    held = [
        float(r["weeks_held"])
        for method in (COLORS, "Learned, line", "Safety factor")
        for r in busy(method)
        if r["cleaning"] in ("1", "2")
    ]
    assert max(held) < 0.2
    assert "more than 8 weeks out of 10" in README


def test_asking_for_less():
    rows = {
        (r["method"], float(r["value"])): r for r in table("tuning.csv") if r["cleaning"] == "1"
    }
    careful, factor = rows[COLORS, 0], rows["Safety factor", 0.8]
    cheapest = next(r for (m, _), r in rows.items() if m == COLORS and r["chosen"] == "True")

    def near(row):
        return int(row["held_within_1_percent"]) / int(row["weeks"])

    def against(row, other):
        return float(row["real_cost"]) / float(other["real_cost"]) - 1

    assert f"{near(careful):.0%} of its weeks" in README
    assert f"for {against(careful, cheapest):.1%} more cost" in README
    assert f"held {near(factor):.0%} of weeks" in README
    assert f"cost {against(factor, careful):.0%} more" in README


def test_the_lead_picture():
    missing = {}
    for r in table("two-plans.csv"):
        gap = float(r["planned"]) - float(r["made"])
        missing[r["method"]] = missing.get(r["method"], 0) + gap / 1000
    assert f"misses {missing['Safety factor']:.0f} thousand liters" in README
    assert f"it misses {missing[COLORS]:.0f} thousand" in README
