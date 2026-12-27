#!/usr/bin/env python3
"""Τρέχει τα πειράματα του gem5, παράλληλα, και κρατάει ό,τι χρειάζεται.

Χρήση:
    python3 scripts/run.py --aem <ΑΕΜ> part1 part2_step1 part2_freq part2_mem
    python3 scripts/run.py --aem <ΑΕΜ> part2_sweep -j 4
    python3 scripts/run.py --aem <ΑΕΜ> --list part1       (μόνο τύπωμα εντολών)

Κάθε εκτέλεση γράφει στο results/<ομάδα>/<όνομα>/ τα stats.txt, config.ini,
config.json και την ακριβή εντολή (cmd.txt). Όσες έχουν ήδη τελειώσει (αρχείο
cmd.txt) παραλείπονται, οπότε μια διακοπή δεν χάνει δουλειά.
"""
import argparse
import os
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from params import params

REPO = Path(__file__).resolve().parent.parent
GEM5_DIR = Path(os.environ.get("GEM5_DIR", Path.home() / "gem5"))
GEM5 = GEM5_DIR / "build/ARM/gem5.opt"
SE = GEM5_DIR / "configs/deprecated/example/se.py"
STARTER = GEM5_DIR / "configs/example/arm/starter_se.py"
BENCH = GEM5_DIR / "cpu_benchmarks"
BIN = REPO / "bin"
MYSTERY = Path(os.environ.get("MYSTERY", GEM5_DIR / "mystery_aarch64"))
MAX_INSTS = 100_000_000

# benchmark -> (εκτελέσιμο, ορίσματα), όπως στις εντολές της εκφώνησης
BENCHMARKS = {
    "bzip2": ("bzip2/src/bzip2_bench", "{B}/bzip2/data/input.mixed"),
    "gapbs_pr": ("gapbs_pr/src/gapbs_pr", "-f {B}/gapbs_pr/data/graph.sg -n 2"),
    "sha": ("sha/src/sha", "{B}/sha/data/input_large.asc {B}/sha/data/input_large.asc"),
    "qsort": ("qsort/src/qsort_large", "{B}/qsort/data/input_large.dat"),
    "jacobi2d": ("jacobi2d/src/jacobi2d", ""),
}


def se(binary, arguments="", cpu="MinorCPU", caches=("--caches",), extra=()):
    """Εντολή gem5 με το se.py."""
    cmd = [str(SE), f"--cpu-type={cpu}", *caches, *extra, "-c", str(binary)]
    if arguments:
        cmd += ["-o", str(arguments)]
    return cmd


def bench(name, *extra, cpu="MinorCPU"):
    """Εντολή gem5 για τις πρώτες 10^8 εντολές ενός benchmark, με L2."""
    exe, arguments = BENCHMARKS[name]
    return se(BENCH / exe, arguments.format(B=BENCH), cpu,
              ("--caches", "--l2cache"), (*extra, "-I", str(MAX_INSTS)))


def part1(p):
    n, sum2, sum0 = p["N"], BIN / "sum_O2", BIN / "sum_O0"
    runs = {
        "hello_minor": [str(STARTER), "--cpu=minor",
                        "tests/test-progs/hello/bin/arm/linux/hello"],
    }
    for cpu in ("TimingSimpleCPU", "MinorCPU"):
        # 3a: ίδιο σύστημα, διαφορετικό μοντέλο CPU
        runs[f"sum_{cpu}"] = se(sum2, n, cpu)
        # 3c: αλλάζει ένας παράγοντας κάθε φορά
        for clock in ("1GHz", "4GHz"):
            runs[f"sum_{cpu}_{clock}"] = se(sum2, n, cpu, extra=[f"--cpu-clock={clock}"])
        for mem in ("DDR3_2133_8x8", "DDR4_2400_8x8", "LPDDR2_S4_1066_1x32"):
            runs[f"sum_{cpu}_{mem}"] = se(sum2, n, cpu, extra=[f"--mem-type={mem}"])
    # 3d: ευθεία simInsts = α·N + β, για -O2 και -O0
    for opt, exe in (("O2", sum2), ("O0", sum0)):
        for k in (1, 2, 4):
            runs[f"linear_{opt}_{k}N"] = se(exe, k * n)
        runs[f"linear_{opt}_hello"] = se(BIN / f"hello_{opt}")
    # 4b: standard library εναντίον se.py
    runs["stdlib_my_se"] = [str(REPO / "scripts/my_se.py"), str(sum2), str(n)]
    runs["stdlib_se"] = se(sum2, n, caches=("--caches", "--l2cache"))
    return runs


def part2_step1(p):
    return {name: bench(name) for name in BENCHMARKS}


def part2_freq(p):
    # Ένα benchmark που εξαρτάται από τη μνήμη και ένα που μένει στις caches.
    return {f"{b}_{clock}": bench(b, f"--cpu-clock={clock}")
            for b in ("jacobi2d", "sha") for clock in ("1GHz", "4GHz", p["F"])}


def part2_mem(p):
    return {f"{p['B']}_DDR3_2133": bench(p["B"], "--mem-type=DDR3_2133_8x8")}


def part2_sweep(p):
    """Ένας παράγοντας κάθε φορά γύρω από το βασικό σύστημα του Βήματος 1."""
    factors = {
        "l1i_size": ["16KiB", "64KiB", "128KiB"],
        "l1i_assoc": [1, 4],
        "l1d_size": ["16KiB", "32KiB", "128KiB"],
        "l1d_assoc": [1, 4, 8],
        "l2_size": ["512KiB", "1MiB", "4MiB"],
        "l2_assoc": [2, 4, 16],
        "cacheline_size": [32, 128, 256],
    }
    return {f"{b}/{f}_{v}": bench(b, f"--{f}={v}")
            for b in ("jacobi2d", "gapbs_pr") for f, vs in factors.items() for v in vs}


def part2_best(p):
    """Συνδυασμοί που προκύπτουν από το part2_sweep (και το prefilter.py).

    Τα συστήματα με L2 256 KiB προστέθηκαν επειδή το φθηνότερο βέλτιστο έπεφτε
    στο όριο της αρχικής λίστας (512 KiB).

    Όνομα: L1I/ways - L1D/ways - L2/ways - γραμμή. Όλοι τηρούν L1I + L1D <= 256 KiB
    και L2 <= 4 MiB. Οι 224 KiB είναι 7 ways των 32 KiB (τα sets μένουν δύναμη του 2).
    """
    points = [
        (32, 2, 224, 7, 4096, 16, 256), (32, 2, 224, 7, 4096, 16, 128),
        (32, 2, 128, 8, 4096, 8, 256), (16, 2, 224, 7, 512, 8, 256),
        (16, 2, 128, 2, 1024, 8, 256), (16, 2, 64, 2, 512, 8, 256),
        (16, 2, 32, 2, 512, 8, 256), (16, 2, 16, 2, 512, 4, 256),
        (16, 2, 16, 2, 4096, 8, 256), (16, 2, 128, 2, 512, 8, 256),
        (16, 2, 16, 2, 256, 8, 256), (16, 2, 128, 2, 256, 8, 256),
    ]
    runs = {}
    for b in ("jacobi2d", "gapbs_pr"):
        for i, iw, d, dw, l2, l2w, line in points:
            runs[f"{b}/i{i}w{iw}_d{d}w{dw}_l2-{l2}w{l2w}_b{line}"] = bench(
                b, f"--l1i_size={i}KiB", f"--l1i_assoc={iw}", f"--l1d_size={d}KiB",
                f"--l1d_assoc={dw}", f"--l2_size={l2}KiB", f"--l2_assoc={l2w}",
                f"--cacheline_size={line}")
    return runs


def part3_caches(p):
    """Μέρος 3, ερώτημα 3c: ίδιο σύστημα, αλλά με CPU που μπλοκάρει σε κάθε
    προσπέλαση και προσκομίζει μία-μία τις εντολές, όπως «βλέπει» και ο QEMU."""
    return {"jacobi2d_TimingSimpleCPU": bench("jacobi2d", cpu="TimingSimpleCPU")}


def part4(p):
    """Μέρος 4: επιβεβαίωση των W, s, k και κόστος της 2ης φάσης σε CPI."""
    def mystery(cpu, size_kib, ways, line=64, l2=False, extra=()):
        return se(MYSTERY, p["AEM"], cpu, ("--caches", "--l2cache") if l2 else ("--caches",),
                  (f"--l1d_size={size_kib}KiB", f"--l1d_assoc={ways}",
                   f"--cacheline_size={line}", *extra))
    atomic, minor = "AtomicSimpleCPU", "MinorCPU"
    runs = {}
    # W: 64 sets x 64 B, το μέγεθος αλλάζει μόνο με τα ways
    for ways in (84, 87, 88, 92):
        runs[f"W_{4 * ways}KiB"] = mystery(atomic, 4 * ways, ways)
    # s: 32 KiB, 8-way, ώστε η 2η φάση να χωράει και να μένει μόνο η 1η
    for line in (8, 16, 32, 64):
        runs[f"s_line{line}"] = mystery(atomic, 32, 8, line)
    # k: way = 4 KiB (όσο μια σελίδα) και way = 32 KiB
    for way in (4, 32):
        for ways in (1, 2, 4, 5, 6, 7, 8):
            runs[f"k_way{way}KiB_{ways}w"] = mystery(atomic, way * ways, ways)
    # Κόστος σε CPI: ίδια sets, associativity γύρω από το k
    for ways in (1, 2, 4, 6, 7, 8):
        runs[f"cpi_way4KiB_{ways}w"] = mystery(minor, 4 * ways, ways, l2=True)
    # Υποψήφιες L1D με L1I 32 KiB (L1I + L1D <= 256 KiB)
    for size, ways, line in ((32, 8, 64), (64, 2, 64), (64, 8, 64), (128, 2, 64), (128, 8, 64),
                             (32, 8, 128), (64, 8, 128), (32, 8, 256), (64, 8, 256), (128, 8, 256)):
        runs[f"l1d_{size}KiB_{ways}w_{line}B"] = mystery(minor, size, ways, line, l2=True)
    return runs


GROUPS = {f.__name__: f for f in (part1, part2_step1, part2_freq, part2_mem, part2_sweep, part2_best, part3_caches, part4)}


def run_one(group, name, cmd):
    out = REPO / "results" / group / name
    done = out / "cmd.txt"
    if done.exists():
        return f"skip {group}/{name}"
    out.mkdir(parents=True, exist_ok=True)
    full = [str(GEM5), "-d", str(out), "-r", "-e", *cmd]  # -r -e: έξοδος σε αρχείο
    start = time.time()
    code = subprocess.run(full, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL, cwd=GEM5_DIR).returncode
    if code or not (out / "stats.txt").stat().st_size:
        return f"FAIL ({code}) {group}/{name}: δες {out}/simerr.txt"
    done.write_text(shlex.join(full) + "\n")
    return f"ok   {group}/{name} ({time.time() - start:.0f}s)"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--aem", type=int, required=True)
    ap.add_argument("-j", type=int, default=os.cpu_count())
    ap.add_argument("--list", action="store_true")
    ap.add_argument("groups", nargs="+", choices=GROUPS)
    a = ap.parse_args()
    p = params(a.aem)
    jobs = [(g, n, c) for g in a.groups for n, c in GROUPS[g](p).items()]
    if a.list:
        for g, n, c in jobs:
            print(f"{g}/{n}: {shlex.join(c)}")
        sys.exit()
    failed = 0
    with ThreadPoolExecutor(a.j) as pool:
        for message in pool.map(lambda j: run_one(*j), jobs):
            print(message, flush=True)
            failed += message.startswith("FAIL")
    sys.exit(bool(failed))
