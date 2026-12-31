# Method

New code and new formulations written for this project. The idea of learning schedule feasibility and using it in planning comes from the sources at the end.

## Overview

1. Describe the plant.
2. Pick many possible weekly targets, spread evenly across the range.
3. For each, ask the scheduling model: can this be done in a week?
4. Train a classifier on the answers. Its boundary is the learned limit.
5. Put the limit into the planning model as ordinary linear constraints.
6. Take the finished plan back to the scheduling model and see which weeks hold.

## 1. Scheduling model

A discrete-time state-task network, the standard way to describe a batch plant (Kondili and others, 1993). Time is cut into equal steps. *States* are materials, *tasks* turn one material into another, and *units* are the machines.

**Decisions**

- `x[i,j,k]` is 1 if task `i` starts on unit `j` at step `k`, otherwise 0
- `b[i,j,k]` is the size of that batch
- `s[m,k]` is the stock of material `m` at step `k`
- `short[p]` is how far product `p` falls below its target

**Rules**

- A unit does one task at a time.
- A task must finish within the week.
- After task `i`, unit `j` needs `clean[i,i']` steps before a different task `i'` can start.
- A batch is between the unit's smallest and largest size, or not made at all.
- Material is conserved: stock now = stock before + produced - consumed.
- Stock stays within its storage limit.
- Final stock of product `p` + `short[p]` is at least `target[p]`.

**One simplification to know about.** Filling draws its paint at the moment it starts, and a mix delivers at the moment it ends. When the two happen together, the paint goes straight to the line and does not need tank space.

**How it is written.** Each machine follows a path through the week: ready for a color, then waiting, running a batch, or cleaning for another color. A path cannot be in two places at once, so batches never overlap and cleaning is never skipped.

**Two added facts.** They follow from the rules and change no answer, but they make the solver much faster. A target needs at least a whole number of batches, and every color made must be the first on some machine or be cleaned for. A test compares answers with and without them.

**Ruling out choices early.** When a week asks for a lot, the filling line may have no hours to spare. We add up the hours it must spend waiting for the first mix, filling and doing the quickest cleans. Any clean that needs more than the hours left cannot happen, so it is removed before the solver starts. Colors nobody asked for are removed too. In a pilot, six of seven weeks that had no answer in 85 seconds were settled in under 16. The same test compares answers with and without this.

**A coarser clock first.** The same week is first tried with 4-hour steps and every time rounded up. That only makes the week harder, so any schedule found also works on the real plant. A test checks this. Finding none proves nothing.

**A quick first look.** On the real clock, the solver first tries only schedules that clean in the quicker direction, such as light to dark. Finding one settles the question. Finding none proves nothing, so the full model always follows before a week is called impossible.

**Two uses**

- *Can it be done?* Fix every `short[p]` to 0 and look for any schedule.
- *How close can we get?* Minimize the total value of `short`, priced at what late orders cost.

**How the closest answer is found.** This question is much harder than yes or no. A quick sum gives the best the filling line could do on paper. On the coarser clock, we ask for that much less some slack, and halve the slack while the answer is yes. The time left goes to the full question, first on the coarser clock and then on the real one. The answer is marked as proven only when no schedule can be meaningfully better. Otherwise the true shortfall may be smaller, so the real cost of a broken plan may be somewhat overstated.

The line fills no more than was asked for, except to reach its smallest batch. If a week can meet a set of targets, it should also meet any smaller set. We rely on this below, so a test checks it.

**Simplification:** every week starts with clean, empty units and no work in progress. The paper makes a similar assumption at the start of its schedules. It makes weeks independent, and it ignores savings from running one product across a weekend.

## 2. Labels

**Choosing the weeks to ask about.** Spreading each color's amount evenly would ask for far too much nearly every time. Instead we spread the total evenly, from 40% to 105% of rough capacity, and every mix of colors is equally likely. Of the weeks, 55% make four colors, 25% three, 15% two and 5% one. All are drawn from one Latin hypercube.

**Borrowing answers.** The same weeks are asked at every cleaning time. A week that is possible with longer cleaning is possible with shorter, and one that is impossible with shorter is impossible with longer. Those weeks are not solved again.

| Solver result | Label |
|---|---|
| Finds a schedule | possible |
| Proves there is none | impossible |
| Runs out of time | not settled |

*Not settled* points are left out of training, counted, and reported. If they pass 2% of the total, we stop and fix the cause. Calling them impossible would teach the limit something false.

## 3. Learned limit

Let `P` be the vector of weekly amounts for each product, scaled by rough capacity. Version 1 tests two forms:

```
line:            w · P           <= c - margin
line + colors:   w · P + v · y   <= c - margin        with every w, v >= 0
```

`y[p]` is 1 if product `p` is made that week, otherwise 0. The second form matters because skipping a color saves a clean, and a plain line cannot see that. It adds one yes/no choice per product and week to the planning model.

- `w`, `v` and `c` come from a small optimization model of our own. It finds the line with the least total error on the labels, as a linear support vector machine does.
- Everything is then scaled so that `c` is 1, a full week. A margin of 0.05 means 5% of a week.
- `w, v >= 0` follows from the point above: asking for more can never make a week easier.
- `margin` makes the limit more cautious. Zero uses the classifier as trained.

If both fit badly, the next upgrade is several linear limits applied together.

**The error that matters** is a *false promise*: the limit says possible and the floor says impossible. We report:

- false promises, as a share of everything the limit calls possible
- missed chances, as a share of everything that is truly possible

These correspond to measures in Wang and Ierapetritou (2017), which the paper also uses.

## 4. Planning model

One plant, products `p`, weeks `t`.

**Decisions:** production `P[p,t]`, stock `I[p,t]`, late orders `B[p,t]`, all zero or more.

**Goal:** minimize production cost + stock cost + the cost of late orders.

**Balance:** `I[p,t] - B[p,t] = I[p,t-1] - B[p,t-1] + P[p,t] - demand[p,t]`

**The end of the plan.** Orders still late after the last week are also charged their production cost, because they must be made some day. Without this, the cheapest plan would stop producing in the last weeks.

**Limit on each week**, one of:

| Name | Limit |
|---|---|
| `rough` | Total liters stay within what the slowest step could make with full batches, no pauses and no cleaning. Here that is the filling line, at 120,000 liters |
| `factor` | As `rough`, with the total multiplied by a safety factor such as 0.85 |
| `learned` | The learned limit above, in either form |
| `together` | The full scheduling model for every week, solved as one problem |

`together` is the reference answer. It is only used for short plans, because it grows quickly. It starts from the best schedules another method found, so it can never cost more than those. When time runs out it also gives a cost that no plan can beat, so we know how much better a plan could still be.

## 5. Checking a plan

Targets stay fixed whatever happened before, so weeks can be solved side by side. For each one:

1. Ask the scheduling model whether the week's targets can be met.
2. If not, take the schedule with the least shortfall.
3. Carry what was really made into the next week's stock and late orders.
4. Leave later targets as planned. Nobody replans in version 1.

This gives the share of weeks that held and the cost the plant would really have paid.

## Sources

- Badejo, O. and Ierapetritou, M. G. (2022). Integrating tactical planning, operational planning and scheduling using data-driven feasibility analysis. *Computers & Chemical Engineering* 161, 107759. https://doi.org/10.1016/j.compchemeng.2022.107759
- Dias, L. S. and Ierapetritou, M. G. (2019). Data-driven feasibility analysis for the integration of planning and scheduling problems. *Optimization and Engineering* 20, 1029-1066. https://doi.org/10.1007/s11081-019-09459-w
- Dias, L. S. and Ierapetritou, M. G. (2020). Integration of planning, scheduling and control problems using data-driven feasibility analysis and surrogate models. *Computers & Chemical Engineering* 134, 106714. https://doi.org/10.1016/j.compchemeng.2019.106714
- Kondili, E., Pantelides, C. C. and Sargent, R. W. H. (1993). A general algorithm for short-term scheduling of batch operations, I. *Computers & Chemical Engineering* 17, 211-227. https://doi.org/10.1016/0098-1354(93)80015-F
- Wang, Z. and Ierapetritou, M. (2017). A novel feasibility analysis method for black-box processes using a radial basis function adaptive sampling approach. *AIChE Journal* 63, 532-550. https://doi.org/10.1002/aic.15362

## How this differs from the paper

| | Paper | This project |
|---|---|---|
| Question | Does the learned limit match solving everything together? | When does it beat a tuned safety factor? |
| Levels | Scheduling, operations and a multi-site supply chain | Scheduling and planning for one plant |
| Limits tested | Linear, expanded linear, two support vector machines | Linear, with and without a yes/no choice per product |
| Goals | Cost, sales and delivery time | Cost |
| Raw materials | Part of the learned limit | Assumed available |
| Software | GAMS and Python | Python with free solvers |
| Data | Two published case studies | A new, invented plant |
