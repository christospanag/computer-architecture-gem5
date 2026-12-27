#!/usr/bin/env python3
"""Σχεδιάζει όλα τα γραφήματα της αναφοράς από τα CSV και τα stats.txt.

Χρήση: python3 scripts/plots.py        (γράφει plots/*.png)

Γραφήματα των οποίων τα δεδομένα δεν υπάρχουν ακόμη παραλείπονται με μήνυμα.
"""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from collect_stats import read_stats
from run import REPO

RESULTS, PLOTS = REPO / "results", REPO / "plots"
BLUE, ORANGE, GRAY = "tab:blue", "tab:orange", "gray"
SERIES = {"jacobi2d": BLUE, "gapbs_pr": ORANGE}
BENCHES = ["bzip2", "gapbs_pr", "sha", "qsort", "jacobi2d"]

plt.rcParams.update({"figure.dpi": 130, "savefig.bbox": "tight", "font.size": 9,
                     "axes.grid": True, "axes.axisbelow": True, "grid.alpha": 0.4})


def table(name):
    with open(RESULTS / name) as f:
        return list(csv.DictReader(f))


def stats(*parts):
    return read_stats(RESULTS.joinpath(*parts, "stats.txt"))


def save(fig, name):
    PLOTS.mkdir(exist_ok=True)
    fig.savefig(PLOTS / f"{name}.png")
    plt.close(fig)


def barh(ax, labels, values, fmt, log=False):
    ax.barh(range(len(labels)), values, height=0.6, color=BLUE)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    if log:
        ax.set_xscale("log")
        ax.set_xlim(max(min(values) / 3, 1e-7), max(values) * 12)
    else:
        ax.set_xlim(0, max(values) * 1.25)
    for i, v in enumerate(values):
        ax.annotate(fmt(v), (v, i), xytext=(4, 0), textcoords="offset points", va="center")


def benchmarks():
    """Μέρος 2, Βήμα 1, ερώτημα 2: ένα μικρό γράφημα ανά μέγεθος."""
    s = {b: stats("part2_step1", b) for b in BENCHES}
    panels = [
        ("Χρόνος εκτέλεσης (ms)", lambda r: r["simSeconds"] * 1e3, "{:.0f}", False),
        ("CPI", lambda r: r["cpi"], "{:.2f}", False),
        ("Εντολές (εκατομμύρια)", lambda r: r["simInsts"] / 1e6, "{:.0f}", False),
        ("L1D miss rate (%, λογαριθμικός άξονας)", lambda r: r["l1d_miss_rate"] * 100, "{:.2g}", True),
        ("L1I miss rate (%, λογαριθμικός άξονας)", lambda r: r["l1i_miss_rate"] * 100, "{:.2g}", True),
        ("L2 miss rate (%)", lambda r: r["l2_miss_rate"] * 100, "{:.1f}", False)]
    fig, axes = plt.subplots(2, 3, figsize=(11, 5))
    for ax, (title, value, fmt, log) in zip(axes.flat, panels):
        barh(ax, BENCHES, [value(s[b]) for b in BENCHES], fmt.format, log)
        ax.set_title(title)
    fig.tight_layout()
    save(fig, "part2_benchmarks")


def frequency():
    """Μέρος 2, Βήμα 1, ερώτημα 3: μετρήσεις και μοντέλο T = A/f + M."""
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4))
    for ax, b in zip(axes, ("jacobi2d", "sha")):
        t = {1: stats("part2_freq", f"{b}_1GHz"), 2: stats("part2_step1", b),
             2.75: stats("part2_freq", f"{b}_2.75GHz"), 4: stats("part2_freq", f"{b}_4GHz")}
        t = {f: r["simSeconds"] * 1e3 for f, r in t.items()}
        a = 2 * (t[1] - t[2])  # το μοντέλο βγαίνει μόνο από το 1 και τα 2 GHz
        m = t[1] - a
        x = [1 + i * 0.05 for i in range(61)]
        ax.plot(x, [a / f + m for f in x], color=BLUE, label=f"μοντέλο {a:.1f}/f + {m:.1f}")
        ax.plot(x, [t[1] / f for f in x], color=GRAY, lw=1.2, ls="--", label="τέλεια κλιμάκωση")
        ax.plot(list(t), list(t.values()), "o", color=ORANGE, ms=7, label="gem5")
        ax.set(title=b, xlabel="Συχνότητα CPU (GHz)", ylabel="Χρόνος (ms)", ylim=(0, None))
        ax.legend()
    fig.tight_layout()
    save(fig, "part2_frequency")


def sweep():
    """Μέρος 2, Βήμα 2: επίδραση κάθε παράγοντα στο CPI."""
    base = {"l1i_size": "32KiB", "l1i_assoc": "2", "l1d_size": "64KiB", "l1d_assoc": "2",
            "l2_size": "2MiB", "l2_assoc": "8", "cacheline_size": "64"}
    titles = {"l1i_size": "Μέγεθος L1I", "l1i_assoc": "Associativity L1I",
              "l1d_size": "Μέγεθος L1D", "l1d_assoc": "Associativity L1D",
              "l2_size": "Μέγεθος L2", "l2_assoc": "Associativity L2",
              "cacheline_size": "Γραμμή cache (B)"}

    def number(text):
        return float(text.removesuffix("KiB")) if "KiB" in text else (
            1024 * float(text.removesuffix("MiB")) if "MiB" in text else float(text))

    fig, axes = plt.subplots(2, 4, figsize=(12, 5.4), sharey=True)
    for ax, (factor, title) in zip(axes.flat, titles.items()):
        for b, color in SERIES.items():
            points = {base[factor]: stats("part2_step1", b)["cpi"]}
            for d in (RESULTS / "part2_sweep" / b).glob(f"{factor}_*"):
                if (d / "cmd.txt").exists():
                    points[d.name.removeprefix(factor + "_")] = read_stats(d / "stats.txt")["cpi"]
            labels = sorted(points, key=number)
            ax.plot(range(len(labels)), [points[v] for v in labels], "o-", color=color, label=b)
            ax.set_xticks(range(len(labels)), labels)
        ax.set(title=title, ylim=(0, 7.5))
    for ax in axes[:, 0]:
        ax.set_ylabel("CPI")
    axes[1, 3].axis("off")
    axes[1, 3].legend(*axes[0, 0].get_legend_handles_labels(), loc="center left", fontsize=11)
    fig.tight_layout()
    save(fig, "part2_sweep")


def cost():
    """Μέρος 2, Βήμα 3: CPI ως προς κόστος και μέτωπο Pareto."""
    rows = table("part2_cost.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, (b, color) in zip(axes, SERIES.items()):
        runs = [(float(r["cost"]), float(r["cpi"]), r["pareto"] == "1") for r in rows
                if r["benchmark"] == b]
        ax.plot(*zip(*[r[:2] for r in runs if not r[2]]), "o", color="lightgray", mec="gray",
                label="υπόλοιπα συστήματα")
        ax.plot(*zip(*sorted(r[:2] for r in runs if r[2])), "o-", color=color,
                label="μέτωπο Pareto")
        ax.set(title=b, xlabel="Κόστος (1 = μία L1 32 KiB, 2-way)", ylabel="CPI", ylim=(0, None))
        ax.legend()
    fig.tight_layout()
    save(fig, "part2_cost")


def speed():
    """Μέρος 3, ερώτημα 2: ρυθμός εξομοίωσης."""
    rows = table("part3/speed.csv")
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    rates = [float(r["insns_per_s"]) / 1e6 for r in rows]
    barh(ax, [r["tool"] for r in rows], rates, lambda v: f"{v:,.0f}" if v >= 10 else f"{v:.2f}", True)
    ax.set_xlabel("Εκατομμύρια εντολές ανά δευτερόλεπτο (λογαριθμικός άξονας)")
    save(fig, "part3_speed")


def mystery():
    """Μέρος 4, ερώτημα 1: misses κάθε φάσης στα sweeps του QEMU."""
    phase1, phase2 = "0x400910", "0x400a10"
    panels = [("s", "line", "Γραμμή cache (B)", "Γραμμή (L1D 4 KiB): βρίσκει το s"),
              ("W", "size_KiB", "Μέγεθος L1D (KiB)", "Μέγεθος (64 sets): βρίσκει το W"),
              ("k", "assoc", "Associativity", "Associativity (512 sets): βρίσκει το k")]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.7))
    for ax, (name, column, xlabel, title) in zip(axes, panels):
        rows = table(f"part4/qemu_sweep_{name}.csv")
        x = [int(r[column]) for r in rows]
        for pc, color, label in ((phase1, BLUE, "1η φάση (σάρωση)"),
                                 (phase2, ORANGE, "2η φάση (συγκρούσεις)")):
            ax.plot(x, [int(r[pc]) / 1e6 for r in rows], "o-", ms=4, color=color, label=label)
        ax.set(title=title, xlabel=xlabel, ylabel="Misses L1D (εκατομμύρια)", ylim=(-0.03, None))
        if name == "s":
            ax.set_xscale("log", base=2)
            ax.set_xticks(x, x)
            ax.legend()
    for ax, knee, text in ((axes[0], 8, "s = 8 B"), (axes[1], 352, "W = 352 KiB"),
                           (axes[2], 7, "k = 7")):
        ax.axvline(knee, color=GRAY, lw=1, ls="--")
        ax.annotate(text, (knee, 0.55), xycoords=("data", "axes fraction"),
                    xytext=(5, 0), textcoords="offset points")
    fig.tight_layout()
    save(fig, "part4_sweeps")


def mystery_cpi():
    """Μέρος 4, ερώτημα 3: CPI ως προς το associativity, με σταθερά sets."""
    ways = (1, 2, 4, 6, 7, 8)
    fig, ax = plt.subplots(figsize=(6, 3.4))
    cpi = [stats("part4", f"cpi_way4KiB_{w}w")["cpi"] for w in ways]
    ax.plot(ways, cpi, "o-", color=BLUE)
    for w, c in zip(ways, cpi):
        ax.annotate(f"{c:.2f}", (w, c), xytext=(0, 7), textcoords="offset points", ha="center")
    ax.set(xlabel="Associativity L1D (64 sets, 4 KiB ανά way)", ylabel="CPI (MinorCPU)",
           ylim=(0, max(cpi) * 1.2))
    save(fig, "part4_cpi")


if __name__ == "__main__":
    for plot in (benchmarks, frequency, sweep, cost, speed, mystery, mystery_cpi):
        try:
            plot()
            print(f"ok   {plot.__name__}")
        except FileNotFoundError as e:
            print(f"skip {plot.__name__}: λείπει {e.filename}")
