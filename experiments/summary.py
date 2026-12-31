"""Turn the saved results into the summary table and the main chart. Solves nothing.

python experiments/summary.py [folder]
"""

import csv
import statistics
import sys
from pathlib import Path

from plans_that_fit.charts import draw_comparison

METHODS = ("Rough capacity", "Learned, line", "Learned, line + colors")
AGAINST = "Safety factor"


def read(path):
    with open(path, newline="") as file:
        return list(csv.DictReader(file))


def summarize(rows):
    """Each method against the tuned safety factor, demand set by demand set."""
    found = {(r["cleaning"], r["level"], r["seed"], r["method"]): r for r in rows}
    summary = []
    for times in dict.fromkeys(r["cleaning"] for r in rows):
        for level in dict.fromkeys(r["level"] for r in rows):
            seeds = list(dict.fromkeys(r["seed"] for r in rows))
            for method in dict.fromkeys(r["method"] for r in rows if r["cleaning"] == times):
                mine = [found[times, level, seed, method] for seed in seeds]
                base = [found[times, level, seed, AGAINST] for seed in seeds]

                def cost(row, name="real_cost"):
                    return float(row[name])

                change = [cost(m) / cost(b) - 1 for m, b in zip(mine, base, strict=True)]
                # The doubt in both costs, taken against the method and then in its favor.
                worst = [
                    cost(m) / cost(b, "real_cost_at_best") - 1
                    for m, b in zip(mine, base, strict=True)
                ]
                best = [
                    cost(m, "real_cost_at_best") / cost(b) - 1
                    for m, b in zip(mine, base, strict=True)
                ]
                weeks = sum(int(m["weeks"]) for m in mine)
                summary.append(
                    {
                        "cleaning": times,
                        "level": level,
                        "method": method,
                        "sets": len(seeds),
                        "cost_against_factor": round(statistics.median(change), 5),
                        "lowest": round(min(change), 5),
                        "highest": round(max(change), 5),
                        "cheaper_in": sum(c < -1e-4 for c in change),
                        "dearer_in": sum(c > 1e-4 for c in change),
                        "surely_cheaper_in": sum(c < -1e-4 for c in worst),
                        "surely_dearer_in": sum(c > 1e-4 for c in best),
                        "weeks_held": round(sum(int(m["weeks_held"]) for m in mine) / weeks, 4),
                        "held_within_1_percent": round(
                            sum(int(m["held_within_1_percent"]) for m in mine) / weeks, 4
                        ),
                        "not_settled": round(sum(int(m["not_settled"]) for m in mine) / weeks, 4),
                        "promise_gap": round(
                            statistics.median(cost(m) / cost(m, "promised_cost") - 1 for m in mine),
                            4,
                        ),
                        "colors_per_week": round(
                            statistics.mean(float(m["colors_per_week"]) for m in mine), 2
                        ),
                    }
                )
    return summary


def main():
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "results")
    summary = summarize(read(folder / "comparison.csv"))
    with open(folder / "summary.csv", "w", newline="") as file:
        writer = csv.DictWriter(file, summary[0])
        writer.writeheader()
        writer.writerows(summary)
    draw_comparison(summary, METHODS, str(folder / "comparison.png"))
    print(*summary[0], sep=" | ")
    for row in summary:
        print(*row.values(), sep=" | ")
    if (folder / "reference.csv").exists():
        rows = read(folder / "reference.csv")
        print("\nReal cost above the reference answer, and above the cost no plan can beat")
        for level in dict.fromkeys(r["level"] for r in rows):
            for method in dict.fromkeys(r["method"] for r in rows):
                mine = [r for r in rows if r["method"] == method and r["level"] == level]
                gaps = [
                    statistics.median(float(r["real_cost"]) / float(r[name]) - 1 for r in mine)
                    for name in ("reference_cost", "no_plan_below")
                ]
                print(level, method, *(f"{gap:.1%}" for gap in gaps), sep=" | ")


if __name__ == "__main__":
    main()
