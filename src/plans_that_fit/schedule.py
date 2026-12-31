"""Can the shop floor deliver these targets in one week? If not, how close can it get?

Each machine follows a path through the week. At every step it is ready for one color, and it can
wait, run a batch of that color, or clean and become ready for another. Writing it as a path means
a machine can never do two things at once, and cleaning is never skipped.
"""

import math
import time
from dataclasses import dataclass, replace

import pyomo.environ as pyo

from .plant import Plant
from .solver import solve

LITERS = 1000  # the model works in thousands of liters, which suits the solver better
LONG_WEEK = 40  # steps. Above this, trying a coarser clock first saves time
GAP = 0.01  # "how close" answers stop within 1% of the best possible


@dataclass(frozen=True)
class Batch:
    machine: str
    product: str
    start: float  # hours from the start of the week
    end: float
    liters: float


@dataclass(frozen=True)
class Week:
    status: str  # "possible", "impossible" or "not settled"
    tasks: list[Batch]  # the best schedule found. Empty when there is none
    shortfall: dict[str, float] | None  # liters missing by product. None when we did not look
    best_proven: bool  # True when no schedule falls short by meaningfully less
    seconds: float


def schedule(
    plant: Plant,
    targets: dict[str, float],
    time_limit: float = 60,
    closest: bool = True,
    tidy: bool = False,
) -> Week:
    """Try to meet weekly targets, in liters.

    With `closest`, targets that cannot be met also get the schedule with the least costly
    shortfall. `time_limit` is in seconds and applies to each of the two questions, so a call can
    take about twice as long. With `tidy`, a week that can be done is solved once more, for up to
    `time_limit`, to use fewer batches and start them earlier. The answer itself never changes.
    """
    targets = plant.check_targets(targets)
    began = time.perf_counter()
    status, tasks, proven = _can_it_be_done(plant, targets, time_limit)

    if status == "possible" and tidy:
        tasks = _tidy(plant, targets, time_limit, tasks) or tasks

    if status != "possible" and closest:
        tasks, proven = _how_close(plant, targets, time_limit)
        if (
            status == "not settled"
            and tasks
            and not any(_shortfall(plant, targets, tasks).values())
        ):
            status, proven = "possible", True  # the second question found a full answer

    shortfall = _shortfall(plant, targets, tasks) if status == "possible" or closest else None
    return Week(status, tasks, shortfall, proven, time.perf_counter() - began)


def _can_it_be_done(plant, targets, time_limit):
    """Look for any schedule that meets every target."""
    # A schedule found on a coarser clock also works on the real one. Finding none proves nothing.
    coarse = _coarser(plant)
    if coarse is not plant:
        easier = build(coarse, targets, allow_shortfall=False)
        _skip_slow_cleans(coarse, easier)
        if solve(easier, time_limit / 4).status == "found":
            return "possible", _onto(plant, _read(coarse, easier)), True
        time_limit *= 3 / 4

    model = build(plant, targets, allow_shortfall=False)

    # First look only at schedules that clean in the quicker direction, such as light to dark.
    # Finding one settles the question. Finding none proves nothing, so the full model follows.
    skipped = _skip_slow_cleans(plant, model)
    answer = solve(model, time_limit / 2)
    if answer.status != "found":
        for change in skipped:
            change.unfix()
        answer = solve(model, time_limit / 2)
    if answer.status == "found":
        return "possible", _read(plant, model), True
    return answer.status, [], False


def _tidy(plant, targets, time_limit, tasks):
    """Look for a schedule a person would prefer: no spare batches, no needless waiting."""
    model = build(plant, targets, allow_shortfall=False)
    _skip_slow_cleans(plant, model)
    model.goal.deactivate()
    model.neat = pyo.Objective(
        expr=sum(batch * (1 + k / plant.steps) for (_, _, k), batch in model.x.items())
    )
    fits = _start_from(model, plant, tasks)
    answer = solve(model, time_limit, gap=GAP, start=fits)
    return _read(plant, model) if answer.status == "found" else []


def _coarser(plant):
    """The same plant with steps twice as long and every time rounded up, or the plant itself.

    Rounding up only makes the week harder, so whatever this plant can do, the real one can too.
    """
    if plant.steps <= LONG_WEEK or plant.steps % 2:
        return plant
    step = 2 * plant.step_hours

    def up(hours):
        return step * math.ceil(hours / step - 1e-9)

    return replace(
        plant,
        step_hours=step,
        machines={j: replace(m, hours=up(m.hours)) for j, m in plant.machines.items()},
        cleaning_hours={pair: up(hours) for pair, hours in plant.cleaning_hours.items()},
    )


def _onto(plant, tasks):
    """Move a schedule from the coarser plant to the real one, whose batches may be shorter.

    Mixing keeps its end and filling keeps its start, so paint enters and leaves the tanks at the
    same moments as before.
    """
    moved = []
    for t in tasks:
        machine = plant.machines[t.machine]
        start = t.end - machine.hours if machine.job == "mix" else t.start
        moved.append(replace(t, start=start, end=start + machine.hours))
    return sorted(moved, key=lambda t: (t.start, t.machine))


def _how_close(plant, targets, time_limit):
    """Find the schedule with the least costly shortfall. Returns its batches, and if it is proven.

    A quick sum says what the filling line could do at best. We ask for that much, less a few hours
    of slack, and keep halving the slack while the answer is yes. Each question is "can this be
    done?", which is far quicker to settle than "what is the best we can do?", and quicker still
    on a coarser clock.
    """
    ends = time.perf_counter() + time_limit
    coarse = _coarser(plant)
    bound, _ = _best_on_paper(plant, targets, 0)
    best_value, best_tasks = float("inf"), []

    def good_enough():
        return bool(best_tasks) and best_value - bound <= GAP * best_value + 1e-3

    works, fails, slack = None, -1, 4  # slack is counted in filling batches
    while time.perf_counter() < ends - time_limit * 0.6 and not good_enough():
        _, less = _best_on_paper(coarse, targets, slack)
        easier = build(coarse, less, allow_shortfall=False)
        _skip_slow_cleans(coarse, easier)
        if solve(easier, time_limit / 5).status == "found":
            tasks = _onto(plant, _read(coarse, easier))
            value = _cost_of_shortfall(plant, targets, tasks)
            if value < best_value:
                best_value, best_tasks = value, tasks
            works = slack
        else:
            fails = slack
        if works is None:
            slack *= 2
        elif works - fails <= 1:
            break
        else:
            slack = (works + fails) // 2

    # Then the full question, starting from the best schedule so far: on the coarser clock for most
    # of the time left, and on the real one to finish.
    for clock, until in ((coarse, ends - time_limit * 0.15), (plant, ends)):
        if good_enough() or (clock is plant and until < ends):
            continue
        model = build(clock, targets, allow_shortfall=True)
        fits = _start_from(model, clock, best_tasks)
        answer = solve(model, max(until - time.perf_counter(), 1), gap=GAP, start=fits)
        if answer.status == "found":
            tasks = _onto(plant, _read(clock, model))
            value = _cost_of_shortfall(plant, targets, tasks)
            if value < best_value:
                best_value, best_tasks = value, tasks
        if clock is plant and answer.bound is not None:
            bound = max(bound, answer.bound)  # only the real plant can say what is impossible
    return best_tasks, good_enough()


def _start_from(model, plant, tasks):
    """Give the solver a schedule to improve. Returns False if there is none, or it does not fit."""
    for batch in model.x.values():
        batch.set_value(0)
    for t in tasks:
        machine = plant.machines[t.machine]
        # Undo `_onto`: on a coarser clock, a mix starts earlier and still ends at the same time.
        start = t.end - machine.hours if machine.job == "mix" else t.start
        k = start / plant.step_hours
        if k != int(k) or (t.product, t.machine, int(k)) not in model.x:
            return False
        model.x[t.product, t.machine, int(k)].set_value(1)
    return bool(tasks)


def _best_on_paper(plant, targets, slack):
    """The least costly shortfall if filling and its cleaning were all that mattered.

    No real schedule can beat this with zero slack. `slack` removes that many filling batches.
    Returns the cost and the liters of each product.
    """
    products = list(plant.products)
    fillers = [j for j, machine in plant.machines.items() if machine.job == "fill"]
    first_mix = min(machine.hours for machine in plant.machines.values() if machine.job == "mix")
    clean = min((h for (p, q), h in plant.cleaning_hours.items() if p != q), default=0)
    batch = min(plant.machines[j].hours for j in fillers)

    m = pyo.ConcreteModel()
    m.n = pyo.Var(products, fillers, domain=pyo.NonNegativeIntegers)  # filling batches
    m.made = pyo.Var(products, domain=pyo.Binary)
    m.liters = pyo.Var(products, domain=pyo.NonNegativeReals)
    m.short = pyo.Var(products, domain=pyo.NonNegativeReals)
    m.limits = pyo.ConstraintList()
    for p in products:
        m.limits.add(m.liters[p] + m.short[p] == targets[p] / LITERS)
        m.limits.add(m.liters[p] <= targets[p] / LITERS * m.made[p])
        m.limits.add(
            m.liters[p] <= sum(plant.machines[j].largest / LITERS * m.n[p, j] for j in fillers)
        )
    filling = sum(plant.machines[j].hours * m.n[p, j] for p in products for j in fillers)
    cleaning = clean * (sum(m.made[p] for p in products) - len(fillers))
    hours = len(fillers) * (plant.week_hours - first_mix) - slack * batch
    m.limits.add(filling + cleaning <= max(hours, 0))
    m.goal = pyo.Objective(expr=sum(plant.products[p].late * m.short[p] for p in products))
    answer = solve(m, 10, gap=0)
    if answer.status != "found":
        return 0.0, dict.fromkeys(products, 0.0)
    return answer.bound, {p: max(m.liters[p].value, 0) * LITERS for p in products}


def _cost_of_shortfall(plant, targets, tasks):
    missing = _shortfall(plant, targets, tasks)
    return sum(plant.products[p].late * liters / LITERS for p, liters in missing.items())


def _skip_slow_cleans(plant, model):
    skipped = []
    for (before, after, _, _), change in model.change.items():
        slower = plant.cleaning_hours[before, after] > plant.cleaning_hours[after, before]
        if slower and not change.fixed:
            change.fix(0)
            skipped.append(change)
    return skipped


def build(plant: Plant, targets: dict[str, float], allow_shortfall: bool) -> pyo.ConcreteModel:
    """Build the one-week model. Names follow docs/METHOD.md."""
    products, machines, steps = list(plant.products), plant.machines, plant.steps
    length = {j: plant.in_steps(machine.hours) for j, machine in machines.items()}
    clean = {pair: plant.in_steps(hours) for pair, hours in plant.cleaning_hours.items()}
    starts = [(p, j, k) for p in products for j in machines for k in range(steps - length[j] + 1)]

    m = pyo.ConcreteModel()
    m.x = pyo.Var(starts, domain=pyo.Binary)  # a batch of p starts on j at step k
    m.b = pyo.Var(starts, domain=pyo.NonNegativeReals)  # its size
    m.s = pyo.Var(products, range(steps + 1), bounds=(0, plant.tank_liters / LITERS))  # in tanks
    m.short = pyo.Var(products, domain=pyo.NonNegativeReals)
    m.wait = pyo.Var(products, list(machines), range(steps), bounds=(0, 1))
    changes = [
        (p, q, j, k)
        for (p, q), taken in clean.items()
        if p != q
        for j in machines
        for k in range(steps - taken + 1)
    ]
    m.change = pyo.Var(changes, bounds=(0, 1))  # j starts cleaning from p to q at step k
    m.first = pyo.Var(products, list(machines), bounds=(0, 1))  # color j is ready for on Monday

    # Every machine starts the week ready for one color.
    m.one_first = pyo.Constraint(
        list(machines), rule=lambda m, j: sum(m.first[p, j] for p in products) == 1
    )

    # At each step, a machine ready for p goes on to wait, run p, or clean.
    def path(m, p, j, k):
        arrive = m.first[p, j] if k == 0 else m.wait[p, j, k - 1]
        if k - length[j] >= 0:
            arrive += m.x[p, j, k - length[j]]
        leave = m.x[p, j, k] if (p, j, k) in m.x else 0  # noqa: SIM401 (Pyomo has no .get)
        leave += m.wait[p, j, k]
        for q in products:
            if q == p:
                continue
            if (q, p, j, k - clean[q, p]) in m.change:
                arrive += m.change[q, p, j, k - clean[q, p]]
            if (p, q, j, k) in m.change:
                leave += m.change[p, q, j, k]
        return arrive == leave

    m.path = pyo.Constraint(products, list(machines), range(steps), rule=path)

    # A batch is within the machine's size limits, or not made at all.
    m.smallest = pyo.Constraint(
        starts, rule=lambda m, p, j, k: m.b[p, j, k] >= machines[j].smallest / LITERS * m.x[p, j, k]
    )
    m.largest = pyo.Constraint(
        starts, rule=lambda m, p, j, k: m.b[p, j, k] <= machines[j].largest / LITERS * m.x[p, j, k]
    )

    # Mixing adds paint to the tank when it ends. Filling takes paint when it starts.
    def tank(m, p, k):
        level = m.s[p, k - 1] if k > 0 else 0
        for j, machine in machines.items():
            if machine.job == "mix" and (p, j, k - length[j]) in m.b:
                level += m.b[p, j, k - length[j]]
            if machine.job == "fill" and (p, j, k) in m.b:
                level -= m.b[p, j, k]
        return m.s[p, k] == level

    m.tank = pyo.Constraint(products, range(steps + 1), rule=tank)

    # Filled cans plus any shortfall reach the target.
    fillers = [j for j, machine in machines.items() if machine.job == "fill"]

    def reach(m, p):
        filled = sum(m.b[p, j, k] for j in fillers for k in range(steps - length[j] + 1))
        return filled + m.short[p] >= targets[p] / LITERS

    m.reach = pyo.Constraint(products, rule=reach)

    # Fill no more than was asked for, except to reach the smallest batch the line can run.
    smallest_fill = min(machines[j].smallest for j in fillers) / LITERS

    def no_extra(m, p):
        filled = sum(m.b[p, j, k] for j in fillers for k in range(steps - length[j] + 1))
        return filled <= (max(targets[p] / LITERS, smallest_fill) if targets[p] > 0 else 0)

    m.no_extra = pyo.Constraint(products, rule=no_extra)

    if allow_shortfall:
        # Same fact as `reached` below, for weeks where a color may be dropped altogether.
        m.made = pyo.Var(products, bounds=(0, 1))

        def made(m, p, j, k):
            return m.x[p, j, k] <= m.made[p]

        def reached_if_made(m, p, job):
            group = [j for j, machine in machines.items() if machine.job == job]
            cleaned_for = sum(m.change[i] for i in changes if i[1] == p and i[2] in group)
            return sum(m.first[p, j] for j in group) + cleaned_for >= m.made[p]

        m.only_if_made = pyo.Constraint([i for i in starts if i[1] in fillers], rule=made)
        m.reached_if_made = pyo.Constraint(products, ("mix", "fill"), rule=reached_if_made)

    # Two facts that follow from the rules above. They change no answer, but they save the solver
    # from exploring impossible mixtures such as a quarter of a clean.
    if not allow_shortfall:
        needed = [p for p in products if targets[p] > 0]
        jobs = ("mix", "fill")

        # A target needs at least this many batches, and part of a batch does not exist.
        def enough_batches(m, p, job):
            group = [j for j, machine in machines.items() if machine.job == job]
            largest = max(machines[j].largest for j in group)
            started = sum(m.x[p, j, k] for j in group for k in range(steps - length[j] + 1))
            return started >= math.ceil(targets[p] / largest - 1e-9)

        m.enough_batches = pyo.Constraint(needed, jobs, rule=enough_batches)

        # Every color we make must be the first one on some machine, or be cleaned for.
        def reached(m, p, job):
            group = [j for j, machine in machines.items() if machine.job == job]
            cleaned_for = sum(m.change[i] for i in changes if i[1] == p and i[2] in group)
            return sum(m.first[p, j] for j in group) + cleaned_for >= 1

        m.reached = pyo.Constraint(needed, jobs, rule=reached)

    if allow_shortfall:
        m.goal = pyo.Objective(expr=sum(plant.products[p].late * m.short[p] for p in products))
    else:
        m.short.fix(0)
        _rule_out(plant, targets, m)
        m.goal = pyo.Objective(expr=0)
    return m


def _rule_out(plant, targets, m):
    """Remove choices that no schedule meeting every target could use. This changes no answer.

    The solver would find these out by itself, but only after a long search when a week is nearly
    full.
    """
    needed = [p for p in plant.products if targets[p] > 0]
    clean = plant.cleaning_hours

    # A color nobody asked for only takes time, unless cleaning in two stages were quicker.
    direct_is_quickest = all(
        clean[p, q] <= clean[p, r] + clean[r, q]
        for p in plant.products
        for q in plant.products
        for r in plant.products
    )
    if direct_is_quickest and needed:
        for (p, _, _), batch in m.x.items():
            if p not in needed:
                batch.fix(0)
        for (p, _), first in m.first.items():
            if p not in needed:
                first.fix(0)
        for (p, q, _, _), change in m.change.items():
            if p not in needed or q not in needed:
                change.fix(0)

    # Count the hours a lone filling line must spend: waiting for the first mix, filling, and the
    # quickest cleans. A clean that needs more than the hours left over cannot happen.
    fillers = [j for j, machine in plant.machines.items() if machine.job == "fill"]
    if len(fillers) != 1 or len(needed) < 2:
        return
    line = plant.machines[fillers[0]]
    quickest = min(hours for (p, q), hours in clean.items() if p != q)
    first_mix = min(machine.hours for machine in plant.machines.values() if machine.job == "mix")
    batches = sum(math.ceil(targets[p] / line.largest - 1e-9) for p in needed)
    spare = plant.week_hours - first_mix - batches * line.hours - quickest * (len(needed) - 1)
    for (p, q, j, _), change in m.change.items():
        if j == fillers[0] and clean[p, q] - quickest > spare + 1e-9:
            change.fix(0)


def _read(plant: Plant, m: pyo.ConcreteModel) -> list[Batch]:
    tasks = []
    for (p, j, k), chosen in m.x.items():
        if chosen.value > 0.5:
            start = k * plant.step_hours
            liters = round(m.b[p, j, k].value * LITERS, 3)
            tasks.append(Batch(j, p, start, start + plant.machines[j].hours, liters))
    return sorted(tasks, key=lambda task: (task.start, task.machine))


def _shortfall(plant: Plant, targets: dict[str, float], tasks: list[Batch]) -> dict[str, float]:
    missing = dict(targets)
    for t in tasks:
        if plant.machines[t.machine].job == "fill":
            missing[t.product] -= t.liters
    # Less than a tenth of a liter is solver rounding.
    return {p: round(liters, 1) if liters > 0.1 else 0.0 for p, liters in missing.items()}
