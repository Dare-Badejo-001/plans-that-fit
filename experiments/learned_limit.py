"""Train the learned limit at each cleaning time, and measure its errors on unseen weeks.

    python experiments/learned_limit.py

Needs the saved answers from experiments/labels.py, and makes them first if they are missing.
"""

import csv
import time
from dataclasses import replace

from labels import CLEANING, load

import plans_that_fit as ptf
from plans_that_fit.charts import draw_learned
from plans_that_fit.limit import FORMS

MARGINS = (0, 0.05, 0.10)


def best_factor(plant, labels):
    """The safety factor that gets the most training weeks right, tried in steps of 1%."""
    choices = [ptf.factor_limit(plant, percent / 100) for percent in range(60, 101)]
    return max(choices, key=lambda limit: limit.report(labels)["right"])


def every_color(labels):
    """Only the weeks that make every color, where a safety factor should do its best."""
    chosen = (labels.targets > 0).all(axis=1)
    answers = tuple(a for a, keep in zip(labels.answers, chosen, strict=True) if keep)
    return replace(labels, targets=labels.targets[chosen], answers=answers)


def main():
    labels = load()
    errors, limits = [], []
    for times in CLEANING:
        plant = ptf.load_plant("data/plant.toml", cleaning_times=times)
        training, unseen = labels["training", times], labels["errors", times]
        tried = [("Safety factor", 0, best_factor(plant, training))]
        for form in FORMS:
            began = time.perf_counter()
            learned = ptf.learn_limit(training, form)
            seconds = time.perf_counter() - began
            limits.append(
                {
                    "cleaning": times,
                    "form": form,
                    "seconds_to_train": round(seconds, 2),
                    # Easier to read as liters than as weights.
                    **{
                        f"{p}_alone": round((1 - learned.per_color.get(p, 0)) / w) if w else ""
                        for p, w in learned.weights.items()
                    },
                    **{
                        f"{p}_charge": round(learned.per_color.get(p, 0), 4)
                        for p in learned.weights
                    },
                }
            )
            tried += [(f"Learned, {form}", m, learned.with_margin(m)) for m in MARGINS]
        # A factor picked on four-color weeks alone, for the fairest look at those weeks.
        tried.append(("Factor for all colors", 0, best_factor(plant, every_color(training))))
        for weeks, subset in (("all", unseen), ("every color", every_color(unseen))):
            for name, margin, limit in tried:
                report = limit.report(subset)
                errors.append(
                    {
                        "cleaning": times,
                        "tested_on": weeks,
                        "limit": name,
                        "factor": limit.name.split("%")[0] if "actor" in name else "",
                        "margin": margin,
                        **{k: round(v, 4) for k, v in report.items()},
                        "training_not_settled": round(training.not_settled, 4),
                    }
                )
        if times == 1:
            factor, learned = tried[0][2], ptf.learn_limit(training, "line + colors")
            draw_learned(unseen, factor, learned, "results/learned-limit.png")
    save("results/learned-limits.csv", limits)
    save("results/learned-limit-errors.csv", errors)
    for row in limits + errors:
        print(*row.values(), sep=" | ")


def save(path, rows):
    with open(path, "w", newline="") as file:
        writer = csv.DictWriter(file, rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
