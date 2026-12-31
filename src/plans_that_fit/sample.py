"""Ask the shop floor about many possible weeks, and save the answers."""

import csv
import hashlib
import json
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path

import numpy as np
from scipy.stats import qmc

from .audit import audit
from .limit import rough_capacity
from .plant import Plant
from .schedule import schedule

TOTAL = (0.40, 1.05)  # smallest and largest week to ask about, as a share of rough capacity
COLORS = {4: 0.55, 3: 0.25, 2: 0.15, 1: 0.05}  # how many colors a week makes, and how often
FIRST_TRY, SECOND_TRY = 10, 90  # seconds


@dataclass(frozen=True)
class Labels:
    """Weeks we asked about, and what the shop floor said."""

    products: tuple[str, ...]
    capacity: float  # rough capacity in liters, used to scale the targets
    targets: np.ndarray  # one row per week, one column per product, in liters
    answers: tuple[str, ...]  # "possible", "impossible" or "not settled"

    @property
    def not_settled(self) -> float:
        """Share of weeks nobody could settle. These are left out of training."""
        return self.answers.count("not settled") / len(self.answers)

    def settled(self) -> tuple[np.ndarray, np.ndarray]:
        """Targets with a known answer, and True for each one that is possible."""
        answers = np.array(self.answers)
        known = answers != "not settled"
        return self.targets[known], answers[known] == "possible"


def pick_targets(plant: Plant, n: int, seed: int) -> np.ndarray:
    """Spread `n` weeks evenly over total size, color mix and number of colors.

    A Latin hypercube over each product's amount would be simpler, but nearly every point would ask
    for far more than the plant can make. Here the total is spread evenly, and so is the mix.
    """
    products = len(plant.products)
    points = qmc.LatinHypercube(d=products + 2, rng=seed).random(n)
    counts = np.array([c for c in COLORS if c <= products])
    odds = np.array([COLORS[c] for c in counts])
    count = counts[np.searchsorted(np.cumsum(odds / odds.sum())[:-1], points[:, 0], side="right")]
    total = TOTAL[0] + (TOTAL[1] - TOTAL[0]) * points[:, 1]

    # Dividing exponential amounts by their sum makes every mix of the chosen colors equally likely.
    mix = -np.log1p(-points[:, 2:])
    order = np.random.default_rng([seed, 1]).permuted(np.tile(np.arange(products), (n, 1)), axis=1)
    mix[order >= count[:, None]] = 0
    share = mix / mix.sum(axis=1, keepdims=True)
    return np.round(share * total[:, None] * rough_capacity(plant), -2)


def sample(
    plant: Plant,
    n: int,
    seed: int,
    run=None,
    save_to: str | Path | None = None,
    less_cleaning: Labels | None = None,
    more_cleaning: Labels | None = None,
) -> Labels:
    """Can these weeks be done? Asks about `n` weeks and returns every answer.

    `run` may solve weeks side by side. It is called like `map`. With `save_to`, answers are read
    from that file when the same plant, seed, time limits and versions made it.

    `less_cleaning` and `more_cleaning` are answers for the same weeks on the same plant with other
    cleaning times. A week that is possible with more cleaning is possible with less, and one that
    is impossible with less is impossible with more, so those weeks need no solving.
    """
    targets = pick_targets(plant, n, seed)
    settings = _settings(plant, n, seed)
    if save_to and (saved := _read(save_to, settings)) is not None:
        return Labels(tuple(plant.products), rough_capacity(plant), targets, saved)

    answers = ["not settled"] * n
    for other, sure in ((more_cleaning, "possible"), (less_cleaning, "impossible")):
        if other is None:
            continue
        if not np.array_equal(other.targets, targets):
            raise ValueError("The other labels are not about the same weeks.")
        answers = [
            sure if theirs == sure else mine
            for mine, theirs in zip(answers, other.answers, strict=True)
        ]
    for limit in (FIRST_TRY, SECOND_TRY):
        open_weeks = [i for i, answer in enumerate(answers) if answer == "not settled"]
        jobs = [
            (plant, dict(zip(plant.products, map(float, targets[i]), strict=True)), limit)
            for i in open_weeks
        ]
        for i, answer in zip(open_weeks, (run or map)(ask, jobs), strict=True):
            answers[i] = answer

    labels = Labels(tuple(plant.products), rough_capacity(plant), targets, tuple(answers))
    if save_to:
        _write(save_to, settings, labels)
    return labels


def ask(job) -> str:
    """One week. Every schedule gets a second opinion before it counts as possible."""
    plant, targets, limit = job
    week = schedule(plant, targets, limit, closest=False)
    if week.status == "possible" and (problems := audit(plant, week.tasks, targets)):
        raise RuntimeError(f"The schedule for {targets} breaks a rule: {problems}")
    return week.status


def _settings(plant: Plant, n: int, seed: int) -> dict:
    """Everything that could change an answer."""
    details = asdict(plant)
    details["cleaning_hours"] = {f"{a} to {b}": h for (a, b), h in plant.cleaning_hours.items()}
    details.pop("demand")  # has no effect on what the floor can do
    code = b"".join(
        (Path(__file__).parent / name).read_bytes()
        for name in ("sample.py", "schedule.py", "solver.py")
    )
    return {
        "plant": hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()[:16],
        "code": hashlib.sha256(code).hexdigest()[:16],
        "n": n,
        "seed": seed,
        "seconds": [FIRST_TRY, SECOND_TRY],
        "versions": {name: version(name) for name in ("pyomo", "highspy", "scipy", "numpy")},
    }


def _write(path, settings, labels) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as file:
        file.write("# " + json.dumps(settings, sort_keys=True) + "\n")
        writer = csv.writer(file)
        writer.writerow([*labels.products, "answer"])
        for row, answer in zip(labels.targets, labels.answers, strict=True):
            writer.writerow([*(f"{liters:.0f}" for liters in row), answer])


def _read(path, settings) -> tuple[str, ...] | None:
    """Saved answers, or None when there are none or something that matters has changed."""
    if not Path(path).exists():
        return None
    with open(path, newline="") as file:
        if json.loads(file.readline().removeprefix("# ")) != settings:
            return None
        return tuple(row["answer"] for row in csv.DictReader(file))
