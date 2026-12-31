"""Limits a planner can put on one week's production."""

from dataclasses import dataclass, field, replace

import numpy as np
import pyomo.environ as pyo

from .plant import Plant
from .solver import solve

FORMS = ("line", "line + colors")


@dataclass(frozen=True)
class Limit:
    """A week is allowed when what it uses adds up to no more than `most`.

    Each liter uses `weights`, and each color made at all also uses `per_color`.
    """

    name: str
    weights: dict[str, float]
    most: float
    per_color: dict[str, float] = field(default_factory=dict)

    def used(self, liters: dict[str, float]) -> float:
        return sum(
            self.weights[p] * amount + (self.per_color.get(p, 0) if amount > 0 else 0)
            for p, amount in liters.items()
        )

    def allows(self, liters: dict[str, float]) -> bool:
        return self.used(liters) <= self.most * (1 + 1e-6)

    def with_margin(self, margin: float) -> "Limit":
        """A more cautious copy. 0.05 allows 95% of what this limit allows."""
        if not -1 < margin < 1:
            raise ValueError(f"The margin is {margin}. It must be between -1 and 1.")
        return replace(self, name=f"{self.name}, margin {margin:g}", most=self.most * (1 - margin))

    def report(self, labels) -> dict[str, float]:
        """How often this limit is wrong about weeks with known answers."""
        targets, possible = labels.settled()
        allowed = np.array(
            [self.allows(dict(zip(labels.products, row, strict=True))) for row in targets]
        )
        return {
            "false_promises": _share(allowed & ~possible, allowed),
            "missed_chances": _share(~allowed & possible, possible),
            "right": float((allowed == possible).mean()),
            "weeks": len(targets),
            "not_settled": labels.not_settled,
        }


def _share(part, whole) -> float:
    return float(part.sum() / whole.sum()) if whole.any() else 0.0


def rough_capacity(plant: Plant) -> float:
    """Liters a week if machines ran full batches without a pause and never needed cleaning."""
    return min(
        sum(
            machine.largest * plant.week_hours / machine.hours
            for machine in plant.machines.values()
            if machine.job == job
        )
        for job in ("mix", "fill")
    )


def rough_limit(plant: Plant) -> Limit:
    """Add up the machine hours, and hope."""
    return Limit("Rough capacity", dict.fromkeys(plant.products, 1.0), rough_capacity(plant))


def factor_limit(plant: Plant, factor: float) -> Limit:
    """Rough capacity with a safety factor, such as 0.85."""
    if not 0 < factor <= 1:
        raise ValueError(f"The safety factor is {factor}. It must be above 0 and at most 1.")
    return Limit(
        f"{factor:.0%} of rough capacity",
        dict.fromkeys(plant.products, 1.0),
        factor * rough_capacity(plant),
    )


def learn_limit(labels, form: str = "line + colors", margin: float = 0.0) -> Limit:
    """Learn a limit from weeks the shop floor has answered.

    Finds the line that best separates possible weeks from impossible ones, as a support vector
    machine does. Weights may not be negative, because asking for more never makes a week easier.
    """
    if form not in FORMS:
        raise ValueError(f"Unknown form {form!r}. Choose from {', '.join(FORMS)}.")
    targets, possible = labels.settled()
    if possible.all() or not possible.any():
        raise ValueError(
            "Every week has the same answer, so there is nothing to learn. "
            "Sample a wider range of weeks."
        )
    size = targets / labels.capacity
    made = (targets > 0).astype(float)
    products, weeks = range(len(labels.products)), range(len(targets))

    m = pyo.ConcreteModel()
    m.w = pyo.Var(products, domain=pyo.NonNegativeReals)
    m.v = pyo.Var(products, domain=pyo.NonNegativeReals)
    m.c = pyo.Var()
    m.wrong = pyo.Var(weeks, domain=pyo.NonNegativeReals)  # how far week i is on the wrong side
    if form == "line":
        m.v.fix(0)

    def separate(m, i):
        room = m.c - sum(size[i, p] * m.w[p] + made[i, p] * m.v[p] for p in products)
        return (room if possible[i] else -room) >= 1 - m.wrong[i]

    m.separate = pyo.Constraint(weeks, rule=separate)
    # The small second part prefers a wide gap between the two groups when several lines fit.
    m.goal = pyo.Objective(
        expr=sum(m.wrong[i] for i in weeks) + 0.01 * sum(m.w[p] + m.v[p] for p in products)
    )
    answer = solve(m, 300)
    if answer.status != "found" or not answer.finished or m.c.value <= 0:
        raise RuntimeError("No sensible limit could be learned from these weeks.")

    # Scale so that a full week uses exactly 1. A margin of 0.05 then means 5% of a week.
    c = m.c.value
    limit = Limit(
        f"Learned, {form}",
        {p: max(m.w[n].value, 0) / c / labels.capacity for n, p in enumerate(labels.products)},
        1.0,
        {p: max(m.v[n].value, 0) / c for n, p in enumerate(labels.products)}
        if form == "line + colors"
        else {},
    )
    return limit.with_margin(margin) if margin else limit
