"""How long does "can this week be done?" take?

Tries random color mixes at several levels of demand, measured against a hand estimate of what the
filling line can do. Most are near the edge of what is possible, where the question is hardest.

    python experiments/speed.py
"""

import csv
import dataclasses
import os
import statistics
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import plans_that_fit as ptf

TIME_LIMIT = 10  # seconds for each week
LEVELS = (0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0, 1.05)
MIXES = 6  # per level
WORKERS = 8


def four_hour_steps(plant):
    """A simpler version of the plant, to see how much time it would save."""
    machines = dict(plant.machines)
    machines["Large mixer"] = dataclasses.replace(machines["Large mixer"], hours=8)
    cleaning = {pair: 4 * np.ceil(hours / 4) for pair, hours in plant.cleaning_hours.items()}
    return dataclasses.replace(plant, step_hours=4, machines=machines, cleaning_hours=cleaning)


def hand_estimate(plant, colors):
    """Liters the filling line can do: a 4-hour wait for the first mix, then a clean per change."""
    return (plant.week_hours - 4 - 4 * (colors - 1)) / 4 * 4000


def one_week(job):
    steps, level, mix = job
    plant = ptf.load_plant("data/plant.toml")
    if steps == 4:
        plant = four_hour_steps(plant)
    rng = np.random.default_rng([11, round(level * 100), mix])
    colors = (4, 4, 3, 4, 2, 3)[mix % 6]
    chosen = rng.choice(list(plant.products), colors, replace=False)
    shares = rng.dirichlet(np.full(colors, 3.0))
    total = level * hand_estimate(plant, colors)
    targets = {str(p): float(total * share) for p, share in zip(chosen, shares, strict=True)}
    week = ptf.schedule(plant, targets, time_limit=TIME_LIMIT, closest=False)
    assert not ptf.audit(plant, week.tasks, targets if week.status == "possible" else None)
    return steps, level, colors, week.status, round(week.seconds, 2)


def main():
    jobs = [(steps, level, mix) for steps in (2, 4) for mix in range(MIXES) for level in LEVELS]
    with ProcessPoolExecutor(min(WORKERS, os.cpu_count() or 1)) as pool:
        rows = list(pool.map(one_week, jobs))
    for steps in (2, 4):
        mine = [r for r in rows if r[0] == steps]
        seconds = [r[4] for r in mine]
        print(
            f"\n{steps}-hour steps, {len(mine)} weeks, median {statistics.median(seconds):.1f} s, "
            f"under 2 s: {sum(s < 2 for s in seconds) / len(mine):.0%}"
        )
        for level in LEVELS:
            here = [r for r in mine if r[1] == level]
            count = {
                s: sum(r[3] == s for r in here) for s in ("possible", "impossible", "not settled")
            }
            print(f"  {level:4.0%}  {count}  median {statistics.median(r[4] for r in here):.1f} s")
    with open("results/speed.csv", "w", newline="") as file:
        csv.writer(file).writerows([("step_hours", "level", "colors", "answer", "seconds"), *rows])


if __name__ == "__main__":
    sys.exit(main())
