"""Try a plan on the shop floor, one week at a time."""

from dataclasses import dataclass

from .demand import Weekly
from .plan import Plan
from .plant import Plant
from .schedule import Week, schedule


@dataclass(frozen=True)
class Result:
    weeks: list[Week]  # what the floor could do with each week's targets
    made: Weekly  # liters really made
    promised_cost: float
    real_cost: float

    @property
    def weeks_held(self) -> int:
        return sum(week.status == "possible" for week in self.weeks)

    @property
    def not_settled(self) -> int:
        """Weeks where time ran out before anyone knew. These count as not held."""
        return sum(week.status == "not settled" for week in self.weeks)


def check(plant: Plant, demand: Weekly, plan: Plan, time_limit: float = 40, run=None) -> Result:
    """Schedule every week of a plan and work out what it would really have cost.

    Nobody replans: each week keeps its planned targets, whatever happened before. That makes the
    weeks independent, so `run` may solve them side by side. It is called like `map`, for example
    with the `map` of a process pool.
    """
    jobs = [(plant, targets, time_limit) for targets in plan.production]
    weeks = list((run or map)(floor, jobs))
    made = [
        {p: targets[p] - week.shortfall[p] for p in plant.products}
        for targets, week in zip(plan.production, weeks, strict=True)
    ]
    return Result(weeks, made, plan.cost, cost_of(plant, demand, made))


def floor(job) -> Week:
    """One week on the shop floor. If no schedule was found in time, nothing gets made."""
    plant, targets, time_limit = job
    week = schedule(plant, targets, time_limit)
    if week.shortfall is None:
        raise RuntimeError("No schedule was looked for.")
    return week


def cost_of(plant: Plant, demand: Weekly, made: Weekly) -> float:
    """The cost of really making these amounts, by the same rules as the planning model."""
    total = 0.0
    for name, product in plant.products.items():
        balance = 0.0  # stock when positive, late orders when negative
        for ordered, week in zip(demand, made, strict=True):
            balance += week[name] - ordered.get(name, 0)
            total += product.make * week[name]
            total += product.hold * max(balance, 0) + product.late * max(-balance, 0)
        total += product.make * max(-balance, 0)  # still to be made
    return total
