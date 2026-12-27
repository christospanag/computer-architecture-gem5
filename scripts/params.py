#!/usr/bin/env python3
"""Εξατομικευμένες παράμετροι της εκφώνησης, υπολογισμένες από το ΑΕΜ.

Χρήση: python3 scripts/params.py <ΑΕΜ>
"""
import sys

BENCHMARKS = ["bzip2", "gapbs_pr", "sha", "qsort", "jacobi2d"]  # B = ΑΕΜ mod 5


def params(aem: int) -> dict:
    return {
        "AEM": aem,
        "N": 10000 + 37 * (aem % 1000),
        "B": BENCHMARKS[aem % 5],
        "F": f"{1.5 + 0.25 * (aem % 9):g}GHz",
    }


if __name__ == "__main__":
    for key, value in params(int(sys.argv[1])).items():
        print(f"{key} = {value}")
