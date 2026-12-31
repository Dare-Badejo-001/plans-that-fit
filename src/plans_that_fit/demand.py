"""Make invented demand. The same seed always gives the same demand."""

import numpy as np

from .limit import rough_capacity
from .plant import Plant

Weekly = list[dict[str, float]]  # one entry per week: liters of each product


def make_demand(plant: Plant, weeks: int, level: str | float, seed: int) -> Weekly:
    """Demand for each week, in liters rounded to the nearest 100.

    `level` is a name from the plant file, such as "tight", or a share of rough capacity.
    """
    shape = plant.demand
    if isinstance(level, str):
        if level not in shape.levels:
            raise ValueError(f"Unknown level {level!r}. Choose from {', '.join(shape.levels)}.")
        level = shape.levels[level]
    rng = np.random.default_rng(seed)
    week = np.arange(weeks)
    liters = []
    for share in shape.share.values():
        # One slow rise and fall across the plan, starting at a random point, plus weekly noise.
        wave = shape.swing * np.sin(2 * np.pi * (week / weeks + rng.random()))
        noise = shape.noise * rng.standard_normal(weeks)
        liters.append(share * np.maximum(1 + wave + noise, 0))
    liters = np.array(liters)
    liters *= level * rough_capacity(plant) * weeks / liters.sum()  # hit the level exactly
    return [
        {p: float(round(liters[n, t], -2)) for n, p in enumerate(plant.products)}
        for t in range(weeks)
    ]
