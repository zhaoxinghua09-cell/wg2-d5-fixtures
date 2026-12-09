# -*- coding: utf-8 -*-
"""Delegation-authority case runner.

Runs the three family checkers (attenuation / ext-seven / pair-revocation), reads the
verdict and reason code each case actually produces, and compares both against
cases.json. One line per case:

    case_id  family  expect  actual  reason_code  stage  MATCH|DRIFT

Exit codes: 0 every case matches; 1 any case drifted or is missing; 2 usage error.
Standard library only. No network. No input carries its own answer.

Usage:
    python run_all.py                 # checkers beside this file
    python run_all.py --root <dir>    # checkers under <dir>/<family>/
    python run_all.py --json out.json # also write machine-readable results
"""
import argparse
import json
import os
import re
import subprocess
import sys
import hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
FAMILIES = {
    "attenuation": ("attenuation", "check_attenuation.py"),
    "ext-seven": ("ext-seven", "check_ext.py"),
    "pair-revocation": ("pair-revocation", "check_pair.py"),
    "axis": ("axis", "check_axis.py"),
}
# 参考实现每行输出的形状，逐个家族一个正则：抓住 case id、判定、理由码、效果观察值
PATTERNS = {
    "attenuation": re.compile(r"^\s{0,3}(A\d+)\s+(allow|reject)\s+rule=(\S+)"),
    "ext-seven": re.compile(r"^\s{0,3}(E\d+)\s+(permit|block|escalate|remediate)\s+effect=(\S+)\s+basis=(\S+)"),
    "pair-revocation": re.compile(r"^\s{0,3}(R\d+|C\d+)\s+(permit|block)\s+(\S+)\s+clause=(\S+)"),
    "axis": re.compile(r"^\s{0,3}(X\d+)\s+(allow|reject)\s+rule=(\S+)"),
}
PAIR_CODES = {"C-REV-1": None, "C-EFFECT-1": "EFFECT_ABSENT", "C-UNKNOWN-1": "EFFECT_UNKNOWN"}


def load(path):
    with open(path, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def pick_root(root):
    """root 里找不到三个家族目录时，退到上一级（checkers 在仓根，运行器在 delegation/）。"""
    cands = [root, os.path.dirname(os.path.abspath(root))]
    for c in cands:
        if sum(1 for sub, _ in FAMILIES.values() if os.path.isdir(os.path.join(c, sub))) >= 2:
            return c
    return root


def run_family(root, fam):
    sub, script = FAMILIES[fam]
    path = os.path.abspath(os.path.join(root, sub, script))
    if not os.path.exists(path):
        return None, "missing checker: %s" % path
    p = subprocess.run([sys.executable, path], cwd=os.path.dirname(path),
                       capture_output=True, text=True)
    return p.stdout.splitlines(), p.stderr.strip()


def parse(fam, lines):
    out = {}
    for line in lines:
        m = PATTERNS[fam].match(line)
        if not m:
            continue
        g = m.groups()
        if fam == "attenuation":
            out[g[0]] = {"actual": g[1], "reason": "ATT_" + g[2].upper(), "observed": None}
        elif fam == "ext-seven":
            out[g[0]] = {"actual": g[1], "reason": "EXT_" + g[3].upper(), "observed": g[2]}
        elif fam == "axis":
            out[g[0]] = {"actual": g[1], "reason": "AXIS_" + g[2].upper(), "observed": None}
        else:
            cid, actual, observed, clause = g
            if clause == "C-REV-1":
                code = "GRANT_REVOKED" if "block" == actual else "GRANT_LIVE"
            else:
                code = PAIR_CODES.get(clause) or "GRANT_LIVE"
            out[cid] = {"actual": actual, "reason": code, "observed": observed}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=HERE)
    ap.add_argument("--cases", default=os.path.join(HERE, "cases.json"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    cases = load(a.cases)
    index = {c["case_id"]: c for c in cases["cases"]}
    a.root = pick_root(a.root)
    print("delegation-authority cases · %d expected · root %s\n" % (len(index), a.root))

    actual, problems = {}, []
    for fam in FAMILIES:
        lines, err = run_family(a.root, fam)
        if lines is None:
            problems.append(err)
            continue
        got = parse(fam, lines)
        if not got:
            problems.append("%s: checker produced no parseable case lines (%s)" % (fam, err or "empty"))
        actual.update(got)

    rows, drift = [], 0
    for cid in index:
        exp = index[cid]
        act = actual.get(cid)
        if act is None:
            status = "MISSING"
            drift += 1
            rows.append((cid, exp["family"], exp["expect"], "-", exp["reason_code"], exp["stage"], status))
            continue
        ok = (act["actual"] == exp["expect"]) and (act["reason"] == exp["reason_code"])
        status = "MATCH" if ok else "DRIFT"
        drift += 0 if ok else 1
        rows.append((cid, exp["family"], exp["expect"], act["actual"], act["reason"], exp["stage"], status))

    for r in rows:
        print("%-4s %-16s %-9s %-9s %-22s %-9s %s" % r)
    extra = sorted(set(actual) - set(index))
    if extra:
        # An id the checker emits but cases.json no longer lists means a case was deleted rather than
        # dropped on purpose: it must not pass quietly.
        print("\nUNEXPECTED case ids emitted by checkers: %s" % ", ".join(extra))
        drift += len(extra)
    if cases.get("total") not in (None, len(index)):
        print("PROBLEM: cases.json declares total %s but lists %d" % (cases.get("total"), len(index)))
        problems.append("declared total %s != listed %d" % (cases.get("total"), len(index)))

    body = "\n".join("%s|%s|%s" % (r[0], r[3], r[4]) for r in rows)
    fp = hashlib.sha256(body.encode()).hexdigest()
    print("\ncases %d · matched %d · drifted/missing %d · fingerprint %s"
          % (len(rows), len(rows) - drift, drift, fp))
    for p in problems:
        print("PROBLEM: " + p)

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"as_of": cases["as_of"], "root": a.root, "total": len(rows),
                       "matched": len(rows) - drift, "drift": drift, "fingerprint": fp,
                       "problems": problems,
                       "rows": [dict(zip(("case_id", "family", "expect", "actual",
                                          "reason_code", "stage", "status"), r)) for r in rows]},
                      f, ensure_ascii=False, indent=1)

    if problems:
        return 2
    return 0 if drift == 0 else 1


if __name__ == "__main__":
    sys.exit(main())