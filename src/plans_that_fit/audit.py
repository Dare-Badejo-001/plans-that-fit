"""A second opinion on a schedule.

This replays the batches one by one and checks every rule of the plant with plain arithmetic. It
shares no code with the scheduling model, so a mistake there should show up here.
"""

from itertools import pairwise

from .plant import Plant

SLACK = 0.1  # liters of rounding we accept


def audit(plant: Plant, tasks: list, targets: dict[str, float] | None = None) -> list[str]:
    """Return every rule a schedule breaks, in plain words. An empty list means it is sound.

    With `targets`, also report any product that falls short.
    """
    problems = []
    for t in tasks:
        name = f"{t.machine}, {t.product} at hour {t.start:g}"
        machine = plant.machines[t.machine]
        if abs(t.end - t.start - machine.hours) > 1e-6:
            problems.append(f"{name}: takes {t.end - t.start:g} hours, not {machine.hours:g}")
        if t.start < 0 or t.end > plant.week_hours:
            problems.append(f"{name}: runs outside the week")
        if not machine.smallest - SLACK <= t.liters <= machine.largest + SLACK:
            problems.append(f"{name}: {t.liters:g} liters is outside the machine's limits")

    for machine in plant.machines:
        mine = sorted((t for t in tasks if t.machine == machine), key=lambda t: t.start)
        for before, after in pairwise(mine):
            needed = plant.cleaning_hours[before.product, after.product]
            if after.start - before.end < needed - 1e-6:
                problems.append(
                    f"{machine}: {before.product} ends at hour {before.end:g} and {after.product} "
                    f"starts at {after.start:g}, but cleaning needs {needed:g} hours"
                )

    for product in plant.products:
        moves = []  # (hour, liters into the tank)
        filled = 0.0
        for t in tasks:
            if t.product != product:
                continue
            if plant.machines[t.machine].job == "mix":
                moves.append((t.end, t.liters))
            else:
                moves.append((t.start, -t.liters))
                filled += t.liters
        level = 0.0
        for hour in sorted({hour for hour, _ in moves}):
            level += sum(liters for when, liters in moves if when == hour)
            if level < -SLACK:
                problems.append(f"{product} tank: {-level:g} liters short at hour {hour:g}")
            if level > plant.tank_liters + SLACK:
                problems.append(f"{product} tank: overflows at hour {hour:g} with {level:g} liters")
        if targets and filled < targets.get(product, 0) - SLACK:
            problems.append(f"{product}: {targets[product] - filled:g} liters below target")
    return problems
