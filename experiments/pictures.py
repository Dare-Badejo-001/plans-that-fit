"""The lead picture and the caution chart, from saved results. Solves no schedules.

python experiments/pictures.py
"""

import csv
import statistics
from pathlib import Path

from run import Floor, limits_for
from summary import read

import plans_that_fit as ptf
from plans_that_fit.charts import draw_caution, draw_two_plans

PLANS = {
    "Safety factor": "Planned with a tuned safety factor",
    "Learned, line + colors": "Planned with the learned limit",
}
TABLE = Path("results/two-plans.csv")


def middle_set(rows):
    """The test set whose result is closest to the middle one, so nobody picks a flattering one."""
    cost = {(r["seed"], r["method"]): float(r["real_cost"]) for r in rows}
    seeds = list(dict.fromkeys(r["seed"] for r in rows))
    learned, factor = "Learned, line + colors", "Safety factor"
    change = {s: cost[s, learned] / cost[s, factor] - 1 for s in seeds}
    middle = statistics.median(change.values())
    return min(seeds, key=lambda s: abs(change[s] - middle))


def two_plans():
    """What each plan asked for and what the floor made, at tight demand and standard cleaning."""
    from labels import load

    tests = [r for r in read("results/comparison.csv") if r["cleaning"] == "1"]
    seed = middle_set([r for r in tests if r["level"] == "tight"])
    chosen = {
        r["method"]: float(r["value"])
        for r in read("results/tuning.csv")
        if r["cleaning"] == "1" and r["chosen"] == "True"
    }
    floor = Floor("results", 1)
    limits = limits_for(floor.plant, load()["training", 1])
    demand = ptf.make_demand(floor.plant, 12, "tight", int(seed))
    rows = []
    for method in PLANS:
        plan = ptf.plan(floor.plant, demand, limits(method, chosen[method]))
        for week, targets in enumerate(plan.production, 1):
            answer = floor.answers[floor.key(targets)]
            for product, planned, short in zip(
                floor.plant.products, answer["targets"], answer["short"], strict=True
            ):
                rows.append(
                    {
                        "seed": seed,
                        "method": method,
                        "week": week,
                        "product": product,
                        "planned": planned,
                        "made": round(planned - short, 1),
                    }
                )
    with open(TABLE, "w", newline="") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)


def main():
    # The answers for every week are too large to share, so the small table is kept as well.
    if Path("results/floor").exists():
        two_plans()
    rows = read(TABLE)
    draw_two_plans(rows, PLANS, "results/two-plans.png")
    tuning = [r for r in read("results/tuning.csv") if r["cleaning"] == "1"]
    draw_caution(tuning, "results/caution.png")
    print(f"Test set {rows[0]['seed']}")
    for method in PLANS:
        mine = [r for r in rows if r["method"] == method]
        missing = sum(float(r["planned"]) - float(r["made"]) for r in mine)
        colors = sum(float(r["planned"]) > 0 for r in mine) / 12
        print(f"{method}: {missing:,.0f} liters missing, {colors:.1f} colors a week")


if __name__ == "__main__":
    main()
