"""Decide how much of each product to make each week."""

from dataclasses import dataclass

import pyomo.environ as pyo

from .demand import Weekly
from .limit import Limit
from .plant import Plant
from .schedule import Batch, _read, _start_from, build
from .solver import solve

LITERS = 1000  # the model works in thousands of liters


@dataclass(frozen=True)
class Plan:
    limit: Limit
    production: Weekly  # liters to make, week by week
    cost: float  # what the plan promises to cost


def _planning_model(plant: Plant, demand: Weekly) -> pyo.ConcreteModel:
    """Production, stock and late orders at the lowest cost, with nothing yet to limit a week."""
    products, weeks = list(plant.products), range(len(demand))
    demand = [plant.check_targets(week) for week in demand]

    m = pyo.ConcreteModel()
    m.P = pyo.Var(products, weeks, domain=pyo.NonNegativeReals)  # made
    m.I = pyo.Var(products, weeks, domain=pyo.NonNegativeReals)  # in stock at the week's end
    m.B = pyo.Var(products, weeks, domain=pyo.NonNegativeReals)  # late at the week's end

    # Stock less late orders changes by what we make and what is ordered.
    def balance(m, p, t):
        before = m.I[p, t - 1] - m.B[p, t - 1] if t > 0 else 0
        return m.I[p, t] - m.B[p, t] == before + m.P[p, t] - demand[t][p] / LITERS

    m.balance = pyo.Constraint(products, weeks, rule=balance)

    m.cost = pyo.Objective(
        expr=sum(
            plant.products[p].make * m.P[p, t]
            + plant.products[p].hold * m.I[p, t]
            + plant.products[p].late * m.B[p, t]
            for p in products
            for t in weeks
        )
        # Orders still late at the end must be made some day. Without this, the cheapest plan
        # would simply stop producing in the last weeks.
        + sum(plant.products[p].make * m.B[p, weeks[-1]] for p in products)
    )
    return m


def plan(plant: Plant, demand: Weekly, limit: Limit) -> Plan:
    """Find the cheapest plan the limit allows. Starts with no stock and no late orders."""
    products, weeks = list(plant.products), range(len(demand))
    demand = [plant.check_targets(week) for week in demand]
    m = _planning_model(plant, demand)

    # The limit is scaled so that `most` becomes 1, whatever units it came in.
    weight = {p: limit.weights[p] * LITERS / limit.most for p in products}
    per_color = {p: limit.per_color.get(p, 0) / limit.most for p in products}
    charged = [p for p in products if per_color[p] > 0]
    m.made = pyo.Var(charged, weeks, domain=pyo.Binary)  # is this color made at all?

    def within_limit(m, t):
        used = sum(weight[p] * m.P[p, t] for p in products)
        return used + sum(per_color[p] * m.made[p, t] for p in charged) <= 1

    m.limit = pyo.Constraint(weeks, rule=within_limit)

    # No color can use more than a whole week, or more than is ordered in the whole plan.
    ordered = {p: sum(week[p] for week in demand) / LITERS for p in products}
    m.only_if_made = pyo.Constraint(
        charged,
        weeks,
        rule=lambda m, p, t: (
            m.P[p, t]
            <= m.made[p, t]
            * min(ordered[p], (1 - per_color[p]) / weight[p] if weight[p] > 0 else ordered[p])
        ),
    )
    answer = solve(m, 600)
    if answer.status != "found" or not answer.finished:  # half-finished plans would not repeat
        raise RuntimeError(f"The planning model gave no plan: {answer.status}")
    # Amounts under a liter are solver rounding, not a decision to make a color.
    production = [
        {
            p: round(liters, 1) if (liters := m.P[p, t].value * LITERS) >= 1 else 0.0
            for p in products
        }
        for t in weeks
    ]
    return Plan(limit, production, answer.value * LITERS)


@dataclass(frozen=True)
class Reference:
    """The best plan found when planning and scheduling are solved as one problem."""

    production: Weekly
    schedules: list[list[Batch]]  # one real schedule for each week, so every week holds
    cost: float
    at_least: float  # no plan of any kind can cost less than this


def together(
    plant: Plant, demand: Weekly, time_limit: float = 600, start: list[list[Batch]] | None = None
) -> Reference:
    """Plan and schedule every week in one model. Only practical for short plans.

    `start` holds schedules from another method, one per week. The answer is never worse than those.
    """
    products, weeks = list(plant.products), range(len(demand))
    demand = [plant.check_targets(week) for week in demand]
    m = _planning_model(plant, demand)
    ordered = {p: sum(week[p] for week in demand) for p in products}
    fits = start is not None
    floors = []
    for t in weeks:
        floor = build(plant, ordered, allow_shortfall=True)
        for part in (floor.reach, floor.no_extra, floor.goal):
            part.deactivate()  # the plan decides how much to make
        floor.short.fix(0)
        m.add_component(f"week_{t + 1}", floor)
        floors.append(floor)
        if start is not None:
            fits = _start_from(floor, plant, start[t]) and fits

    def deliver(m, p, t):
        batches = floors[t].b.items()
        return m.P[p, t] == sum(
            b for (q, j, _), b in batches if q == p and plant.machines[j].job == "fill"
        )

    m.deliver = pyo.Constraint(products, weeks, rule=deliver)
    answer = solve(m, time_limit, start=fits)
    if answer.status != "found":
        raise RuntimeError(f"No plan found in {time_limit} seconds. Try more time or a start.")
    production = [{p: round(max(m.P[p, t].value, 0) * LITERS, 1) for p in products} for t in weeks]
    at_least = max(_least_cost_on_paper(plant, demand), (answer.bound or 0) * LITERS)
    schedules = [_read(plant, floor) for floor in floors]
    return Reference(production, schedules, answer.value * LITERS, at_least)


def _least_cost_on_paper(plant: Plant, demand: Weekly) -> float:
    """What the plan would cost if filling and its cleaning were all that mattered.

    Counts whole filling batches, the quickest cleans and the wait for the first mix. Mixers, tanks
    and the order of work are ignored, so no real plan can cost less.
    """
    products, weeks = list(plant.products), range(len(demand))
    lines = [machine for machine in plant.machines.values() if machine.job == "fill"]
    first_mix = min(machine.hours for machine in plant.machines.values() if machine.job == "mix")
    clean = min((h for (p, q), h in plant.cleaning_hours.items() if p != q), default=0)
    m = _planning_model(plant, demand)
    m.n = pyo.Var(products, range(len(lines)), weeks, domain=pyo.NonNegativeIntegers)
    m.made = pyo.Var(products, weeks, domain=pyo.Binary)
    m.paper = pyo.ConstraintList()
    for t in weeks:
        for p in products:
            most = sum(line.largest / LITERS * m.n[p, j, t] for j, line in enumerate(lines))
            m.paper.add(m.P[p, t] <= most)
            for j, line in enumerate(lines):
                m.paper.add(m.n[p, j, t] <= plant.week_hours // line.hours * m.made[p, t])
        filling = sum(line.hours * m.n[p, j, t] for p in products for j, line in enumerate(lines))
        cleaning = clean * (sum(m.made[p, t] for p in products) - len(lines))
        m.paper.add(filling + cleaning <= len(lines) * (plant.week_hours - first_mix))
    answer = solve(m, 60)
    return (answer.bound or 0) * LITERS
