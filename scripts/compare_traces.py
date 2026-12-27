#!/usr/bin/env python3
"""Μέρος 3, ερώτημα 1b: πού αποκλίνουν οι εκτελέσεις του QEMU και του gem5.

Χρήση: python3 scripts/compare_traces.py <binary> <qemu execlog> <gem5 trace>

  qemu-aarch64 -plugin libexeclog.so -d plugin -D qemu.trace <binary>
  gem5.opt --debug-flags=ExecEnable,ExecUser,ExecKernel,ExecMacro,ExecSymbol \
      --debug-file=gem5.trace se.py --cpu-type=AtomicSimpleCPU -c <binary>

Τυπώνει (1) τις συναρτήσεις με διαφορετικό πλήθος εντολών και (2) τα πρώτα
σημεία όπου οι δύο ακολουθίες PC χωρίζουν. Το ExecMicro μένει κλειστό, ώστε
κάθε γραμμή του gem5 να είναι μία εντολή και όχι ένα micro-op.
"""
import bisect
import re
import subprocess
import sys
from collections import Counter
from difflib import SequenceMatcher


def symbols(binary):
    out = subprocess.run(["aarch64-linux-gnu-nm", "-n", binary],
                         capture_output=True, text=True, check=True).stdout
    table = [(int(a, 16), n) for a, t, n in (l.split() for l in out.splitlines()
             if len(l.split()) == 3) if t in "tTiWw" and not n.startswith("$")]
    return [a for a, _ in table], [n for _, n in table]


def qemu_pcs(path):
    # "0, 0x400640, 0xd503201f, "nop""
    return [int(l.split(", ")[1], 16) for l in open(path) if l.startswith("0, 0x")]


def gem5_pcs(path):
    # "500: system.cpu: 0x400684 @_start+4    :   movz ..."
    return [int(m[1], 16) for m in (re.search(r": (0x[0-9a-f]+) @", l) for l in open(path)) if m]


if __name__ == "__main__":
    binary, qemu_path, gem5_path = sys.argv[1:4]
    addresses, names = symbols(binary)

    def function(pc):
        return names[max(bisect.bisect_right(addresses, pc) - 1, 0)]

    q, g = qemu_pcs(qemu_path), gem5_pcs(gem5_path)
    cq, cg = Counter(map(function, q)), Counter(map(function, g))
    print(f"σύνολο: qemu {len(q)}, gem5 {len(g)}, διαφορά {len(q) - len(g)}\n")
    print(f"{'συνάρτηση':36}{'qemu':>8}{'gem5':>8}{'διαφορά':>9}")
    for name in sorted(cq | cg, key=lambda n: -abs(cq[n] - cg[n])):
        if cq[name] != cg[name]:
            print(f"{name:36}{cq[name]:8}{cg[name]:8}{cq[name] - cg[name]:+9}")

    print("\nπρώτες αποκλίσεις (PC πριν τον χωρισμό -> επόμενο PC σε κάθε εργαλείο)")
    i = j = found = 0
    while i < len(q) and j < len(g) and found < 25:
        if q[i] == g[j]:
            i, j = i + 1, j + 1
            continue
        print(f"εντολή {i:6}: {q[i-1]:#x} {function(q[i-1])} -> "
              f"qemu {q[i]:#x} {function(q[i])} | gem5 {g[j]:#x} {function(g[j])}")
        found += 1
        # Επανασυγχρονισμός: το πρώτο κοινό μπλοκ 12 PC σε παράθυρο 4000 εντολών.
        match = next((m for m in SequenceMatcher(None, q[i:i+4000], g[j:j+4000],
                      autojunk=False).get_matching_blocks() if m.size >= 12), None)
        if not match:
            print("  (δεν ξανασυγκλίνουν στο παράθυρο)")
            break
        i, j = i + match.a, j + match.b
