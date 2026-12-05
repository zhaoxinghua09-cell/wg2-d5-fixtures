"""Check the WG2 six-state mapping against what the checker actually returned.

The vector checker speaks its own internal vocabulary (reproducible / rejected /
not-reproducible / untested / malformed). The D5 submission speaks the charter's
section 8 vocabulary (permit / block / indeterminate / stated absence of a decision /
remediate / escalate). Between the two sits a mapping file that, until now, was only
asserted in prose. This script makes that mapping machine-checkable:

  1. every vector in the set has exactly one mapping entry, and no entry is orphaned;
  2. every entry's declared local verdict equals the verdict the checker just produced;
  3. the declared outcome counts equal the counts recomputed from the mapping;
  4. --require <wg2 buckets> exits non-zero when a required bucket is empty,
     and exits 4 when a name is not one of the six charter buckets.

Usage:
  python check_vectors.py vectors/rollover_vector_set.json --json out.json
  python coverage_wg2.py out.json ../wg2_d5_coverage_v0.1.json [--require remediate,escalate]
"""
import json, sys
from collections import Counter

INTERNAL = ("reproducible", "rejected", "not-reproducible", "untested", "malformed")
WG2 = ("permit", "block", "indeterminate", "stated absence of a decision",
       "remediate", "escalate")

args = [a for a in sys.argv[1:]]
require = []
if "--require" in args:
    i = args.index("--require")
    require = [x.strip() for x in args[i + 1].split(",") if x.strip()]
    del args[i:i + 2]
if len(args) < 2:
    sys.exit(__doc__)

run = json.load(open(args[0], encoding="utf-8"))
cov = json.load(open(args[1], encoding="utf-8"))
rows = run.get("rows") or run.get("vectors") or []
actual = {r.get("vector_id"): r.get("actual_verdict") or r.get("verdict") or r.get("actual")
          for r in rows}
mapping = cov["mapping"]
by_id = {m["vector_id"]: m for m in mapping}

problems = []

# 1. one-to-one
for vid in actual:
    if vid not in by_id:
        problems.append("%s: in the vector set but has no mapping entry" % vid)
    elif by_id[vid].get("wg2_outcome") not in WG2:
        problems.append("%s: wg2_outcome %r is not in the charter vocabulary"
                        % (vid, by_id[vid].get("wg2_outcome")))
for vid in by_id:
    if vid not in actual:
        problems.append("%s: mapping entry without a vector" % vid)

# 2. declared local verdict == what the checker produced
for vid, m in by_id.items():
    if vid in actual and m.get("local_verdict") != actual[vid]:
        problems.append("%s: mapping says %r, checker says %r"
                        % (vid, m.get("local_verdict"), actual[vid]))

# 3. declared counts == recomputed counts
counts = Counter(m["wg2_outcome"] for m in mapping)
declared = cov.get("coverage") or {}
for k, v in declared.items():
    if counts.get(k, 0) != v:
        problems.append("coverage[%s]: declared %s, recomputed %d" % (k, v, counts.get(k, 0)))
for k in counts:
    if k not in declared:
        problems.append("coverage: %s recomputed %d but not declared" % (k, counts.get(k, 0)))

SIX = ["permit", "block", "indeterminate", "stated absence of a decision",
       "remediate", "escalate"]

print("vectors: %d | mapping entries: %d" % (len(actual), len(mapping)))
print("wg2 counts (all six buckets, zeros included):")
for b in SIX:
    print("  %-32s %d" % (b, counts.get(b, 0)))
extra = {k: v for k, v in counts.items() if k not in SIX}
if extra:
    print("  (outside charter vocabulary: %s)" % json.dumps(extra, ensure_ascii=False))
absent = [b for b in SIX if counts.get(b, 0) == 0]
if absent:
    print("buckets with zero cases: %s" % ", ".join(absent))
    print("note: RESULT below reflects mapping consistency and any --require you passed;"
          " a PASS with the default flags does NOT mean all six states are covered.")
print("verdict mismatches: %d/%d" % (run.get("mismatched", 0), len(rows)))

unknown = [b for b in require if b not in SIX]
if unknown:
    print("required bucket names outside the charter vocabulary: %s" % ", ".join(unknown))
    print("\nRESULT: FAIL (unknown bucket name; the vocabulary is: %s)" % "; ".join(SIX))
    sys.exit(4)

missing = [b for b in require if counts.get(b, 0) == 0]
if require:
    print("required buckets missing: %s" % (missing or "none"))

if problems:
    print("\nPROBLEMS (%d):" % len(problems))
    for p in problems:
        print("  - " + p)

bad = bool(problems) or run.get("mismatched", 0) or missing
print("\nRESULT: %s" % ("FAIL" if bad else "PASS"))
sys.exit(3 if bad else 0)