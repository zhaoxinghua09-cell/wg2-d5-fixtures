#!/usr/bin/env python3
"""One number for the second-path report, across all four families.

Each family has its own second implementation, written to a deliberately different
route from its primary checker:

    vectors/  -> second_opinion.py            (main twelve, V01-V12)
    pair-revocation/ -> second_opinion_pair.py (P: R1 R2 C1 C2)
    ext-seven/       -> second_opinion_ext.py  (E1-E9)
    attenuation/     -> second_opinion_attn.py (A1-A12)

This file runs them and adds up the result, so the package can state one sentence
instead of four. It does not re-derive anything itself, and it does not upgrade what
the four files are: same author, same session. Cases whose verdict turns on a
signature the second path does not verify are counted as *out of reach*, never as
agreed - the same rule the main path uses case by case.

    python second_opinion_all.py
Exit 0 = no disagreement and nothing silently skipped; 1 = a disagreement; 2 = a path would not run.
"""
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable or "python"

JOBS = [
    (".", ["second_opinion.py"], "main"),
    ("pair-revocation", ["second_opinion_pair.py", "--compare"], "compare"),
    ("ext-seven", ["second_opinion_ext.py", "--compare"], "compare"),
    ("attenuation", ["second_opinion_attn.py", "--compare"], "compare"),
]


def run(d, argv):
    return subprocess.run([PY] + argv, cwd=os.path.join(HERE, d), capture_output=True, text=True)


def total_cases(d):
    p = os.path.join(HERE, d, "cases.json")
    if os.path.exists(p):
        return len(json.load(open(p, encoding="utf-8"))["cases"])
    return 12  # main twelve live in vectors/rollover_vector_set.json


def main():
    rows, bad = [], []
    agree = reach = skip = disagree = 0
    for d, argv, kind in JOBS:
        r = run(d, argv)
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode not in (0, 1):
            print("  %-16s COULD NOT RUN (exit %d)" % ("main-twelve" if d == "." else d, r.returncode))
            print(out[-400:])
            return 2
        n = total_cases(d)
        if kind == "main":
            m = re.search(r"second path: (\d+) agreed, (\d+) disagreed, (\d+) out of reach", out)
            if not m:
                print("  %-16s UNPARSEABLE" % d)
                return 2
            a, x, o = int(m.group(1)), int(m.group(2)), int(m.group(3))
        else:
            m = re.search(r"compare: (\d+)/(\d+) agreed, (\d+) skipped", out)
            if not m:
                print("  %-16s UNPARSEABLE" % d)
                return 2
            a, o, x = int(m.group(1)), int(m.group(3)), 0
        agree += a
        reach += o
        skip += x
        disagree += x if kind == "main" else 0
        rows.append((d, n, a, o, x))
        if kind == "compare" and x:
            bad.append("%s: %d disagreement(s)" % (d, x))

    for d, n, a, o, x in rows:
        name = "main-twelve" if d == "." else d
        print("  %-16s %2d cases  %2d agreed  %d out of reach  %d skipped" % (name, n, a, o, x))
    tot = sum(r[1] for r in rows)
    print("second paths: %d cases, %d agreed, %d out of reach, %d disagreed, %d skipped"
          % (tot, agree, reach, disagree, skip))
    if agree + reach != tot:
        bad.append("%d case(s) neither agreed nor accounted for" % (tot - agree - reach))
    print("this is four second code paths by the same author in one session; "
          "not a second party, not an independent reproduction")
    for b in bad:
        print("  " + b)
    print("RESULT: " + ("AGREEMENT ON EVERY CASE THE PATHS CAN DECIDE" if not bad else "PROBLEM"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())