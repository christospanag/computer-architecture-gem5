#!/usr/bin/env python3
"""Μέρος 2, Βήμα 2: γρήγορη διερεύνηση των caches με το libcache.so του QEMU.

Χρήση: python3 scripts/prefilter.py -o results/part2_prefilter.csv

Ο QEMU δεν δίνει CPI, αλλά δείχνει σε δευτερόλεπτα ποιες αλλαγές δεν αγγίζουν
καθόλου τα misses, ώστε να μην ξοδευτεί γι' αυτές χρόνος στον gem5. Αλλάζει ένας
παράγοντας κάθε φορά γύρω από το βασικό σύστημα του Βήματος 1.
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor

from qemu_cache import KIB, run_cache
from run import BENCH, BENCHMARKS, MAX_INSTS

BASE = {"l1i_size": 32, "l1i_assoc": 2, "l1d_size": 64, "l1d_assoc": 2,
        "l2_size": 2048, "l2_assoc": 8, "cacheline_size": 64}
FACTORS = {
    "l1i_size": [4, 8, 16, 32, 64, 128],
    "l1i_assoc": [1, 2, 4, 8],
    "l1d_size": [8, 16, 32, 64, 128, 192],
    "l1d_assoc": [1, 2, 4, 8, 16],
    "l2_size": [256, 512, 1024, 2048, 4096],
    "l2_assoc": [1, 2, 4, 8, 16],
    "cacheline_size": [32, 64, 128, 256],
}


def evaluate(job):
    name, factor, value = job
    c = {**BASE, factor: value}
    if factor == "l1d_size" and value == 192:
        c["l1d_assoc"] = 3  # 192 KiB = 1024 sets x 3 ways x 64 B
    line = c["cacheline_size"]
    exe, args = BENCHMARKS[name]
    r = run_cache([BENCH / exe, *args.format(B=BENCH).split()],
                  (c["l1d_size"] * KIB, c["l1d_assoc"], line),
                  (c["l1i_size"] * KIB, c["l1i_assoc"], line),
                  (c["l2_size"] * KIB, c["l2_assoc"], line), MAX_INSTS)
    row = {"benchmark": name, "factor": factor, "value": value}
    # misses ανά 1000 εντολές: συγκρίσιμα μεταξύ των τριών caches
    for cache in ("l1i", "l1d", "l2"):
        row[f"{cache}_mpki"] = round(1000 * r[f"{cache}_misses"] / MAX_INSTS, 4)
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("-j", type=int, default=1)
    a = ap.parse_args()
    jobs = [(b, f, v) for b in ("jacobi2d", "gapbs_pr") for f, vs in FACTORS.items() for v in vs]
    with ThreadPoolExecutor(a.j) as pool:
        rows = list(pool.map(evaluate, jobs))
    with open(a.output, "w", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
