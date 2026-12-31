"""Read and check the plant description."""

import math
import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Product:
    make: float  # cost per liter made
    hold: float  # cost per liter in stock, per week
    late: float  # cost per liter late, per week


@dataclass(frozen=True)
class Machine:
    job: str  # "mix" or "fill"
    hours: float  # time for one batch
    smallest: float  # liters
    largest: float  # liters


@dataclass(frozen=True)
class DemandShape:
    swing: float  # how far demand rises and falls, as a share of the average
    noise: float  # how much single weeks jump around, as a share of the average
    share: dict[str, float]  # each product's part of total demand
    levels: dict[str, float]  # total demand compared with rough capacity


@dataclass(frozen=True)
class Plant:
    name: str
    week_hours: float
    step_hours: float
    tank_liters: float
    products: dict[str, Product]
    machines: dict[str, Machine]
    cleaning_hours: dict[tuple[str, str], float]  # (color before, color after)
    demand: DemandShape | None = None

    @property
    def steps(self) -> int:
        """Number of time steps in a week."""
        return round(self.week_hours / self.step_hours)

    def in_steps(self, hours: float) -> int:
        return round(hours / self.step_hours)

    def check_targets(self, targets: dict[str, float]) -> dict[str, float]:
        """Return a target for every product, in liters. Products left out get zero."""
        for name, liters in targets.items():
            if name not in self.products:
                raise ValueError(
                    f"Unknown product {name!r}. Choose from {', '.join(self.products)}."
                )
            if not (math.isfinite(liters) and liters >= 0):
                raise ValueError(
                    f"The target for {name} is {liters}. It must be zero or more liters."
                )
        return {name: float(targets.get(name, 0)) for name in self.products}


def load_plant(path: str | Path, cleaning_times: float = 1.0) -> Plant:
    """Read a plant file. `cleaning_times` multiplies every cleaning time, rounded up to a step."""
    with open(path, "rb") as file:
        raw = tomllib.load(file)
    try:
        step = raw["step_hours"]
        products = {name: Product(**values) for name, values in raw["products"].items()}
        machines = {name: Machine(**values) for name, values in raw["machines"].items()}
        cleaning = {
            (before, after): math.ceil(hours * cleaning_times / step - 1e-9) * step
            for before, row in raw["cleaning"].items()
            for after, hours in row.items()
        }
        for before, after in cleaning:
            _whole_steps(raw["cleaning"][before][after], step, f"cleaning from {before} to {after}")
        plant = Plant(
            name=raw["name"],
            week_hours=raw["week_hours"],
            step_hours=step,
            tank_liters=raw["tank_liters"],
            products=products,
            machines=machines,
            cleaning_hours=cleaning,
            demand=DemandShape(**raw["demand"]),
        )
    except (KeyError, TypeError) as error:
        raise ValueError(f"{path}: missing or unexpected entry: {error}") from error
    _check(plant)
    return plant


def _whole_steps(hours: float, step: float, what: str) -> None:
    if hours < 0 or abs(hours / step - round(hours / step)) > 1e-9:
        raise ValueError(
            f"{what} is {hours} hours. It must be a whole number of {step}-hour steps."
        )


def _check(plant: Plant) -> None:
    _whole_steps(plant.week_hours, plant.step_hours, "week_hours")
    for name, machine in plant.machines.items():
        _whole_steps(machine.hours, plant.step_hours, f"{name}: hours")
        if machine.hours <= 0:
            raise ValueError(f"{name}: hours must be more than zero.")
        if machine.job not in ("mix", "fill"):
            raise ValueError(f'{name}: job is {machine.job!r}. It must be "mix" or "fill".')
        if not 0 < machine.smallest <= machine.largest:
            raise ValueError(f"{name}: smallest must be above zero and no more than largest.")
    if plant.demand and set(plant.demand.share) != set(plant.products):
        raise ValueError("demand.share needs one number for every product, and no others.")
    if plant.demand and abs(sum(plant.demand.share.values()) - 1) > 1e-6:
        raise ValueError("demand.share must add up to 1.")
    pairs = {(a, b) for a in plant.products for b in plant.products}
    if set(plant.cleaning_hours) != pairs:
        raise ValueError("cleaning needs one time for every pair of products, and no others.")
    if any(plant.cleaning_hours[p, p] != 0 for p in plant.products):
        raise ValueError("cleaning between two batches of the same product must be 0.")
