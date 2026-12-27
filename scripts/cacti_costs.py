#!/usr/bin/env python3
"""Επιφάνεια, χρόνος πρόσβασης και ενέργεια κάθε υποψήφιας cache με το CACTI 7.

Χρήση: python3 scripts/cacti_costs.py <φάκελος του CACTI> -o results/cacti.csv

Τεχνολογία 32 nm για όλες, ώστε να συγκρίνονται. Οι L1 μοντελοποιούνται με
παράλληλη ανάγνωση tags/data (normal), η L2 με σειριακή (sequential) και
transistors χαμηλής διαρροής, όπως συνηθίζεται στις πραγματικές ιεραρχίες.
"""
import argparse
import csv
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

KIB = 1024
FIELDS = {
    "access_ns": r"Access time \(ns\):\s*([\d.e+-]+)",
    "read_nJ": r"Total dynamic read energy per access \(nJ\):\s*([\d.e+-]+)",
    "leak_mW": r"Total leakage power of a bank \(mW\):\s*([\d.e+-]+)",
}
AREA = r"Cache height x width \(mm\):\s*([\d.]+) x ([\d.]+)"


def config(template, level, size, assoc, line):
    device = "itrs-hp" if level == "L1" else "itrs-lop"
    values = {
        "size (bytes)": size,
        "block size (bytes)": line,
        "associativity": assoc,
        "technology (u)": "0.032",
        # Η L1 δίνει έως 128 bit στον πυρήνα· η L2 στέλνει 32 B τη φορά, όσο το
        # πλάτος του L2XBar του gem5, ανεξάρτητα από το μέγεθος της γραμμής.
        "output/input bus width": 128 if level == "L1" else 256,
        "access mode (normal, sequential, fast) -":
            '"normal"' if level == "L1" else '"sequential"',
        "Data array cell type -": f'"{device}"',
        "Data array peripheral type -": f'"{device}"',
        "Tag array cell type -": f'"{device}"',
        "Tag array peripheral type -": f'"{device}"',
        "Cache level (L2/L3) -": '"L2"',
        "Add ECC -": '"false"',
    }
    lines = []
    for text in template.splitlines():
        for key, value in values.items():
            if text.startswith("-" + key):
                text = f"-{key} {value}"
        lines.append(text)
    return "\n".join(lines) + "\n"


def evaluate(cacti, template, point):
    level, size, assoc, line = point
    with tempfile.NamedTemporaryFile("w", suffix=".cfg") as f:
        f.write(config(template, *point))
        f.flush()
        out = subprocess.run(["./cacti", "-infile", f.name], cwd=cacti,
                             capture_output=True, text=True).stdout
    row = {"level": level, "size_KiB": size // KIB, "assoc": assoc, "line": line}
    area = re.search(AREA, out)
    if not area:
        return None  # το CACTI δεν βρήκε έγκυρη οργάνωση για αυτόν τον συνδυασμό
    row["area_mm2"] = round(float(area[1]) * float(area[2]), 5)
    for name, pattern in FIELDS.items():
        row[name] = float(re.search(pattern, out)[1])
    return row


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cacti", type=Path)
    ap.add_argument("-o", "--output", type=Path, required=True)
    a = ap.parse_args()
    template = (a.cacti / "cache.cfg").read_text()
    points = [("L1", s * KIB, w, b) for s, w, b in
              product((16, 32, 64, 128, 256), (1, 2, 4, 8), (32, 64, 128, 256))]
    points += [("L2", s * KIB, w, b) for s, w, b in
               product((256, 512, 1024, 2048, 4096), (2, 4, 8, 16), (32, 64, 128, 256))]
    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(lambda p: evaluate(a.cacti, template, p), points))
    missing = [p for p, r in zip(points, rows) if r is None]
    rows = [r for r in rows if r]
    with open(a.output, "w", newline="") as f:
        writer = csv.DictWriter(f, rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} σημεία, χωρίς λύση: {missing}")
