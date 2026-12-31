# Architecture

One Python package that runs on a laptop. No server, database or account.

```
plant.toml --> Plant --> schedule --> labels --> limit --+
                 |          ^                            |
                 |          |                            v
demand seeds ----+----------|------------------------> plan
                            |                            |
                            +---------- check <----------+
                                          |
                                          v
                                 results and charts
```

## Parts

| File | Job | May use |
|---|---|---|
| `plant.py` | Read and check the plant description | nothing else |
| `demand.py` | Make demand from a seed | plant |
| `solver.py` | The only place that talks to a solver | nothing else |
| `schedule.py` | Can this week be done? If not, how close? | plant, solver |
| `audit.py` | Check a schedule against every rule, without a solver | plant |
| `sample.py` | Choose targets, solve them, save the labels | plant, schedule |
| `limit.py` | Rough, factor and learned limits | plant. Labels are passed in |
| `plan.py` | The planning model | plant, limit, solver, schedule (for `together`) |
| `check.py` | Run a plan on the shop floor | plant, plan, schedule |
| `charts.py` | Draw the pictures | results only |

```
plans-that-fit/
  src/plans_that_fit/     the package
  data/plant.toml
  experiments/run.py      the full comparison
  experiments/summary.py  its table and main chart
  experiments/pictures.py the lead picture and the caution chart
  experiments/notebook.py runs the notebook from top to bottom
  notebooks/story.ipynb
  results/                small summary tables, kept in Git
  tests/
  docs/
```

## Tools

| Need | Choice | Why |
|---|---|---|
| Language | Python 3.12 or newer | Reads the plant file without an extra package |
| Optimization models | Pyomo 6.11 | Open source, and already one of Oluwadare's tools |
| Solver | HiGHS, through `highspy` | Free, installs with pip, handles both kinds of model we need |
| Learning | Our own small model, in Pyomo | Can forbid negative weights. Trains in under a second |
| Sampling | SciPy | Has Latin hypercube sampling |
| Charts | Matplotlib | Standard |
| Tests and style | pytest, Ruff | Small and fast |
| Notebook | nbclient, nbformat, ipykernel | Run the notebook from a command, so it can be tested. Not needed by the package |

Versions were current on PyPI on December 30, 2026. Exact versions are locked when the project is set up.

## Decisions

**The learned limit is written directly into the planning model.** Tools such as OMLT put trained models into Pyomo automatically, and they are a good fit for trees and neural networks. A linear limit is a line or two, so version 1 does not need the extra dependency.

**One file talks to the solver.** Solver results are easy to misread, and a timeout mistaken for "impossible" would spoil the training data. `solver.py` returns one of three plain answers and loads a solution only when there is one. We use Pyomo's newer solver interface, because it reports clearly why the solver stopped. Pyomo still calls it experimental, so the version is locked and only this file would need to change.

**No negative weights in the learned limit.** The usual linear classifiers do not enforce this, so we train with a small optimization model that does. It uses the solver we already have, and scikit-learn is not needed.

**Labels are saved.** Solving thousands of schedules is the slow part. Each saved file records the plant, seed, time limit and versions that made it, and is ignored if any of them change.

## Speed targets

| Job | Target on a laptop |
|---|---|
| One "can it be done?" question | Under 2 seconds for most |
| Small example in the README | Under 2 minutes |
| Automatic tests | Under 1 minute |
| Everything, from nothing | One overnight run, solving several schedules at once. The comparison took 5 hours 24 minutes |

**Measured in step 3** on an Apple M4, eight weeks at a time, with a 10-second limit (`results/speed.csv`):

| Demand, against the hand estimate | Middle time | Settled |
|---|---|---|
| 50% to 80% | 0.6 to 1.2 seconds | 18 of 18 |
| 85% to 95% | 0.4 to 6.3 seconds | 14 of 18 |
| 100% and 105% | 0.3 to 0.4 seconds | 12 of 12 |

Over all 48 weeks, 81% took under 2 seconds. The sample leans toward nearly full weeks, which are the hardest.

**Weeks that ask too much.** Finding the least shortfall is harder than answering yes or no. In liters short (`results/closest.csv`):

| Asked for | After about 10 seconds | After about 40 seconds | Proven best |
|---|---|---|---|
| 105,000 | 9,000 | 3,000 | Yes |
| 115,000 | 9,000 | 9,000 | Yes |
| 110,000 | 9,000 | 8,000 | No |
| 125,000 | 15,000 | 15,000 | Yes |

Step 1 could miss by a lot: it stopped at 15,000 on the first of these. Step 2 fixed most of that by searching on a coarser clock first (see [METHOD](METHOD.md)). With shorter limits an answer can still be too high, so real costs are reported as a range.

**Nearly full weeks.** Step 2 left 20 of 216 planned weeks unsettled. Step 3 found the cause and fixed most of it (see "Ruling out choices early" in [METHOD](METHOD.md)). Of the 12,000 weeks asked for training and error checks, 7 stayed unsettled. Asking them took 27 minutes with eight running at once.

## When things go wrong

| Problem | Behavior |
|---|---|
| Solver is missing | Say so, with the install command |
| Time runs out | Return *not settled* and the best answer so far |
| Every sample has the same label | Stop, and suggest a wider or narrower range |
| Plant file has a mistake | Name the line and what was expected |
