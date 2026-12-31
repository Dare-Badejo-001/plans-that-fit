# Test plan

Written before any results exist. Once the plant is frozen (roadmap step 2), changes here are dated and explained at the bottom of this page.

## Questions

1. How often does a plan based on rough capacity break on the shop floor?
2. Does the learned limit break less often than a safety factor, at the same or lower real cost?
3. How does that change as cleaning takes longer?
4. How far is each from the reference answer?

## Fair play

- **Same tuning for both.** The safety factor and the learned limit's margin are chosen on the same tuning demand sets, by the same rule: lowest real cost.
- **Same information.** The safety factor is tuned separately for each cleaning time, as the learned limit is trained separately.
- **Three separate sets.** Training targets, tuning demand and test demand never overlap. Test demand is used once.
- **Nothing hidden.** Every method and setting in this plan is reported, including those where the learned limit loses.
- **Both forms are reported.** The learned limit has two forms, so it gets two chances. We show both, not only the better one.
- **Effort counts.** We report the time spent solving schedules to train the limit, as well as the time to plan.

## Setup

| Item | Plan |
|---|---|
| Training targets | 2,000 sets of weekly targets, Latin hypercube sampling. Another 1,000 to measure errors. Part of each set leaves out one, two or three colors, so the limit learns what skipping a color saves |
| Tuning demand | 4 demand sets, at tight and overloaded demand |
| Test demand | 10 different demand sets, at all three levels |
| Plan length | 12 weeks |
| Cleaning time | 0, half, standard and double the standard time |
| Demand level | Comfortable, tight and overloaded, measured against rough capacity |
| Reference answer | 4-week plans only, with the remaining gap reported when time runs out |
| Safety factors tried | 0.80, 0.85, 0.90, 0.95, 1.00 |
| Margins tried | -0.10, -0.05, 0, 0.05, 0.10, for each form. Negative margins are allowed because the safety factors tried also include ones that promise too much |

**Is this affordable?** Tuning and testing need about 11,500 planned weeks, or about 10 hours with eight running at once. Training needs answers for 3,000 targets at each of four cleaning times. The reference answer and the stale-limit test are extra. The paper used 7,000 and 7,500 samples on its own cases.

## What we measure

| Measure | Meaning |
|---|---|
| Weeks that held | Share of weeks whose targets the floor could meet |
| Real cost | Cost after running the plan on the floor, including late orders |
| Promise gap | Real cost minus the cost the plan promised |
| Gap to reference | Real cost compared with `together`, on 4-week plans |
| False promises, missed chances | Quality of the learned limit on unseen targets |
| Time | Solving time for training and for planning |

Results are shown as the median with the spread across the 10 test sets. Methods are compared on the same demand sets, set by set.

## What would count against the idea

- The safety factor matches it at every cleaning time.
- It wins only when demand is so high that no plan works.
- The time spent training is never repaid.

Any of these goes near the top of the README, in plain words.

## Stale limits

One extra test: train at the standard cleaning time, then double it without retraining. This shows what happens when a plant changes and nobody updates the model.

## First look, roadmap step 2

Two demand sets of 12 weeks at each level, 216 planned weeks in all (`results/ordinary-plans.csv`). Weeks nobody could settle are not counted as held. Real cost is a range, because some shortfalls may be smaller than the best schedule found.

| Demand | Limit | Weeks held | Not settled | Real cost, millions |
|---|---|---|---|---|
| Comfortable | none | 23 of 24 | 0 | 2.27 to 2.28 |
| Comfortable | 90% | 23 of 24 | 0 | 2.27 to 2.28 |
| Comfortable | 80% | 24 of 24 | 0 | 2.27 |
| Tight | none | 4 of 24 | 0 | 3.57 to 3.78 |
| Tight | 90% | 0 of 24 | 0 | 3.47 to 3.69 |
| Tight | 80% | 11 of 24 | 0 | 3.97 to 4.10 |
| Overloaded | none | 0 of 24 | 0 | 5.30 to 5.47 |
| Overloaded | 90% | 0 of 24 | 0 | 5.34 to 5.72 |
| Overloaded | 80% | 11 of 24 | 2 | 5.87 to 5.94 |

These figures were solved again in step 3 with the improved model. The first run left 20 weeks unsettled, and nearly all of them turned out to be impossible.

**A near miss counts as a miss.** With tight and overloaded demand, 24 weeks at 80% fell short, and 12 of them missed by 700 liters or less out of 96,000. That is under 1%, and a real plant would hardly notice. Proposed for step 4, waiting for approval: also report weeks that held within 1%. The strict count stays.

**What this suggests, from only two demand sets**

- With comfortable demand, ordinary plans hold. The learned limit has nothing to improve there.
- With tight demand, they break most weeks.
- A plan that holds more weeks is not always cheaper. At 80% more weeks hold, yet the real cost is higher, because the plan leaves work undone that the floor could have managed.

## The freeze, December 30, 2026

Oluwadare approved going on to step 3 with the plant and the smaller test plan. From here `data/plant.toml` changes only to fix a mistake, and a test fails if it changes at all.

The first plan would have taken about 47 hours for tuning and testing, at about 3 seconds a week with eight running at once. It was cut to fit one night: tuning sets from 10 to 4 and without comfortable demand, values tried from 9 to 5, and test sets from 30 to 10. The price is a wider spread, so a small difference between methods may stay unproven.

| Used for | Seeds |
|---|---|
| First look (step 2, not used again) | 9001, 9002 |
| Training targets | 101 |
| Measuring errors | 201 |
| Tuning demand | 301 to 304 |
| Test demand | 401 to 410 |
| Reference answer | 501 to 503 |

## What the limit learned, roadmap step 3

Errors on 1,000 weeks the limit never saw (`results/learned-limit-errors.csv`), with no margin. The safety factor is the one that gets the most training weeks right.

| Cleaning time | Method | False promises | Missed chances | Right |
|---|---|---|---|---|
| None | Safety factor, 93% | 2.0% | 0.8% | 97.8% |
| None | Learned, line | 1.5% | 1.2% | 97.8% |
| None | Learned, line + colors | 0.9% | 0.9% | 98.6% |
| Half | Safety factor, 86% | 1.4% | 4.2% | 96.0% |
| Half | Learned, line | 2.7% | 3.5% | 95.6% |
| Half | Learned, line + colors | 1.0% | 1.7% | 98.1% |
| Standard | Safety factor, 83% | 3.5% | 3.6% | 95.3% |
| Standard | Learned, line | 3.6% | 3.9% | 95.0% |
| Standard | Learned, line + colors | 1.7% | 1.7% | 97.8% |
| Double | Safety factor, 75% | 9.1% | 9.4% | 90.0% |
| Double | Learned, line | 10.9% | 7.6% | 89.8% |
| Double | Learned, line + colors | 2.9% | 1.1% | 97.8% |

- A plain learned line is no better than a safety factor.
- Knowing which colors are made is what helps, and it helps more as cleaning takes longer.
- With a 5% margin, the line + colors form made no false promise in any of these tests, but missed 9% to 11% of the possible weeks.

**Only weeks that make every color.** Many sampled weeks skip a color, which suits the learned limit. On four-color weeks, a safety factor picked for them does just as well:

| Cleaning time | Factor for four-color weeks | Right | Learned, line + colors, right |
|---|---|---|---|
| None | 91% | 98.4% | 98.0% |
| Half | 85% | 98.0% | 97.6% |
| Standard | 80% | 98.2% | 97.8% |
| Double | 70% | 96.9% | 96.9% |

So the learned limit can only win in step 4 if the plan gains from making fewer colors in some weeks. These are errors on random weeks, not the cost of real plans. Step 4 measures that.

## The comparison, roadmap step 4

Run on December 31, 2026, in 5 hours 24 minutes. Every number comes from `results/summary.csv`, `comparison.csv`, `tuning.csv` or `reference.csv`. The main chart is `results/comparison.png`.

**In short.** With tight or overloaded demand, the limit that knows which colors are made gave cheaper plans than a tuned safety factor in all 10 test sets, whenever machines need cleaning. The plain learned line did not. With comfortable demand, or no cleaning, learning a limit gained nothing worth having.

The tables below are from this first run. A full repeat changed the half cleaning rows, see [Does it repeat?](#does-it-repeat)

Real cost against the tuned safety factor, middle of 10 test sets. In brackets, the same if every doubt about shortfalls goes against the method:

| Demand | Cleaning time | Rough capacity | Learned, line | Learned, line + colors |
|---|---|---|---|---|
| Tight | None | +1.4% (+1.6%) | +0.6% (+0.7%) | +0.4% (+0.5%) |
| Tight | Half | +7.9% (+14.0%) | +1.9% (+7.7%) | -12.6% (-6.7%) |
| Tight | Standard | 0% (+5.7%) | -0.9% (+4.5%) | -11.0% (-6.6%) |
| Tight | Double | 0% (+7.8%) | +10.8% (+18.8%) | -23.5% (-17.0%) |
| Overloaded | None | -1.8% (-1.5%) | -1.5% (-1.1%) | -0.9% (-0.5%) |
| Overloaded | Half | -0.6% (+6.6%) | -1.4% (+4.9%) | -16.0% (-9.6%) |
| Overloaded | Standard | 0% (+3.1%) | +4.3% (+7.4%) | -10.6% (-7.9%) |
| Overloaded | Double | 0% (+2.7%) | +16.0% (+19.7%) | -17.5% (-15.0%) |

With comfortable demand the middle difference was 0.4% or less for every method. At standard and double cleaning the best safety factor was 100%, so there it is the same plan as rough capacity.

**Cheaper does not mean the plan held.** Weeks held, of 120. In brackets, within 1%:

| Demand | Cleaning time | Safety factor | Learned, line | Learned, line + colors |
|---|---|---|---|---|
| Tight | None | 56 (89) | 62 (82) | 61 (79) |
| Tight | Half | 65 (67) | 98 (100) | 77 (99) |
| Tight | Standard | 16 (19) | 4 (7) | 2 (3) |
| Tight | Double | 2 (2) | 0 (0) | 1 (2) |
| Overloaded | None | 0 (34) | 0 (0) | 0 (0) |
| Overloaded | Half | 48 (48) | 108 (109) | 81 (116) |
| Overloaded | Standard | 0 (0) | 0 (0) | 0 (0) |
| Overloaded | Double | 0 (0) | 0 (0) | 0 (0) |

Tuning by cost picked limits that promise about 5% too much at standard and double cleaning, because asking for a little too much costs less than leaving the floor idle. So those plans win on cost and still miss nearly every week. Their real cost was 7% to 8% above what they promised, against 24% to 52% for the safety factor.

**Plans that hold cost about 1% more.** With no margin instead of -0.05, the line + colors form held 56 of 96 tuning weeks at standard cleaning (90 within 1%) for 1.1% more, and 65 of 96 at double (92 within 1%) for 0.3% more. This comes from the tuning sets, so it is a lead, not a test result.

**Why it wins.** It makes fewer colors a week, 1.3 to 2.9 on average instead of 4, and so cleans less. Total liters cannot show that saving, which is why the plain line and the safety factor miss it.

**Against the reference answer.** Real cost above the best plan found when everything is solved as one problem. Middle of six 4-week cases with tight or overloaded demand:

| Cleaning time | Safety factor | Learned, line | Learned, line + colors |
|---|---|---|---|
| None | 0.7% | 0.6% | 0.8% |
| Half | 4.9% | 4.3% | 1.1% |
| Standard | 2.1% | 2.6% | 0.5% |
| Double | 4.5% | 11.4% | 0.2% |

The reference is the best found in 10 minutes, starting from the best other plan. It is not proven best, and lies up to 5.4% above the cost no plan can beat.

**A stale limit.** Trained at standard cleaning and used when cleaning takes twice as long, line + colors still beat the safety factor by about 16% at tight and at overloaded demand. Retraining raised that to 23% and 17%.

**Effort.** Answering the 12,000 training and error-check weeks took 27 minutes, once, for all four cleaning times. Training takes under a second. Planning takes about 1 second with line + colors (9 at most) and 0.01 with the others.

### The questions, answered

1. **How often do rough plans break?** At standard cleaning: 7% of weeks with comfortable demand, 87% with tight, all with overloaded.
2. **Does the learned limit break less often, at the same or lower cost?** At half cleaning, line + colors did both. At standard and double it was cheaper but did not break less often.
3. **What about longer cleaning?** There is almost no gain without cleaning and the largest is at double, but the gain does not rise steadily.
4. **How far from the reference?** Line + colors, 0.2% to 1.1% whenever there is cleaning.

### What to be careful about

- **One invented plant.** Ten demand sets show that the result is not luck on this plant. They say nothing about other plants.
- **A simpler rival was not tested.** The gain comes from charging for each color made. A planner could write that charge by hand from the cleaning times, with no learning. Until that is tried, this shows that a limit should know about colors, not that it has to be learned.
- **The safety factor was not held back by the range tried.** In the tuning sets, wherever there is cleaning, line + colors really cost less than any factor would have even with every doubt in the factor's favor. Factors under 80% promise a higher cost than that before the floor is even asked.
- **The plain line may have been.** Its best margin was the lowest one tried, -0.10, at standard and double cleaning. A lower one might do better.
- **Shortfalls are not always the smallest possible.** That is why the worst case is in brackets. Of 6,840 weeks in the test, 53 were not settled and count as not held.

### Does it repeat?

- Running tuning and the test again from the saved answers gave identical tables.
- We solved 100 saved weeks again from nothing. All 100 got the same answer. In 6 the shortfall differed, by up to 6,500 liters, and 5 of those 6 were smaller the second time.
- We also repeated the whole experiment from nothing, training answers included (`results/repeat/`).

**What the full repeat showed**

- 2 of the 12,000 training answers differ. Neither went from possible to impossible or back.
- The same setting was picked everywhere but one. At half cleaning, safety factors of 85% and 100% were almost tied on tuning cost: 18.74 against 18.75 million in the first run, and 18.78 against 18.76 in the second. So the first run picked 85% and the second 100%.
- That changes what every method is compared with at half cleaning. For line + colors:

| Demand, half cleaning | First run | Repeat |
|---|---|---|
| Tight | -12.6% (-6.7%) | -18.4% (-3.0%) |
| Overloaded | -16.0% (-9.6%) | -14.9% (-1.8%) |

- Line + colors was again cheaper in all 10 sets, in all six cases with high demand and cleaning. If every doubt goes against it, it was still cheaper in 59 of those 60 comparisons, against 60 in the first run.
- At standard and double cleaning, its results did not change. The plain line moved by less than 1 point there.
- The learned limits came out identical. The reference costs moved by 0.3% at most, and line + colors was again within 0.2% to 1.0% of them wherever there is cleaning. At half cleaning, the safety factor's gap went from 4.9% to 6.5%.
- Other tests ran on the same computer during the repeat. That may explain some timing differences, but a tie this close can tip either way.

## Changes to this plan

**December 31, 2026, before any tuning or test demand was used.** Approved by Oluwadare:

- Also report weeks that held within 1%, meaning the floor missed no more than 1% of the week's liters. The strict count stays, and tuning still uses real cost only.

Details the plan had left open, fixed at the same time:

- The setting for each method is picked separately at each cleaning time, by total real cost over all its tuning sets.
- The reference answer uses three new demand sets per level (seeds 501 to 503), at every cleaning time, with 10 minutes each. It starts from the best schedules any other method found, so it can never be worse. A lower limit on cost that no plan can beat is reported with it.
- The stale-limit test uses the same test sets, and includes the safety factor as well as both learned forms.
