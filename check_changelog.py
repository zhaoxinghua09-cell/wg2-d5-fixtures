"""Check that CHANGELOG.md, history.json, index.json and manifest.json agree with each other.

Four checks, all internal consistency:
  1. the newest row in CHANGELOG.md equals manifest.json's version, and its case count equals index.json;
  2. every version recorded in history.json is named somewhere in CHANGELOG.md;
  3. every case id in index.json is named in CHANGELOG.md;
  4. CHANGELOG.md names no case id that index.json does not contain.

It cannot verify that the history is true - the old packages are not shipped here. What it prevents is
the failure mode a changelog actually suffers from: drifting out of step with the package it describes.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8", newline="") as f:
        return f.read()


def main():
    problems = []
    man = json.loads(read("manifest.json"))
    idx = json.loads(read("index.json"))
    hist = json.loads(read("history.json"))
    log = read("CHANGELOG.md")
    # fenced blocks are examples and templates, not claims; they are not scanned for case ids
    log_prose = re.sub(r"```.*?```", "", log, flags=re.S)

    ids = {c["id"] for fam in idx["families"] for c in fam["cases"]}

    rows = re.findall(r"^\|\s*(0\.1\.\d+)\s*\|\s*(\d+|-)\s*\|\s*(\d+|-)\s*\|", log, re.M)
    latest = man["version"]
    hit = [r for r in rows if r[0] == latest]
    if not hit:
        problems.append("manifest version %s has no row in CHANGELOG.md" % latest)
    else:
        _, members, cases = hit[0]
        if cases != "-" and int(cases) != len(ids):
            problems.append("CHANGELOG row %s says %s cases, index.json has %d" % (latest, cases, len(ids)))

    for row in hist["versions"]:
        v = row["version"]
        if not re.search(r"\b%s\b" % re.escape(v), log):
            problems.append("history.json records %s, CHANGELOG.md never names it" % v)

    for cid in sorted(ids):
        if not re.search(r"\b%s\b" % re.escape(cid), log_prose):
            problems.append("case %s is in index.json but never named in CHANGELOG.md" % cid)

    mentioned = set(re.findall(r"\b([A-Z]\d{1,2})\b", log_prose))
    for token in sorted(mentioned - ids):
        if token[0] in "ACPVRE":
            problems.append("CHANGELOG.md names %s, which is not a case id in index.json" % token)

    for p in problems[:20]:
        print("  " + p)
    if problems:
        print("RESULT: FAIL (%d)" % len(problems))
        return 3
    print("RESULT: PASS (changelog, history, index and manifest agree; %d cases, %d rows, %d history entries)"
          % (len(ids), len(rows), len(hist["versions"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())