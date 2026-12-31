# Plans that fit

Learn what a shop floor can really deliver, and build that limit into the production plan.

![Two plans for the same twelve weeks. Planned with a tuned safety factor, the floor misses 112 thousand liters. Planned with the learned limit, it misses 32 thousand, and most weeks make three colors instead of four.](results/two-plans.png)

*An invented paint maker, the same twelve weeks of tight demand, and two ways to plan them. The learned limit makes fewer colors each week, so the machines spend less time being cleaned. This is the test set closest to the middle result, not the best one. The missing liters come from the best schedules found, so the true amounts may be a little lower.*

## The question

A plan says how much to make each week. The shop floor has to fit in the cleaning between products, and a simple capacity figure leaves that out. Most plants deal with this by planning to, say, 85% of capacity.

There is another way: solve many small schedules, learn which weeks are possible, and give the plan that limit. **When is that worth the trouble, compared with a well-chosen safety factor?**

## What we found

**When demand is high and machines need cleaning, a limit that knows which colors are made cut real cost by 11% to 23%.** That held in all 10 test sets, in every such case. If every doubt about the schedules goes against it, the middle saving is still 2% to 17%.

**Otherwise it is not worth the trouble.**

- With comfortable demand, or with no cleaning, there is almost nothing to gain.
- A simpler learned limit, which sees only total liters, is no better than a safety factor. It is up to 17% worse when cleaning takes twice as long.

![Real cost against a tuned safety factor, for three levels of demand and four cleaning times. The learned limit with colors is 11% to 23% cheaper at tight and overloaded demand whenever there is cleaning. All methods are about equal at comfortable demand and with no cleaning.](results/comparison.png)

**We ran the whole experiment twice.** The ranges above cover both runs. The one real difference was at half the usual cleaning time, where safety factors of 85% and 100% cost almost the same and each run picked a different one. With tight demand, that moved the saving there from 13% to 18%. If every doubt goes against it, the saving there fell from 7% to 3% with tight demand, and from 10% to 2% with overloaded demand. The chart and the figures below are from the first run.

**Cheaper did not mean that the plan held.** With high demand and standard or double cleaning time, the cheapest plans missed their targets in more than 8 weeks out of 10, whichever method made them. Asking for slightly too much costs less than leaving machines idle. That is also why the best safety factor there turned out to be 100%, which is no safety at all.

If you want plans you can keep, ask the learned limit for less. In the tuning runs at standard cleaning, 94% of its weeks then held within 1%, for 1.1% more cost. A safety factor of 80% held 76% of weeks within 1%, and cost 20% more than the learned limit did.

![Weeks held within 1% against real cost, for every setting tried. The learned limit with colors is cheapest at every level of caution.](results/caution.png)

## What it can't tell you

- **It is one invented plant.** Nothing here shows that the result carries over to a real one.
- **A simpler rival was not tested.** The gain comes from charging for each color made. A planner could write that charge by hand from the cleaning times. So this shows that a limit should know about colors, not that it has to be learned.
- **Nobody replans.** Targets stay fixed for 12 weeks, whatever happens.
- **Every week starts clean.** Savings from running one color over a weekend are ignored.
- **It is not a tool for running a plant.**

## Try it

You need Python 3.12. Everything is free and runs offline once installed. From this folder:

```bash
python3.12 -m venv ~/.venvs/plans-that-fit
source ~/.venvs/plans-that-fit/bin/activate
pip install -r requirements.lock -e .
```

Then, in Python:

```python
import plans_that_fit as ptf

plant = ptf.load_plant("data/plant.toml")

# 2,000 weeks the shop floor has already answered
labels = ptf.sample(plant, n=2000, seed=101, save_to="results/labels/training-cleaning-1.csv")
limit = ptf.learn_limit(labels)

# Plan four weeks, then try the plan on the floor
demand = ptf.make_demand(plant, weeks=4, level="tight", seed=9001)
plan = ptf.plan(plant, demand, limit)
result = ptf.check(plant, demand, plan)
print(f"{result.weeks_held} of 4 weeks held")
print(f"Promised cost {result.promised_cost:,.0f}, real cost {result.real_cost:,.0f}")
```

The saved answers fit the locked versions. With other versions, the first step solves all 2,000 weeks again.

The [notebook](notebooks/story.ipynb) tells the whole story with pictures. To repeat the experiment, see [TESTING](docs/TESTING.md). It takes a night.

## How it works

1. Describe the plant: machines, batch sizes, cleaning times and costs.
2. Pick 2,000 possible weeks.
3. Ask a scheduling model whether each one can be done.
4. Learn the line between possible and impossible weeks, with a charge for every color made.
5. Put that limit in the planning model.
6. Try the plan on the shop floor, and count what it really costs.

The details are in [METHOD](docs/METHOD.md). The test plan was [written before any results](docs/EXPERIMENTS.md), and lists every change since.

## Credit

The method builds on published research:

- Badejo, O. and Ierapetritou, M. G. (2022). [Integrating tactical planning, operational planning and scheduling using data-driven feasibility analysis](https://doi.org/10.1016/j.compchemeng.2022.107759). *Computers & Chemical Engineering* 161, 107759.
- Dias, L. S. and Ierapetritou, M. G. (2019). [Data-driven feasibility analysis for the integration of planning and scheduling problems](https://doi.org/10.1007/s11081-019-09459-w). *Optimization and Engineering* 20, 1029-1066.

The other sources are in [METHOD](docs/METHOD.md). If you use the idea, please cite the papers. [CITATION.cff](CITATION.cff) has the details.

What is new here is the comparison with a tuned safety factor. The code, plant and data were all made for this project, and nothing is copied from the papers.

By Oluwadare Badejo. AI tools helped write the code and documents, and Oluwadare reviews them. This is a personal project. It does not speak for any employer, and no support is promised.

Free to use, change and share under the [MIT license](LICENSE).
