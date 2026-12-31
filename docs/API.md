# What a user calls

A draft of the public functions. Anything not listed is internal and may change.

```python
import plans_that_fit as ptf

plant = ptf.load_plant("data/plant.toml")

# Can the floor do this week?
week = ptf.schedule(
    plant, targets={"White": 40000, "Yellow": 15000, "Blue": 20000, "Charcoal": 15000}
)
week.status  # "possible", "impossible" or "not settled"
week.shortfall  # liters missing, by product
week.tasks  # what runs where and when
week.best_proven  # False if a smaller shortfall might exist
ptf.audit(plant, week.tasks)  # a second opinion: every rule broken, or nothing

# Learn the limit
labels = ptf.sample(plant, n=2000, seed=1)
limit = ptf.learn_limit(labels, form="line + colors", margin=0.05)
limit.report(ptf.sample(plant, n=1000, seed=2))  # false promises, missed chances

# Plan, then try the plan on the floor
demand = ptf.make_demand(plant, weeks=12, level="tight", seed=3)
plan = ptf.plan(plant, demand, limit=limit)
result = ptf.check(plant, demand, plan)
result.weeks_held
result.not_settled  # weeks where time ran out. These do not count as held
result.real_cost
```

`schedule` also accepts `time_limit` in seconds, `closest=False` to skip looking for the least shortfall, and `tidy=True` for a neater schedule with fewer batches.

Working today: `load_plant`, `schedule`, `audit`, `make_demand`, `rough_limit`, `factor_limit`, `sample`, `learn_limit`, `plan`, `check` and `together`.

## Other limits

```python
ptf.rough_limit(plant)
ptf.factor_limit(plant, 0.85)
```

These work in `ptf.plan(..., limit=...)`, as the learned limit does.

## The reference answer

```python
best = ptf.together(plant, demand, time_limit=600)
best.production  # liters to make, by week and product
best.schedules  # one schedule per week
best.cost
best.at_least  # a cost no plan can beat
```

Only practical for about four weeks. `start` accepts schedules from another plan, one per week, and the answer is then never worse than those.

## Promises

- Amounts are in liters and times in hours, everywhere.
- The same seed and versions give the same samples and demand.
- `schedule` never returns "impossible" because time ran out.
- A wrong product name or a negative amount raises an error that says what to fix.

Solver answers can differ in detail between machines when several schedules are equally good. Status and cost should still agree within the solver's tolerance.
