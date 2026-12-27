#!/usr/bin/env python3
"""Μέρος 4: sweeps του mystery_aarch64 στον QEMU για τα W, s και k.

Χρήση: python3 scripts/mystery_sweep.py <mystery_aarch64> <ΑΕΜ> -o results/part4

Σε κάθε sweep αλλάζει ένα μόνο μέγεθος και το πλήθος των sets μένει δύναμη του 2:

  s: η γραμμή μεγαλώνει (4..1024 B) σε cache 4 KB, πολύ μικρότερη του W. Κάθε
     πέρασμα του πίνακα αστοχεί μία φορά ανά γραμμή που αγγίζει: όσο γραμμή <= s
     τα misses είναι σταθερά, και μετά πέφτουν ως s/γραμμή.
  W: 64 sets x 64 B, άρα κάθε way είναι 4 KB: μεγέθη 16..512 KB, με βήμα
     8 KB (4 KB γύρω από το γόνατο).
     Με LRU και σειριακό διάβασμα τα misses μηδενίζονται μόλις χωρέσει το W.
  k: σταθερά sets (512 x 64 B = 32 KB ανά way), associativity 1..16. Τα misses
     της 2ης φάσης μηδενίζονται μόλις οι ways γίνουν k.

Τα misses γράφονται και ανά εντολή (PC): οι δύο φάσεις είναι διαφορετικοί βρόχοι,
άρα διαφορετικά PC, και έτσι ξεχωρίζουν ακόμη κι όταν αστοχούν και οι δύο.
"""
import argparse
import csv
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from qemu_cache import KIB, run_cache

SWEEPS = {
    "s": [(4 * KIB, 4, line) for line in (4, 8, 16, 32, 64, 128, 256, 512, 1024)],
    "W": [(ways * 4 * KIB, ways, 64) for ways in range(4, 129, 2)]
         + [(ways * 4 * KIB, ways, 64) for ways in range(81, 93, 2)],
    "k": [(ways * 32 * KIB, ways, 64) for ways in range(1, 17)],
    # Απόσταση ομάδων: associativity 1, όλο και περισσότερα sets. Όσο ένα way
    # (sets x 64 B) δεν ξεπερνά την απόσταση των ομάδων, συγκρούονται όλες.
    "distance": [(sets * 64, 1, 64) for sets in (2 ** e for e in range(5, 17))],
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("binary")
    ap.add_argument("aem")
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("-j", type=int, default=os.cpu_count())
    a = ap.parse_args()
    SWEEPS["W"].sort()
    a.output.mkdir(parents=True, exist_ok=True)
    command = [os.path.abspath(a.binary), a.aem]
    for name, points in SWEEPS.items():
        with ThreadPoolExecutor(a.j) as pool:
            results = list(pool.map(lambda p: run_cache(command, p), points))
        # Κρατάμε ως στήλες τις 8 εντολές με τα περισσότερα misses στο sweep.
        totals = {}
        for r in results:
            for pc, (misses, _) in r["by_pc"].items():
                totals[pc] = totals.get(pc, 0) + misses
        top = sorted(totals, key=totals.get, reverse=True)[:8]
        with open(a.output / f"qemu_sweep_{name}.csv", "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["size_KiB", "assoc", "line", "accesses", "misses",
                             *[hex(pc) for pc in top]])
            for (size, assoc, line), r in zip(points, results):
                writer.writerow([size // KIB, assoc, line, r["l1d_accesses"], r["l1d_misses"],
                                 *[r["by_pc"].get(pc, (0, ""))[0] for pc in top]])
        print(f"{name}: {len(points)} εκτελέσεις")
