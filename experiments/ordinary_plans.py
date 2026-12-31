"""How often do ordinary plans break on the shop floor? A first look, before the freeze.

Uses its own demand sets. They are never used again for tuning or for the final test.

    python experiments/ordinary_plans.py
"""

import csv
from concurrent.futures import ProcessPoolExecutor

import plans_that_fit as ptf
from plans_that_fit.charts import draw_plans
from plans_that_fit.check import cost_of, floor
from plans_that_fit.schedule import _best_on_paper

WEEKS = 12
SEEDS = (9001, 9002)  # set aside for this first look
FACTORS = (1.0, 0.9, 0.8)
TIME_LIMIT = 20  # seconds for each of the two questions
SECOND_TRY = 90  # seconds for weeks still in doubt after that
WORKERS = 8


def main():
    plant = ptf.load_plant("data/plant.toml")
    plans = []
    for level in plant.demand.levels:
        for seed in SEEDS:
            demand = ptf.make_demand(plant, WEEKS, level, seed)
            for factor in FACTORS:
                plans.append(
                    (
                        level,
                        seed,
                        factor,
                        demand,
                        ptf.plan(plant, demand, ptf.factor_limit(plant, factor)),
                    )
                )

    # Solve every week of every plan side by side, then hand each plan its own weeks. Different
    # limits often give the same week, which is solved once so that all of them get one answer.
    every = [tuple(targets.items()) for *_, plan in plans for targets in plan.production]
    distinct = list(dict.fromkeys(every))
    with ProcessPoolExecutor(WORKERS) as pool:
        first = pool.map(floor, [(plant, dict(targets), TIME_LIMIT) for targets in distinct])
        answers = dict(zip(distinct, first, strict=True))
        doubtful = [targets for targets, week in answers.items() if week.status == "not settled"]
        print(f"{len(distinct)} different weeks, {len(doubtful)} get a second try", flush=True)
        jobs = [(plant, dict(targets), SECOND_TRY) for targets in doubtful]
        for targets, again in zip(doubtful, pool.map(second_try, jobs), strict=True):
            if again.status != "not settled":
                answers[targets] = again
    solved = [answers[targets] for targets in every]

    weeks, summary = [], []
    for n, (level, seed, factor, demand, plan) in enumerate(plans):
        mine = solved[n * WEEKS : (n + 1) * WEEKS]
        result = ptf.check(plant, demand, plan, run=lambda _, jobs, mine=mine: mine)
        for t, (targets, week) in enumerate(zip(plan.production, mine, strict=True)):
            held = week.status == "possible"
            assert not ptf.audit(plant, week.tasks, targets if held else None)
            weeks.append(
                (
                    level,
                    seed,
                    factor,
                    t + 1,
                    week.status,
                    round(sum(targets.values())),
                    round(sum(week.shortfall.values())),
                    week.best_proven,
                    round(week.seconds, 1),
                )
            )
        summary.append(
            (
                level,
                seed,
                factor,
                result.weeks_held,
                result.not_settled,
                WEEKS,
                round(result.promised_cost),
                round(result.real_cost),
                round(
                    cost_of(
                        plant,
                        demand,
                        [at_best(plant, *w) for w in zip(plan.production, mine, strict=True)],
                    )
                ),
            )
        )

    save(
        "results/ordinary-plans-weeks.csv",
        (
            "level",
            "seed",
            "factor",
            "week",
            "answer",
            "planned_liters",
            "short_liters",
            "best_proven",
            "seconds",
        ),
        weeks,
    )
    save(
        "results/ordinary-plans.csv",
        (
            "level",
            "seed",
            "factor",
            "weeks_held",
            "not_settled",
            "weeks",
            "promised_cost",
            "real_cost",
            "real_cost_at_best",
        ),
        summary,
    )
    for row in summary:
        print(row)
    draw()


def draw():
    """Draw the picture from the saved tables."""
    tables = []
    for path in ("results/ordinary-plans-weeks.csv", "results/ordinary-plans.csv"):
        with open(path) as file:
            tables.append(list(csv.DictReader(file)))
    title = "Ordinary plans hold when demand is comfortable, and break when it is tight"
    draw_plans(*tables, "results/ordinary-plans.png", title)


def second_try(job):
    """Longer, and only the yes or no. If it is a no, find the closest answer as well."""
    plant, targets, limit = job
    week = ptf.schedule(plant, targets, limit, closest=False)
    return floor((plant, targets, limit)) if week.status == "impossible" else week


def at_best(plant, targets, week):
    """The most this week could have made, if every doubt went the plan's way."""
    if week.status == "possible" or week.best_proven:
        return {p: targets[p] - week.shortfall[p] for p in targets}
    if week.status == "not settled":
        return targets
    return _best_on_paper(plant, targets, 0)[1]


def save(path, header, rows):
    with open(path, "w", newline="") as file:
        csv.writer(file).writerows([header, *rows])


if __name__ == "__main__":
    main()
