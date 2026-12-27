#!/usr/bin/env python3
"""Μαζεύει τα stats.txt πολλών εκτελέσεων του gem5 σε έναν πίνακα CSV.

Χρήση: python3 scripts/collect_stats.py results/part2 -o results/part2.csv

Κάθε φάκελος που περιέχει stats.txt γίνεται μία γραμμή. Αν ένα στατιστικό δεν
υπάρχει (π.χ. L2 σε σύστημα χωρίς L2), το κελί μένει κενό.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

# στήλη -> πιθανά ονόματα στο stats.txt (se.py, starter_se.py, stdlib)
CPU = r"(?:system\.cpu|system\.cpu_cluster\.cpus|board\.processor\.cores\.core)"
L1D = r"(?:system\.cpu\.dcache|system\.cpu_cluster\.cpus\.dcache|board\.cache_hierarchy\.l1dcaches)"
L1I = r"(?:system\.cpu\.icache|system\.cpu_cluster\.cpus\.icache|board\.cache_hierarchy\.l1icaches)"
L2 = r"(?:system\.l2|system\.cpu_cluster\.l2|board\.cache_hierarchy\.l2cache)"
COLUMNS = {
    "simSeconds": "simSeconds",
    "simTicks": "simTicks",
    "simInsts": "simInsts",
    "simOps": "simOps",
    "hostSeconds": "hostSeconds",
    "hostInstRate": "hostInstRate",
    "numCycles": CPU + r"\.numCycles",
    "cpi": CPU + r"\.cpi",
    "l1d_accesses": L1D + r"\.overallAccesses::total",
    "l1d_misses": L1D + r"\.overallMisses::total",
    "l1d_miss_rate": L1D + r"\.overallMissRate::total",
    "l1i_accesses": L1I + r"\.overallAccesses::total",
    "l1i_misses": L1I + r"\.overallMisses::total",
    "l1i_miss_rate": L1I + r"\.overallMissRate::total",
    "l2_accesses": L2 + r"\.overallAccesses::total",
    "l2_misses": L2 + r"\.overallMisses::total",
    "l2_miss_rate": L2 + r"\.overallMissRate::total",
}
PATTERNS = {k: re.compile(v + r"$") for k, v in COLUMNS.items()}


def read_stats(path: Path) -> dict:
    """Διαβάζει το πρώτο block στατιστικών ενός stats.txt."""
    row = {}
    with open(path) as f:
        for line in f:
            if line.startswith("---------- End"):
                break
            fields = line.split()
            if len(fields) < 2:
                continue
            for column, pattern in PATTERNS.items():
                if pattern.match(fields[0]):
                    row[column] = float(fields[1])
    # Ο TimingSimpleCPU/AtomicSimpleCPU δεν τυπώνει πάντα cpi.
    if "cpi" not in row and row.get("numCycles") and row.get("simInsts"):
        row["cpi"] = row["numCycles"] / row["simInsts"]
    return row


def collect(root: Path) -> list:
    rows = []
    for stats in sorted(root.rglob("stats.txt")):
        row = read_stats(stats)
        if not row:
            print(f"warning: κενό {stats}", file=sys.stderr)
            continue
        rows.append({"run": str(stats.parent.relative_to(root)), **row})
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("-o", "--output", type=Path)
    a = ap.parse_args()
    out = open(a.output, "w", newline="") if a.output else sys.stdout
    writer = csv.DictWriter(out, ["run", *COLUMNS])
    writer.writeheader()
    writer.writerows(collect(a.root))
