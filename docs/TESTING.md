# Testing

## Is the scheduling model right?

This matters most, because every other result depends on it.

| Check | How |
|---|---|
| Tiny cases with known answers | Plants of one or two machines, worked out by hand and written in the test |
| A second opinion | A separate checker with no optimization replays each schedule and confirms every rule: no overlaps, cleaning respected, material balanced, tanks within limits |
| Making less is never harder | If a week is possible, lower its targets and confirm it is still possible |
| Longer cleaning never helps | Total shortfall must not fall when cleaning time rises |
| No cleaning, no surprise | With zero cleaning time, shortfall must not exceed the standard case |

## Are the labels honest?

- A solver stopped early returns *not settled*, never *impossible*.
- Saved labels are ignored when the plant, seed, time limit or versions change.

## Is the learned limit right?

- On made-up points split by a known line, it recovers that line closely.
- Every weight is zero or more.
- A larger margin never allows a target that a smaller one refused.
- The limit gives the same answer inside the planning model as outside it.

## Is the planning model right?

- A two-week plan matches one worked out by hand.
- Stock, late orders, production and demand balance in every week.
- On short plans solved fully, `together` never costs more than the checked result of another method, because it searches among all of them. Clean weekly starts apply to both.

## Is the comparison fair?

- Training, tuning and test seeds never overlap.
- All methods see the same demand.
- The number of settings tried is the same for the factor and the margin.
- The summary compares methods set by set, checked on numbers worked out by hand.
- The main numbers in the README are checked against the saved results.

## When tests run

| When | What |
|---|---|
| Every change | Fast tests and style checks, in under a minute |
| Before release | Everything above, plus the notebook from top to bottom on a clean install |
| Before release | The full experiment, compared with the saved results |

## Setting up

The environment lives outside the project, because iCloud hides files inside `.venv` in a synced folder and Python then cannot find the package.

```bash
python3.12 -m venv ~/.venvs/plans-that-fit
~/.venvs/plans-that-fit/bin/pip install -r requirements.lock -e .
source ~/.venvs/plans-that-fit/bin/activate
```

## Commands

| Check | Command |
|---|---|
| Fast tests | `pytest` |
| All tests | `pytest -m "slow or not slow"` |
| Style | `ruff check . && ruff format --check .` |
| Draw one week | `python experiments/one_week.py` |
| Measure solving speed | `python experiments/speed.py` |
| Check the closest answers | `python experiments/closest.py` |
| See how often ordinary plans break | `python experiments/ordinary_plans.py` |
| Ask about the training weeks (about half an hour) | `python experiments/labels.py` |
| Train the limit and measure its errors | `python experiments/learned_limit.py` |
| The full comparison (about 5 and a half hours, carries on if stopped) | `python experiments/run.py` |
| Rehearse it in a few minutes | `python experiments/run.py --rehearse` |
| Summary table and main chart, from saved results | `python experiments/summary.py` |
| Lead picture and caution chart, from saved results | `python experiments/pictures.py` |
| Compare a repeated run with the saved results | `python experiments/compare_runs.py <folder>` |
| Run the notebook from top to bottom (about two minutes) | `python experiments/notebook.py` |

A step is done when its tests pass, the output has been read by a person, and anything that could not be checked is written down.
