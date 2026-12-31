"""How good are the "how close can we get?" answers for weeks that ask too much?

python experiments/closest.py
"""

import csv
from concurrent.futures import ProcessPoolExecutor

import plans_that_fit as ptf

WEEKS = [
    {"White": 30000, "Yellow": 25000, "Blue": 25000, "Charcoal": 25000},
    {"White": 50000, "Blue": 40000, "Charcoal": 25000},
    {"White": 40000, "Yellow": 20000, "Blue": 30000, "Charcoal": 20000},
    {"White": 70000, "Charcoal": 55000},
]


def one_week(job):
    targets, limit = job
    plant = ptf.load_plant("data/plant.toml")
    week = ptf.schedule(plant, targets, time_limit=limit)
    assert not ptf.audit(plant, week.tasks)
    return sum(targets.values()), limit, round(sum(week.shortfall.values())), week.best_proven


if __name__ == "__main__":
    with ProcessPoolExecutor(8) as pool:
        rows = list(pool.map(one_week, [(week, limit) for week in WEEKS for limit in (10, 40)]))
    header = ("asked_liters", "time_limit", "short_liters", "best_proven")
    with open("results/closest.csv", "w", newline="") as file:
        csv.writer(file).writerows([header, *rows])
    for row in rows:
        print(dict(zip(header, row, strict=True)))
