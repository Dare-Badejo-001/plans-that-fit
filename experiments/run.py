"""The full comparison, from one command. Follows docs/EXPERIMENTS.md.

    python experiments/run.py              about a night, eight weeks at a time
    python experiments/run.py --rehearse   a few minutes, on demand sets used up in step 2

Every week the shop floor answers is saved at once, so a run that stops can be started again and
carries on where it was.
"""

import csv
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path

from labels import load

import plans_that_fit as ptf
from plans_that_fit.audit import audit
from plans_that_fit.check import cost_of
from plans_that_fit.sample import _settings
from plans_that_fit.schedule import _best_on_paper

WORKERS = 8
FIRST_TRY, SECOND_TRY = 20, 40  # seconds for each of the two questions about a week


@dataclass(frozen=True)
class Setup:
    folder: str = "results"
    weeks: int = 12
    cleaning: tuple = (0, 0.5, 1, 2)
    tuning_levels: tuple = ("tight", "overloaded")
    tuning_seeds: tuple = (301, 302, 303, 304)
    test_levels: tuple = ("comfortable", "tight", "overloaded")
    test_seeds: tuple = tuple(range(401, 411))
    factors: tuple = (0.80, 0.85, 0.90, 0.95, 1.00)
    margins: tuple = (-0.10, -0.05, 0.0, 0.05, 0.10)
    reference_weeks: int = 4
    reference_seeds: tuple = (501, 502, 503)
    reference_seconds: int = 600


REHEARSAL = Setup(
    folder="results/rehearsal",
    weeks=2,
    cleaning=(1, 2),
    tuning_seeds=(9001,),
    test_seeds=(9002,),
    factors=(0.80, 0.90),
    margins=(0.0, 0.05),
    reference_weeks=2,
    reference_seeds=(9003,),
    reference_seconds=30,
)


class Floor:
    """Every week the shop floor has answered at one cleaning time, kept in a file."""

    def __init__(self, folder: str, times: float):
        self.plant = ptf.load_plant("data/plant.toml", cleaning_times=times)
        self.path = Path(folder) / "floor" / f"cleaning-{times}.jsonl"
        settings = {**_settings(self.plant, 0, 0), "seconds": [FIRST_TRY, SECOND_TRY]}
        self.answers = {}
        if self.path.exists():
            first, *rest = self.path.read_text().splitlines()
            if json.loads(first) != settings:
                raise SystemExit(
                    f"{self.path} was made with other settings. Move it to start over."
                )
            for line in rest:
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue  # the last line of a run that was cut off
                self.answers[tuple(row["targets"])] = row
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(settings) + "\n")

    def key(self, targets):
        return tuple(targets[p] for p in self.plant.products)

    def add(self, row):
        self.answers[tuple(row["targets"])] = row
        with open(self.path, "a") as file:
            file.write("\n" + json.dumps(row))

    def result(self, demand, plan):
        """What a plan really does on this floor."""
        rows = [self.answers[self.key(targets)] for targets in plan.production]
        products = list(self.plant.products)
        made = [
            {p: t - s for p, t, s in zip(products, r["targets"], r["short"], strict=True)}
            for r in rows
        ]
        at_best = [dict(zip(products, r["at_best"], strict=True)) for r in rows]
        near = [sum(r["short"]) <= 0.01 * sum(r["targets"]) for r in rows]
        return {
            "weeks": len(rows),
            "weeks_held": sum(r["status"] == "possible" for r in rows),
            "held_within_1_percent": sum(near),
            "not_settled": sum(r["status"] == "not settled" for r in rows),
            "colors_per_week": round(
                sum(sum(t > 0 for t in r["targets"]) for r in rows) / len(rows), 2
            ),
            "promised_cost": round(plan.cost),
            "real_cost": round(cost_of(self.plant, demand, made)),
            "real_cost_at_best": round(cost_of(self.plant, demand, at_best)),
        }

    def schedules(self, plan):
        machines, products = list(self.plant.machines), list(self.plant.products)
        return [
            [
                ptf.Batch(
                    machines[j],
                    products[p],
                    start,
                    start + self.plant.machines[machines[j]].hours,
                    liters,
                )
                for j, p, start, liters in self.answers[self.key(targets)]["tasks"]
            ]
            for targets in plan.production
        ]


def settle(plant, targets):
    """Everything we need to know about one week. Each schedule gets a second opinion."""
    week = ptf.schedule(plant, targets, FIRST_TRY)
    seconds = week.seconds
    if week.status == "not settled":
        week = ptf.schedule(plant, targets, SECOND_TRY)
        seconds += week.seconds
    if problems := audit(plant, week.tasks, targets if week.status == "possible" else None):
        raise RuntimeError(f"The schedule for {targets} breaks a rule: {problems}")
    if week.status == "possible" or week.best_proven:
        at_best = {p: targets[p] - week.shortfall[p] for p in targets}
    elif week.status == "not settled":
        at_best = targets
    else:
        at_best = _best_on_paper(plant, targets, 0)[1]
    machines, products = list(plant.machines), list(plant.products)
    return {
        "targets": [targets[p] for p in products],
        "status": week.status,
        "short": [week.shortfall[p] for p in products],
        "at_best": [round(at_best[p], 1) for p in products],
        "proven": week.best_proven,
        "seconds": round(seconds, 1),
        "tasks": [
            [machines.index(t.machine), products.index(t.product), t.start, t.liters]
            for t in week.tasks
        ],
    }


def make_plan(job):
    """One plan, and how long it took."""
    plant, demand, limit = job
    began = time.perf_counter()
    return ptf.plan(plant, demand, limit), round(time.perf_counter() - began, 2)


def solve_all(pool, floors, wanted, name):
    """Ask about every week that has no answer yet. `wanted` holds (cleaning, plan) pairs."""
    jobs = {}
    for times, plan in wanted:
        for targets in plan.production:
            key = floors[times].key(targets)
            if key not in floors[times].answers:
                jobs[times, key] = targets
    began = time.perf_counter()
    say(f"{name}: {len(jobs)} weeks to solve")
    waiting = {
        pool.submit(settle, floors[times].plant, targets): times
        for (times, _), targets in jobs.items()
    }
    for n, done in enumerate(as_completed(waiting), 1):
        floors[waiting[done]].add(done.result())
        if n % 200 == 0 or n == len(waiting):
            passed = time.perf_counter() - began
            left = passed / n * (len(waiting) - n) / 3600
            say(f"  {n} of {len(waiting)}, about {left:.1f} hours left in this part")


def tune(pool, setup, floors, limits):
    """Pick the setting with the lowest real cost, by the same rule for every method."""
    plans = []
    for times in setup.cleaning:
        plant = floors[times].plant
        for method, values in (
            ("Safety factor", setup.factors),
            ("Learned, line", setup.margins),
            ("Learned, line + colors", setup.margins),
        ):
            for value in values:
                limit = limits[times](method, value)
                for level in setup.tuning_levels:
                    for seed in setup.tuning_seeds:
                        demand = ptf.make_demand(plant, setup.weeks, level, seed)
                        plans.append((times, method, value, demand, (plant, demand, limit)))
    made = pool.map(make_plan, [p[-1] for p in plans])
    plans = [(*p[:-1], plan) for p, (plan, _) in zip(plans, made, strict=True)]
    solve_all(pool, floors, [(p[0], p[-1]) for p in plans], "Tuning")

    totals = {}
    for times, method, value, demand, plan in plans:
        result = floors[times].result(demand, plan)
        total = totals.setdefault((times, method, value), dict.fromkeys(result, 0))
        for name, amount in result.items():
            total[name] += amount
    chosen, rows = {}, []
    for (times, method, value), total in totals.items():
        total["colors_per_week"] = round(
            total["colors_per_week"] / len(setup.tuning_levels) / len(setup.tuning_seeds), 2
        )
        best = chosen.get((times, method))
        if best is None or total["real_cost"] < totals[times, method, best]["real_cost"]:
            chosen[times, method] = value
    for (times, method, value), total in totals.items():
        picked = chosen[times, method] == value
        rows.append(
            {"cleaning": times, "method": method, "value": value, "chosen": picked, **total}
        )
    save(setup, "tuning.csv", rows)
    return chosen


def test(pool, setup, floors, limits, chosen):
    """The comparison itself, plus limits that were set before cleaning time doubled."""
    plans = []
    for times in setup.cleaning:
        tried = [("Rough capacity", limits[times]("Safety factor", 1.0))]
        for method in ("Safety factor", "Learned, line", "Learned, line + colors"):
            tried.append((method, limits[times](method, chosen[times, method])))
            if times == 2 and 1 in setup.cleaning:
                tried.append((f"{method} (stale)", limits[1](method, chosen[1, method])))
        for level in setup.test_levels:
            for seed in setup.test_seeds:
                demand = ptf.make_demand(floors[times].plant, setup.weeks, level, seed)
                for method, limit in tried:
                    job = floors[times].plant, demand, limit
                    plans.append((times, level, seed, method, demand, job))
    made = pool.map(make_plan, [p[-1] for p in plans])
    plans = [(*p[:4], took, p[4], plan) for p, (plan, took) in zip(plans, made, strict=True)]
    solve_all(pool, floors, [(p[0], p[-1]) for p in plans], "Test")
    save(
        setup,
        "comparison.csv",
        [
            {
                "cleaning": times,
                "level": level,
                "seed": seed,
                "method": method,
                "seconds_to_plan": took,
                **floors[times].result(demand, plan),
            }
            for times, level, seed, method, took, demand, plan in plans
        ],
    )


def compare_with_reference(pool, setup, floors, limits, chosen):
    """Short plans, where planning and scheduling can be solved as one problem."""
    cases = {}
    for times in setup.cleaning:
        plant = floors[times].plant
        for level in setup.test_levels:
            for seed in setup.reference_seeds:
                demand = ptf.make_demand(plant, setup.reference_weeks, level, seed)
                plans = {"Rough capacity": ptf.plan(plant, demand, ptf.rough_limit(plant))}
                for method in ("Safety factor", "Learned, line", "Learned, line + colors"):
                    limit = limits[times](method, chosen[times, method])
                    plans[method] = ptf.plan(plant, demand, limit)
                cases[times, level, seed] = demand, plans
    wanted = [(case[0], plan) for case, (_, plans) in cases.items() for plan in plans.values()]
    solve_all(pool, floors, wanted, "Reference, other methods")

    waiting, rows = {}, []
    for case, (demand, plans) in cases.items():
        floor = floors[case[0]]
        results = {method: floor.result(demand, plan) for method, plan in plans.items()}
        best = min(results, key=lambda method: results[method]["real_cost"])
        start = floor.schedules(plans[best])
        job = pool.submit(ptf.together, floor.plant, demand, setup.reference_seconds, start)
        waiting[job] = case, results
    say(f"Reference: {len(waiting)} short plans to solve as one problem")
    for done in as_completed(waiting):
        (times, level, seed), results = waiting[done]
        reference = done.result()
        for targets, tasks in zip(reference.production, reference.schedules, strict=True):
            if problems := audit(floors[times].plant, tasks, targets):
                raise RuntimeError(f"The reference schedule breaks a rule: {problems}")
        for method, result in results.items():
            rows.append(
                {
                    "cleaning": times,
                    "level": level,
                    "seed": seed,
                    "method": method,
                    "real_cost": result["real_cost"],
                    "reference_cost": round(reference.cost),
                    "no_plan_below": round(reference.at_least),
                }
            )
        say(
            f"  cleaning x{times}, {level}, {seed}: best found {reference.cost:,.0f}, "
            f"no plan below {reference.at_least:,.0f}"
        )
    rows.sort(key=lambda row: (row["cleaning"], setup.test_levels.index(row["level"]), row["seed"]))
    save(setup, "reference.csv", rows)


def limits_for(plant, training):
    """A function that gives the limit for a method and its setting."""
    learned = {
        f"Learned, {form}": ptf.learn_limit(training, form) for form in ("line", "line + colors")
    }

    def limit(method, value):
        if method == "Safety factor":
            return ptf.factor_limit(plant, value)
        return learned[method].with_margin(value)

    return limit


def save(setup, name, rows):
    Path(setup.folder).mkdir(parents=True, exist_ok=True)
    with open(Path(setup.folder) / name, "w", newline="") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    say(f"Saved {setup.folder}/{name}")


def say(text):
    print(time.strftime("%H:%M"), text, flush=True)


def main():
    setup = REHEARSAL if "--rehearse" in sys.argv else Setup()
    labels = load()
    floors = {times: Floor(setup.folder, times) for times in setup.cleaning}
    limits = {t: limits_for(floors[t].plant, labels["training", t]) for t in setup.cleaning}
    with ProcessPoolExecutor(WORKERS) as pool:
        chosen = tune(pool, setup, floors, limits)
        say(f"Chosen: {chosen}")
        test(pool, setup, floors, limits, chosen)
        compare_with_reference(pool, setup, floors, limits, chosen)
    say("Done")


if __name__ == "__main__":
    main()
