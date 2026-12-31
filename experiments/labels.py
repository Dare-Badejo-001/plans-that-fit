"""Ask the shop floor about 3,000 weeks at each cleaning time, and save the answers.

    python experiments/labels.py

Answers already saved with the same settings are read, not solved again.
"""

import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import plans_that_fit as ptf

SETS = {"training": (2000, 101), "errors": (1000, 201)}  # how many weeks, and the seed
CLEANING = (0, 0.5, 1, 2)  # times the standard cleaning time
WORKERS = 8


def load(run=map):
    """Every set of answers, by set and cleaning time."""
    labels = {}
    for name, (n, seed) in SETS.items():
        # The two extremes first. Their answers settle many weeks in between.
        for times, less, more in ((0, None, None), (2, 0, None), (1, 0, 2), (0.5, 0, 1)):
            labels[name, times] = ptf.sample(
                ptf.load_plant("data/plant.toml", cleaning_times=times),
                n,
                seed,
                run=run,
                save_to=f"results/labels/{name}-cleaning-{times}.csv",
                less_cleaning=labels.get((name, less)),
                more_cleaning=labels.get((name, more)),
            )
    return labels


def main():
    with ProcessPoolExecutor(WORKERS) as pool:

        def run(ask, jobs):
            began = time.perf_counter()
            answers = list(pool.map(ask, jobs))
            took = time.perf_counter() - began
            print(f"{len(jobs)} weeks solved in {took:.0f} s: {dict(Counter(answers))}", flush=True)
            return answers

        labels = load(run)
    for (name, times), answers in labels.items():
        print(f"{name}, cleaning x{times}: {dict(Counter(answers.answers))}")


if __name__ == "__main__":
    main()
