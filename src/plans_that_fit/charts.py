"""Draw the pictures. Charts read results and never solve anything."""

import matplotlib

matplotlib.use("Agg")  # draw to files, without a window
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

from .plant import Plant

INK, SOFT, GRID = "#0B2239", "#4A6076", "#D5DEE6"
PAINT = ["#FFFFFF", "#F2C84B", "#8FB3D9", "#4A4F57"]  # in the order products are listed
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]


def draw_week(plant: Plant, week, path: str, title: str) -> None:
    """One week: what each machine does, and how full each holding tank is."""
    paint = dict(zip(plant.products, PAINT, strict=True))
    machines = list(plant.machines)
    fig, axes = plt.subplots(
        1 + len(plant.products),
        1,
        figsize=(12, 7.6),
        sharex=True,
        gridspec_kw={"height_ratios": [4.2] + [1] * len(plant.products), "hspace": 0.28},
    )
    top = axes[0]
    for row, machine in enumerate(machines):
        mine = sorted((t for t in week.tasks if t.machine == machine), key=lambda t: t.start)
        for n, t in enumerate(mine):
            top.add_patch(
                Rectangle(
                    (t.start + 0.15, row - 0.36),
                    t.end - t.start - 0.3,
                    0.72,
                    facecolor=paint[t.product],
                    edgecolor=INK,
                    linewidth=0.8,
                )
            )
            dark = t.product == list(plant.products)[-1]
            top.text(
                (t.start + t.end) / 2,
                row,
                f"{t.product[0]}\n{t.liters / 1000:.1f}",
                ha="center",
                va="center",
                fontsize=8,
                color="white" if dark else INK,
            )
            hours = plant.cleaning_hours[mine[n - 1].product, t.product] if n else 0
            if hours:
                begin = mine[n - 1].end
                top.add_patch(
                    Rectangle(
                        (begin + 0.15, row - 0.36),
                        hours - 0.3,
                        0.72,
                        facecolor="#EEF2F5",
                        edgecolor="#8795A3",
                        hatch="////",
                        linewidth=0,
                    )
                )
    top.set_yticks(range(len(machines)), machines, fontsize=11, color=INK)
    top.set_ylim(len(machines) - 0.5, -0.5)
    top.set_title(title, loc="left", fontsize=14, color=INK, pad=34, weight="bold")
    handles = [Rectangle((0, 0), 1, 1, facecolor=c, edgecolor=INK) for c in paint.values()]
    handles.append(Rectangle((0, 0), 1, 1, facecolor="#EEF2F5", edgecolor="#8795A3", hatch="////"))
    top.legend(
        handles,
        [*(f"{p} ({p[0]})" for p in paint), "Cleaning"],
        ncols=5,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(-0.005, 1.0),
        fontsize=10,
        labelcolor=INK,
    )

    for axis, product in zip(axes[1:], plant.products, strict=True):
        moves = sorted(
            (t.end, t.liters) if plant.machines[t.machine].job == "mix" else (t.start, -t.liters)
            for t in week.tasks
            if t.product == product
        )
        hours, levels, level = [0], [0], 0
        for hour, liters in moves:
            level += liters
            if hour == hours[-1]:
                levels[-1] = level
            else:
                hours.append(hour)
                levels.append(level)
        hours.append(plant.week_hours)
        levels.append(level)
        axis.fill_between(hours, levels, step="post", color=paint[product], linewidth=0)
        axis.step(hours, levels, where="post", color=INK, linewidth=1)
        axis.set_ylim(0, plant.tank_liters * 1.05)
        axis.set_yticks([0, plant.tank_liters], ["0", f"{plant.tank_liters / 1000:g}"], fontsize=9)
        axis.set_ylabel(product, rotation=0, ha="right", va="center", labelpad=22, color=INK)
    axes[1].set_title(
        "Paint waiting in each holding tank (thousand liters)",
        loc="left",
        fontsize=10.5,
        color=SOFT,
    )
    for axis in axes:
        axis.set_xlim(0, plant.week_hours)
        axis.set_xticks(range(0, int(plant.week_hours) + 1, 24))
        axis.set_xticklabels([])
        axis.grid(axis="x", color=GRID)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=SOFT)
        axis.spines[:].set_visible(False)
    top.tick_params(axis="y", colors=INK)
    if plant.week_hours == 120:
        for day, name in enumerate(DAYS):
            axes[-1].text(
                day * 24 + 12,
                -0.32,
                name,
                ha="center",
                va="top",
                fontsize=10,
                color=SOFT,
                transform=axes[-1].get_xaxis_transform(),
            )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


HELD, BROKE, UNKNOWN = "#1D5FB8", "#F6E3D5", "#D3DCE4"


def draw_plans(weeks: list[dict], plans: list[dict], path: str, title: str) -> None:
    """One row per safety factor and one box per week: did the shop floor deliver it?

    Takes the rows of results/ordinary-plans-weeks.csv and results/ordinary-plans.csv.
    """
    levels = list(dict.fromkeys(row["level"] for row in plans))
    factors = list(dict.fromkeys(row["factor"] for row in plans))
    seeds = list(dict.fromkeys(row["seed"] for row in plans))
    count = int(plans[0]["weeks"])
    fig, axis = plt.subplots(figsize=(13, 6.6))
    y, middle = 0.0, (len(seeds) * (count + 0.8))
    for level in levels:
        axis.text(
            -0.2,
            y - 0.62,
            f"{level.capitalize()} demand",
            ha="left",
            fontsize=12.5,
            weight="bold",
            color=INK,
        )
        for factor in factors:
            name = "No safety factor" if float(factor) == 1 else f"{float(factor):.0%} of capacity"
            axis.text(-0.45, y, name, ha="right", va="center", fontsize=11, color=INK)
            for row in weeks:
                if row["level"] != level or row["factor"] != factor:
                    continue
                x = seeds.index(row["seed"]) * (count + 0.8) + int(row["week"]) - 1
                fill = {"possible": HELD, "impossible": BROKE}.get(row["answer"], UNKNOWN)
                hatch = "////" if row["answer"] == "impossible" else None
                axis.add_patch(
                    Rectangle(
                        (x + 0.04, y - 0.4),
                        0.92,
                        0.8,
                        facecolor=fill,
                        edgecolor="white" if hatch is None else "#D9A47F",
                        hatch=hatch,
                        linewidth=0,
                    )
                )
                if row["answer"] == "possible":
                    continue
                short = int(row["short_liters"]) / 1000
                label = f"{short:.0f}" if short >= 1 else "<1"
                axis.text(
                    x + 0.5,
                    y,
                    label if hatch else "?",
                    ha="center",
                    va="center",
                    fontsize=9.5,
                    color=INK,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.2} if hatch else None,
                )
            mine = [p for p in plans if p["level"] == level and p["factor"] == factor]
            held = sum(int(p["weeks_held"]) for p in mine)
            promised = sum(float(p["promised_cost"]) for p in mine)
            low, high = (
                f"{sum(float(p[cost]) for p in mine) / promised - 1:+.0%}"
                for cost in ("real_cost_at_best", "real_cost")
            )
            extra = "as promised" if low == high == "+0%" else f"{low} to {high}"
            extra = low if low == high != "+0%" else extra
            extra = extra.replace("+0%", "0%")
            axis.text(
                middle + 0.1,
                y,
                f"{held} of {count * len(mine)}",
                va="center",
                fontsize=11,
                color=INK,
                weight="bold",
            )
            axis.text(
                middle + 4.0,
                y,
                extra,
                va="center",
                fontsize=11,
                color=INK,
            )
            y += 1
        y += 1.0
    for n in range(len(seeds)):
        axis.text(
            n * (count + 0.8),
            -1.25,
            f"Demand set {n + 1}, weeks 1 to {count}",
            fontsize=10.5,
            color=SOFT,
        )
    axis.text(middle + 0.1, -1.25, "Weeks held", fontsize=10.5, color=SOFT)
    axis.text(middle + 4.0, -1.25, "Real cost against plan", fontsize=10.5, color=SOFT)
    axis.set_xlim(-5, middle + 9.5)
    axis.set_ylim(y - 0.9, -1.7)
    axis.axis("off")
    axis.set_title(title, loc="left", fontsize=15, color=INK, weight="bold", pad=34)
    handles = [
        Rectangle((0, 0), 1, 1, facecolor=HELD),
        Rectangle((0, 0), 1, 1, facecolor=BROKE, edgecolor="#D9A47F", hatch="////", linewidth=0),
        Rectangle((0, 0), 1, 1, facecolor=UNKNOWN),
    ]
    names = ["Delivered in full", "Fell short (thousand liters missing)", "Not settled in time (?)"]
    if not any(row["answer"] == "not settled" for row in weeks):
        handles, names = handles[:2], names[:2]
    axis.legend(
        handles,
        names,
        ncols=3,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(-0.005, 0.985),
        fontsize=10.5,
        labelcolor=INK,
    )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_learned(labels, factor, learned, path: str) -> None:
    """Unseen weeks by size and number of colors, with where each limit says stop."""
    targets, possible = labels.settled()
    total, colors = targets.sum(axis=1), (targets > 0).sum(axis=1)
    fig, axis = plt.subplots(figsize=(12, 6.2))
    rng = np.random.default_rng(0)  # spreads the dots up and down so that they do not overlap
    height = rng.uniform(-0.3, 0.3, len(total))
    for answer, color, marker, name in (
        (True, "#1D5FB8", "o", "Possible"),
        (False, "#B0570A", "x", "Impossible"),
    ):
        chosen = possible == answer
        axis.scatter(
            total[chosen] / 1000,
            colors[chosen] + height[chosen],
            s=22,
            c=color,
            marker=marker,
            linewidths=1.2 if marker == "x" else 0,
            alpha=0.75,
            label=name,
        )

    stop = factor.most / next(iter(factor.weights.values())) / 1000
    axis.plot([stop, stop], [0.55, 4.45], color=INK, linestyle="--", linewidth=2)
    axis.text(
        stop,
        4.52,
        f"Safety factor of {factor.name.split()[0]} stops here",
        ha="center",
        va="bottom",
        fontsize=11,
        color=INK,
    )
    for count in range(1, 5):
        # The stopping point depends a little on the mix, so show the middle one.
        rows = targets[colors == count]
        used = rows @ np.array([learned.weights[p] for p in labels.products])
        charge = (rows > 0) @ np.array([learned.per_color.get(p, 0) for p in labels.products])
        stops = (learned.most - charge) / (used / rows.sum(axis=1)) / 1000
        x = float(np.median(stops))
        axis.plot(
            [x, x],
            [count - 0.42, count + 0.42],
            color="#0B7F61",
            linewidth=4,
            solid_capstyle="butt",
        )
        axis.text(
            x + 0.8,
            count + 0.43,
            f"{x:.0f}",
            fontsize=10.5,
            color=INK,
            va="center",
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8},
        )
    axis.plot([], [], color="#0B7F61", linewidth=4, label="Learned limit stops here")
    names = ["One color", "Two colors", "Three colors", "Four colors"]
    axis.set_yticks(range(1, 5), names, fontsize=11.5)
    axis.set_ylim(0.45, 4.85)
    axis.set_xlim(75, 127)
    axis.set_xlabel("Liters asked for in the week (thousands)", fontsize=11, color=SOFT)
    axis.set_title(
        "The learned limit knows that every extra color costs time",
        loc="left",
        fontsize=15,
        color=INK,
        weight="bold",
        pad=36,
    )
    axis.legend(
        ncols=3,
        frameon=False,
        loc="lower left",
        bbox_to_anchor=(-0.01, 1.0),
        fontsize=10.5,
        labelcolor=INK,
    )
    axis.grid(axis="x", color=GRID)
    axis.set_axisbelow(True)
    axis.tick_params(length=0, colors=SOFT)
    axis.tick_params(axis="y", colors=INK)
    axis.spines[:].set_visible(False)
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


METHOD_LOOK = {
    "Rough capacity": (SOFT, ":", "s"),
    "Learned, line": ("#1D5FB8", "--", "^"),
    "Learned, line + colors": ("#0B7F61", "-", "o"),
}


def draw_comparison(summary: list[dict], methods, path: str) -> None:
    """The main chart: real cost against the tuned safety factor, as cleaning takes longer.

    Lines join the middle result of the demand sets. Bars show the lowest and highest.
    """
    levels = list(dict.fromkeys(row["level"] for row in summary))
    times = list(dict.fromkeys(row["cleaning"] for row in summary))
    names = {"0": "None", "0.5": "Half", "1": "Standard", "2": "Double"}
    fig, axes = plt.subplots(1, len(levels), figsize=(13, 5.4), sharey=True, squeeze=False)
    for axis, level in zip(axes[0], levels, strict=True):
        axis.axhline(0, color=INK, linewidth=1.5)
        for n, method in enumerate(methods):
            color, dash, marker = METHOD_LOOK[method]
            rows = [r for r in summary if r["method"] == method and r["level"] == level]
            x = [times.index(r["cleaning"]) + (n - 1) * 0.12 for r in rows]
            middle = [100 * r["cost_against_factor"] for r in rows]
            low = [m - 100 * r["lowest"] for m, r in zip(middle, rows, strict=True)]
            high = [100 * r["highest"] - m for m, r in zip(middle, rows, strict=True)]
            axis.errorbar(
                x,
                middle,
                yerr=[low, high],
                color=color,
                linestyle=dash,
                marker=marker,
                markersize=7,
                linewidth=2.2,
                elinewidth=1.3,
                label=method,
            )
        axis.set_title(
            f"{level.capitalize()} demand", loc="left", fontsize=12.5, color=INK, weight="bold"
        )
        axis.set_xticks(range(len(times)), [names[t] for t in times], fontsize=10.5)
        axis.set_xlabel("Cleaning time", fontsize=10.5, color=SOFT)
        axis.set_xlim(-0.4, len(times) - 0.6)
        axis.yaxis.set_major_formatter(lambda value, _: f"{value:+.0f}%" if value else "0%")
        axis.grid(axis="y", color=GRID)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=SOFT)
        axis.spines[:].set_visible(False)
    axes[0][0].set_ylabel("Real cost against a tuned safety factor", fontsize=11, color=SOFT)
    handles, labels = axes[0][0].get_legend_handles_labels()
    handles.append(plt.Line2D([], [], color=INK, linewidth=1.5))
    fig.legend(
        handles,
        [*labels, "Tuned safety factor"],
        ncols=4,
        frameon=False,
        fontsize=11,
        loc="lower left",
        bbox_to_anchor=(0.06, 0.93),
        labelcolor=INK,
    )
    fig.suptitle(
        "Real cost of each plan. Below the line is cheaper",
        x=0.07,
        y=1.07,
        ha="left",
        fontsize=15,
        color=INK,
        weight="bold",
    )
    fig.tight_layout()
    fig.text(
        0.07,
        -0.03,
        "Points show the middle of 10 demand sets, and bars the lowest and highest. "
        "Costs use the best schedules found.",
        fontsize=10,
        color=SOFT,
    )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_two_plans(rows: list[dict], methods: dict[str, str], path: str) -> None:
    """The lead picture: what two plans asked for each week, and what the floor could not make.

    `methods` gives the title of each half. Takes the rows of results/two-plans.csv.
    """
    products = list(dict.fromkeys(row["product"] for row in rows))
    paint = dict(zip(products, PAINT, strict=True))
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.6), sharey=True)
    for axis, (method, title) in zip(axes, methods.items(), strict=True):
        mine = [row for row in rows if row["method"] == method]
        missing_in_all = 0
        for week in dict.fromkeys(row["week"] for row in mine):
            bottom, missing = 0.0, 0.0
            for row in (r for r in mine if r["week"] == week):
                made = float(row["made"]) / 1000
                missing += float(row["planned"]) / 1000 - made
                axis.bar(
                    int(week),
                    made,
                    0.78,
                    bottom,
                    color=paint[row["product"]],
                    edgecolor=INK,
                    linewidth=0.7 if made else 0,
                )
                bottom += made
            missing_in_all += missing
            if missing < 0.05:
                continue
            axis.bar(
                int(week), missing, 0.78, bottom, color=BROKE, edgecolor="#B0570A", hatch="////"
            )
            axis.text(
                int(week),
                bottom + missing + 1.5,
                f"{missing:.0f}" if missing >= 0.5 else "<1",
                ha="center",
                fontsize=11,
                color=INK,
            )
        axis.set_title(title, loc="left", fontsize=13, color=INK, weight="bold", pad=24)
        axis.text(
            0,
            1.025,
            f"{missing_in_all:.0f} thousand liters missing over 12 weeks",
            transform=axis.transAxes,
            fontsize=11.5,
            color=SOFT,
        )
        axis.set_xticks(range(1, 13))
        axis.set_xlabel("Week", fontsize=11, color=SOFT)
        axis.set_xlim(0.4, 12.6)
        axis.grid(axis="y", color=GRID)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=SOFT, labelsize=10.5)
        axis.spines[:].set_visible(False)
    axes[0].set_ylabel("Thousand liters", fontsize=11, color=SOFT)
    boxes = [Rectangle((0, 0), 1, 1, facecolor=paint[p], edgecolor=INK) for p in products]
    boxes.append(Rectangle((0, 0), 1, 1, facecolor=BROKE, edgecolor="#B0570A", hatch="////"))
    fig.tight_layout(w_pad=3)
    fig.legend(
        boxes,
        [*products, "Planned, but could not be made (thousand liters)"],
        ncols=5,
        frameon=False,
        fontsize=11,
        loc="upper left",
        bbox_to_anchor=(0.04, 0.02),
        labelcolor=INK,
    )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def draw_caution(rows: list[dict], path: str) -> None:
    """What playing safe costs: weeks held against real cost, for every setting tried.

    Takes the rows of results/tuning.csv for one cleaning time.
    """
    looks = {
        "Safety factor": (INK, "-", "D"),
        "Learned, line": METHOD_LOOK["Learned, line"],
        "Learned, line + colors": METHOD_LOOK["Learned, line + colors"],
    }
    fig, axis = plt.subplots(figsize=(11, 6))
    for method, (color, dash, marker) in looks.items():
        mine = [row for row in rows if row["method"] == method]
        x = [100 * int(row["held_within_1_percent"]) / int(row["weeks"]) for row in mine]
        y = [float(row["real_cost"]) / 1e6 for row in mine]
        axis.plot(x, y, color=color, linestyle=dash, marker=marker, markersize=8, linewidth=2)
        for row, across, up in zip(mine, x, y, strict=True):
            value = float(row["value"])
            name = f"{value:.0%}" if method == "Safety factor" else f"{value:+.0%}"
            name = "0" if value == 0 else name
            # Blue labels go to the left and the rest to the right, so that they do not overlap.
            left = method == "Learned, line"
            axis.annotate(
                name,
                (across, up),
                (-9 if left else 9, -16 if name == "100%" or (left and value == -0.1) else 3),
                textcoords="offset points",
                ha="right" if left else "left",
                fontsize=10,
                color=INK,
                weight="bold" if row["chosen"] == "True" else "normal",
            )
    handles = [
        plt.Line2D([], [], color=c, linestyle=d, marker=m, markersize=8, linewidth=2)
        for c, d, m in looks.values()
    ]
    axis.legend(
        handles,
        looks,
        ncols=3,
        frameon=False,
        fontsize=11,
        loc="lower left",
        bbox_to_anchor=(-0.01, 1.0),
        labelcolor=INK,
    )
    axis.set_title(
        "What playing safe costs", loc="left", fontsize=15, color=INK, weight="bold", pad=36
    )
    axis.set_xlabel("Weeks held within 1% (share of 96)", fontsize=11, color=SOFT)
    axis.set_ylabel("Real cost, millions. Lower is better", fontsize=11, color=SOFT)
    axis.xaxis.set_major_formatter(lambda value, _: f"{value:.0f}%")
    axis.set_xlim(-8, 108)
    axis.grid(color=GRID)
    axis.set_axisbelow(True)
    axis.tick_params(length=0, colors=SOFT, labelsize=10.5)
    axis.spines[:].set_visible(False)
    fig.text(
        0.09,
        -0.02,
        "Labels show the safety factor or margin. Bold is the one picked, by lowest cost. "
        "Tuning demand, standard cleaning time.",
        fontsize=10,
        color=SOFT,
    )
    fig.savefig(path, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
