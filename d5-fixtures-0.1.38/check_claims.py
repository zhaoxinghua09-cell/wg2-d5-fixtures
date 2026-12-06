#!/usr/bin/env python
"""Check the README's numbers against the package. Exit 0 if every claim is found, 3 otherwise.

Digests pin bytes, not sentences. This closes the gap between the two: each declared number is
recomputed from the files, formatted by its template, and searched for verbatim in README.md.
Standard library only; no network.
"""
import collections, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(p):
    return json.load(open(os.path.join(HERE, p), encoding="utf-8"))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


man = load("manifest.json")
cat = load("defects.json")
vs = load("vectors/rollover_vector_set.json")
mp = load("wg2_d5_coverage_v0.1.json")
ci = load("clause_index.json")
readme = open(os.path.join(HERE, "README.md"), encoding="utf-8").read()

counts = collections.Counter(m["wg2_outcome"] for m in mp["mapping"])
anch = collections.Counter(m["reason_anchor"].split(" ")[-1] for m in mp["mapping"])
anchors = ", ".join("%s=%d" % (k, v) for k, v in sorted(anch.items(), key=lambda kv: (-kv[1], kv[0])))
checks = len(re.findall(r"^# \d+[a-z]?\. ", open(os.path.join(HERE, "validate_manifest.py"), encoding="utf-8").read(), re.M))

facts = {
    "files": len(man["files"]),
    "checks": checks,
    "defects": len([d for d in cat["defects"] if d["id"] != "C1"]),
    "controls": len([d for d in cat["defects"] if d["expect"] == "PASS"]),
    "vectors": len(vs["vectors"]),
    "buckets_nonzero": len([k for k, v in counts.items() if v]),
    "clauses": len(ci["clauses"]),
    "mapping": len(mp["mapping"]),
    "anchors": anchors,
    "vectors_sha12": sha(os.path.join(HERE, "vectors", "rollover_vector_set.json"))[:12],
}

claims = load("claims.json")["claims"]
missing = []
for c in claims:
    if c.get("fact") not in facts:
        missing.append((c.get("id"), "fact %r is not a fact this checker computes" % c.get("fact")))
        print("  %-10s %-6s %s" % (c.get("id"), "MISSING", "unknown fact %r" % c.get("fact")))
        continue
    want = c["template"].format(v=facts[c["fact"]])
    ok = want in readme
    if not ok:
        missing.append((c["id"], want))
    print("  %-10s %-6s %s" % (c["id"], "found" if ok else "MISSING", want))

if missing:
    print("\nPROBLEMS (%d):" % len(missing))
    for cid, want in missing:
        print("  - claim %r: the README does not contain %r; the prose and the package disagree" % (cid, want))
    print("\nRESULT: FAIL")
    sys.exit(3)
print("\nRESULT: PASS (%d claims, %d matched)" % (len(claims), len(claims)))
