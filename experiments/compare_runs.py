"""Compare a repeated run with the saved results.

python experiments/compare_runs.py <results folder of the repeat>
"""

import sys
from pathlib import Path

from summary import read


def answers(path):
    with open(path) as file:
        return [line.strip().rsplit(",", 1)[-1] for line in file if not line.startswith("#")][1:]


def main():
    saved, again = Path("results"), Path(sys.argv[1])
    total = differ = opposite = 0
    for path in sorted((saved / "labels").glob("*.csv")):
        pairs = list(zip(answers(path), answers(again / "labels" / path.name), strict=True))
        total += len(pairs)
        differ += sum(a != b for a, b in pairs)
        opposite += sum({a, b} == {"possible", "impossible"} for a, b in pairs)
    print(f"Training answers: {differ} of {total} differ, {opposite} of them yes against no")

    picked = [
        {
            (r["cleaning"], r["method"]): r["value"]
            for r in read(f / "tuning.csv")
            if r["chosen"] == "True"
        }
        for f in (saved, again)
    ]
    changed = {k: (v, picked[1][k]) for k, v in picked[0].items() if picked[1][k] != v}
    print("Settings picked:", changed or "all the same")

    old, new = (
        {(r["cleaning"], r["level"], r["method"]): r for r in read(f / "summary.csv")}
        for f in (saved, again)
    )
    print("\nCost against the safety factor, saved and repeated, where they differ by 0.1% or more")
    for key, row in old.items():
        a, b = (float(r["cost_against_factor"]) for r in (row, new[key]))
        if abs(a - b) >= 0.001:
            print(*key, f"{a:+.1%} {b:+.1%}", sep=" | ")
    main_cases = [
        k for k in new if k[2] == "Learned, line + colors" and k[0] != "0" and k[1] != "comfortable"
    ]
    print("\nMain finding, repeated:")
    for key in main_cases:
        row = new[key]
        print(
            *key[:2],
            f"{float(row['cost_against_factor']):+.1%}",
            f"surely cheaper in {row['surely_cheaper_in']} of {row['sets']}",
            sep=" | ",
        )


if __name__ == "__main__":
    main()
