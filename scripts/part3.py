#!/usr/bin/env python3
"""Μέρος 3: πλήθος εντολών, ταχύτητα εξομοίωσης και caches, QEMU και gem5.

Χρήση: python3 scripts/part3.py --aem <ΑΕΜ> {count,speed,total,caches}

Τα πειράματα της ταχύτητας τρέχουν ένα-ένα (ποτέ παράλληλα), ώστε να μην
αλλοιώνονται οι χρόνοι, και κρατάμε τον μικρότερο από 3 χρόνους για τον QEMU.
"""
import argparse
import csv
import re
import subprocess
import time

from collect_stats import read_stats
from params import params
from qemu_cache import KIB, PLUGINS, QEMU, run_cache
from run import BENCH, BENCHMARKS, BIN, GEM5, GEM5_DIR, MAX_INSTS, REPO, se

OUT = REPO / "results/part3"
CACHE = "dcachesize=65536,dassoc=2,dblksize=64,icachesize=32768,iassoc=2,iblksize=64"


def qemu(command, plugin=None):
    """Επιστρέφει (δευτερόλεπτα, έξοδος plugin) για κενό περιβάλλον."""
    cmd = [QEMU] + (["-plugin", f"{PLUGINS}/{plugin}", "-d", "plugin"] if plugin else [])
    start = time.perf_counter()
    done = subprocess.run([*cmd, *map(str, command)], env={}, check=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    return time.perf_counter() - start, done.stderr


def qemu_insns(command):
    return int(re.search(r"total insns: (\d+)", qemu(command, "libinsn.so")[1])[1])


def gem5(name, args):
    """Τρέχει τον gem5 και επιστρέφει (δευτερόλεπτα συνολικά, στατιστικά)."""
    out = OUT / name
    start = time.perf_counter()
    subprocess.run([str(GEM5), "-d", str(out), "-r", "-e", *args], cwd=GEM5_DIR, check=True)
    return time.perf_counter() - start, read_stats(out / "stats.txt")


def write(name, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row)


def count(p):
    """Ερώτημα 1: simInsts του gem5 εναντίον libinsn.so του QEMU."""
    rows = []
    for label, exe, args in (("hello", "hello_O2", []), ("sum_N", "sum_O2", [p["N"]]),
                             ("sum_2N", "sum_O2", [2 * p["N"]])):
        q = qemu_insns([BIN / exe, *args])
        _, stats = gem5(f"count_{label}", se(BIN / exe, *args, cpu="AtomicSimpleCPU", caches=()))
        g = int(stats["simInsts"])
        rows.append({"program": label, "qemu": q, "gem5": g, "difference": q - g})
    write("count.csv", rows)


def speed(p):
    """Ερώτημα 2: εντολές ανά δευτερόλεπτο κάθε εργαλείου.

    Οι ρυθμοί διαφέρουν κατά τάξεις μεγέθους, οπότε κάθε εργαλείο παίρνει N
    τέτοιο ώστε να τρέχει αρκετά δευτερόλεπτα χωρίς να κυριαρχεί η εκκίνηση.
    """
    rows = []
    for label, plugin, n in (("QEMU", None, 4_000_000_000),
                             ("QEMU + libinsn", "libinsn.so", 500_000_000),
                             ("QEMU + libcache", f"libcache.so,{CACHE}", 20_000_000)):
        command = [BIN / "sum_O2", n]
        seconds = min(qemu(command, plugin)[0] for _ in range(3))
        insns = 4 * n  # 4 εντολές ανά επανάληψη· η εκκίνηση (~10^5) είναι αμελητέα
        rows.append({"tool": label, "N": n, "insns": insns, "seconds": round(seconds, 3),
                     "insns_per_s": round(insns / seconds)})
    for cpu, n in (("AtomicSimpleCPU", 10_000_000), ("TimingSimpleCPU", 5_000_000),
                   ("MinorCPU", 2_000_000), ("O3CPU", 2_000_000)):
        name = "ArmO3CPU" if cpu == "O3CPU" else cpu
        seconds, stats = gem5(f"speed_{cpu}", se(BIN / "sum_O2", n, cpu=name))
        rows.append({"tool": f"gem5 {cpu}", "N": n, "insns": int(stats["simInsts"]),
                     "seconds": round(seconds, 3),
                     "insns_per_s": round(stats["simInsts"] / seconds)})
    write("speed.csv", rows)


def total(p):
    """Ερώτημα 2 (τέλος): όλες οι εντολές του B και εκτίμηση χρόνου MinorCPU."""
    exe, args = BENCHMARKS[p["B"]]
    insns = qemu_insns([BENCH / exe, *args.format(B=BENCH).split()])
    # Ρυθμός του MinorCPU στο ίδιο το benchmark, όχι στον απλό βρόχο του sum.
    rate = read_stats(REPO / "results/part2_step1" / p["B"] / "stats.txt")["hostInstRate"]
    write("total.csv", [{"benchmark": p["B"], "insns": insns, "minor_insns_per_s": rate,
                         "estimated_hours": round(insns / rate / 3600, 2)}])


def caches(p):
    """Ερώτημα 3: ίδιες caches στον QEMU και στον gem5 (results/part2_step1)."""
    name = p["B"] if p["B"] not in ("sha", "qsort") else "jacobi2d"
    exe, args = BENCHMARKS[name]
    q = run_cache([BENCH / exe, *args.format(B=BENCH).split()], (64 * KIB, 2, 64),
                  (32 * KIB, 2, 64), (2048 * KIB, 8, 64), MAX_INSTS)
    g = read_stats(REPO / "results/part2_step1" / name / "stats.txt")
    rows = []
    for cache in ("l1i", "l1d", "l2"):
        row = {"benchmark": name, "cache": cache}
        for tool, r in (("qemu", q), ("gem5", g)):
            accesses, misses = int(r[f"{cache}_accesses"]), int(r[f"{cache}_misses"])
            row |= {f"{tool}_accesses": accesses, f"{tool}_misses": misses,
                    f"{tool}_miss_rate": round(misses / accesses, 6)}
        rows.append(row)
    write("caches.csv", rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--aem", type=int, required=True)
    ap.add_argument("experiments", nargs="+", choices=["count", "speed", "total", "caches"])
    a = ap.parse_args()
    for experiment in a.experiments:
        globals()[experiment](params(a.aem))
