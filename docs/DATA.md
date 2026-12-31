# Data

**Everything here is invented.** It is not based on any company, plant, product or dataset, and it does not reuse the numbers in the paper.

## The plant: a small paint maker

Paint is easy to picture, and everyone understands why you clean the mixer between dark and light colors.

| Part | Choice |
|---|---|
| Products | White, Yellow, Blue, Charcoal |
| Materials | Base and pigments, assumed always available |
| Steps | Mix (makes unfilled paint), then Fill (puts it in cans) |
| Machines | Large mixer, small mixer, one filling line |
| Stock between steps | One holding tank per color, so mixing cannot run far ahead of filling |
| Working week | 5 days of 24 hours, in 2-hour steps (60 steps) |

**Times and sizes**

| Task | Machine | Time | Batch size (liters) |
|---|---|---|---|
| Mix any color | Large mixer | 6 hours | 2,000 to 5,000 |
| Mix any color | Small mixer | 4 hours | 500 to 2,000 |
| Fill any color | Filling line | 4 hours | 500 to 4,000 |

**Cleaning time, standard case (hours)**

| From / to | White | Yellow | Blue | Charcoal |
|---|---|---|---|---|
| **White** | 0 | 4 | 4 | 4 |
| **Yellow** | 6 | 0 | 4 | 4 |
| **Blue** | 8 | 6 | 0 | 4 |
| **Charcoal** | 8 | 8 | 6 | 0 |

Going from dark to light takes longest. The same table applies to the mixers and the filling line. Half and double cases multiply it and round up to a whole step.

**Rough check by hand.** The filling line is the tightest machine: 120 hours at 4,000 liters every 4 hours is 120,000 liters a week. It also waits at least 4 hours for the first mix.

| Colors made that week | Cleaning, best order | Most the filling line could do | Below rough capacity |
|---|---|---|---|
| One | 0 hours | 116,000 liters | 3% |
| All four | 12 hours | 104,000 liters | 13% |

These are upper limits, since the mixers and tanks may hold it back further. They show why one safety factor may not suit every week: the loss depends on how many colors are made. The project replaces them with solved schedules.

**Holding tanks:** 6,000 liters per color. **Finished stock:** no limit within the week.

## Costs

| Item | White | Yellow | Blue | Charcoal |
|---|---|---|---|---|
| Making one liter | 1.00 | 1.10 | 1.20 | 1.30 |
| Holding one liter for a week | 0.02 | 0.02 | 0.02 | 0.03 |
| One liter late by a week | 0.50 | 0.55 | 0.60 | 0.60 |

These are units of cost, not a currency.

## Demand

Made by a random generator with a fixed seed. Each product has an average, a gentle rise and fall over the 12 weeks, and random noise. The level is set against rough capacity: comfortable (about 70%), tight (about 90%) and overloaded (about 105%). Each color rises and falls by up to 15% and jumps by about 15% from week to week. White is 40% of the liters, Blue 25%, Charcoal 20% and Yellow 15%.

## Files

- `plant.toml` holds the plant and costs, with a comment on every number.
- Demand and training targets are generated from seeds, so they are not stored.
- Solved labels are saved with the settings that made them, so results can be repeated without solving again.

## The freeze

The plant file was fixed on December 30, 2026, before any method was compared, and a test fails if it changes. It changes only to fix a mistake, and the change is recorded in [EXPERIMENTS](EXPERIMENTS.md). Until then we could adjust the plant so that it solved quickly and behaved sensibly, without looking at how the learned limit performed.
