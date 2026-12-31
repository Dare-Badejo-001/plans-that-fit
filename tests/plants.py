"""Tiny plants whose answers can be worked out by hand."""

from plans_that_fit.plant import Machine, Plant, Product


def tiny(week=24, clean=4, back=None, tank=1000, mixers=1, colors=("Light", "Dark")):
    """Batches of 100 to 1,000 liters. Mixing and filling both take 4 hours, in 2-hour steps."""
    back = clean if back is None else back
    order = list(colors)
    cleaning = {
        (a, b): 0 if a == b else clean if order.index(a) < order.index(b) else back
        for a in order
        for b in order
    }
    machines = {f"Mixer {n + 1}": Machine("mix", 4, 100, 1000) for n in range(mixers)}
    machines["Filler"] = Machine("fill", 4, 100, 1000)
    products = {color: Product(make=1, hold=0.1, late=1) for color in order}
    return Plant("Tiny", week, 2, tank, products, machines, cleaning)
