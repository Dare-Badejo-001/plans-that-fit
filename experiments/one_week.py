"""Schedule one week, check it, and draw it.

python experiments/one_week.py
"""

import plans_that_fit as ptf
from plans_that_fit.charts import draw_week

TARGETS = {"White": 30000, "Yellow": 15000, "Blue": 20000, "Charcoal": 15000}

plant = ptf.load_plant("data/plant.toml")
week = ptf.schedule(plant, TARGETS, time_limit=30, tidy=True)
problems = ptf.audit(plant, week.tasks, TARGETS)
print(f"{week.status} in {week.seconds:.1f} seconds, {len(week.tasks)} batches")
print("Second opinion:", problems or "no rule broken, every target met")
draw_week(plant, week, "results/one-week.png", "One week that meets every target: 80,000 liters")
