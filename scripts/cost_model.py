#!/usr/bin/env python3
"""Μέρος 2, Βήμα 3: συνάρτηση κόστους και επιλογή συστήματος ανά benchmark.

Χρήση: python3 scripts/cost_model.py        (γράφει results/part2_cost.csv)

    κόστος = Σ (L1I, L1D, L2) [ w·επιφάνεια/Α0 + (1-w)·διαρροή/Δ0 ],  w = 0.5

Α0 και Δ0: η επιφάνεια και η ισχύς διαρροής μιας L1 32 KiB, 2-way, 64 B. Άρα μία
μονάδα κόστους είναι «μία μικρή L1». Οι τιμές έρχονται από το CACTI (cacti.csv).
Η ταχύτητα μπαίνει ως περιορισμός: ο gem5 κρατάει σταθερά τα latencies (L1: 2
κύκλοι, L2: 20 κύκλοι στα 2 GHz), άρα μια cache με χρόνο πρόσβασης πάνω από
1 ns (L1) ή 10 ns (L2) θα έδινε CPI που δεν θα ίσχυε στην πράξη.

Βέλτιστο θεωρούμε το σύστημα με το μικρότερο CPI x κόστος^β. Το β λέει πόσο
βαραίνει το κόστος: β = 1 σημαίνει ότι διπλάσιο κόστος αξίζει μόνο για μισό CPI.
"""
import configparser
import csv

from collect_stats import read_stats
from run import REPO

W = 0.5
LIMIT_NS = {"L1": 1.0, "L2": 10.0}
KIB = 1024


def load_cacti():
    with open(REPO / "results/cacti.csv") as f:
        return {(r["level"], int(r["size_KiB"]), int(r["assoc"]), int(r["line"])):
                {k: float(r[k]) for k in ("area_mm2", "access_ns", "leak_mW")}
                for r in csv.DictReader(f)}


CACTI = load_cacti()
REF = CACTI["L1", 32, 2, 64]


def cache_cost(level, size, assoc, line):
    scale = 1.0
    if assoc == 7:  # το CACTI θέλει δύναμη του 2: παίρνουμε τα 7/8 μιας 8-way
        size, assoc, scale = size * 8 // 7, 8, 7 / 8
    c = CACTI[level, size, assoc, line]
    if c["access_ns"] > LIMIT_NS[level]:
        raise ValueError(f"{level} {size} KiB: {c['access_ns']} ns, δεν προλαβαίνει")
    return scale * (W * c["area_mm2"] / REF["area_mm2"] + (1 - W) * c["leak_mW"] / REF["leak_mW"])


def read_run(path):
    """CPI και γεωμετρία των caches, κατευθείαν από τα αρχεία της εκτέλεσης."""
    config = configparser.ConfigParser(interpolation=None, strict=False)
    config.read(path / "config.ini")
    line = int(config["system"]["cache_line_size"])
    row = {"line": line, "cpi": read_stats(path / "stats.txt")["cpi"], "cost": 0.0}
    for name, section, level in (("l1i", "system.cpu.icache", "L1"),
                                 ("l1d", "system.cpu.dcache", "L1"), ("l2", "system.l2", "L2")):
        size, assoc = int(config[section]["size"]) // KIB, int(config[section]["assoc"])
        row[name] = f"{size}/{assoc}"
        row["cost"] += cache_cost(level, size, assoc, line)
    return row


if __name__ == "__main__":
    rows = []
    for benchmark in ("jacobi2d", "gapbs_pr"):
        paths = [REPO / "results/part2_step1" / benchmark]
        for group in ("part2_sweep", "part2_best"):
            paths += sorted((REPO / "results" / group / benchmark).glob("*"))
        runs = [{"benchmark": benchmark, "run": p.name, **read_run(p)}
                for p in paths if (p / "cmd.txt").exists()]
        for r in runs:
            # Pareto: κανένα άλλο σύστημα δεν είναι φθηνότερο ΚΑΙ ταχύτερο.
            r["pareto"] = int(not any(o["cpi"] <= r["cpi"] and o["cost"] < r["cost"]
                                      or o["cpi"] < r["cpi"] and o["cost"] <= r["cost"]
                                      for o in runs))
        rows += sorted(runs, key=lambda r: r["cost"])
        print(f"\n{benchmark}\n  {'CPI':>6} {'κόστος':>7}  σύστημα (μόνο Pareto)")
        for r in sorted(runs, key=lambda r: r["cost"]):
            if r["pareto"]:
                print(f"  {r['cpi']:6.3f} {r['cost']:7.1f}  L1I {r['l1i']} L1D {r['l1d']} "
                      f"L2 {r['l2']} γραμμή {r['line']}")
        for beta in (0, 0.25, 0.5, 1):
            best = min(runs, key=lambda r: r["cpi"] * r["cost"] ** beta)
            print(f"  β={beta}: {best['run']} (CPI {best['cpi']:.3f}, κόστος {best['cost']:.1f})")
    for r in rows:
        r["cost"] = round(r["cost"], 3)
    with open(REPO / "results/part2_cost.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, ["benchmark", "run", "l1i", "l1d", "l2", "line",
                                    "cpi", "cost", "pareto"])
        writer.writeheader()
        writer.writerows(rows)
