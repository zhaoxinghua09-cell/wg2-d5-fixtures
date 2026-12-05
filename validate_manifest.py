#!/usr/bin/env python
"""Check the package against itself: digests, coverage of files, mapping vs vector set.

No network, no third-party packages. Exit 0 only if every check passes.
"""
import collections, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load(p):
    return json.load(open(os.path.join(HERE, p), encoding="utf-8"))


problems = []
man = load("manifest.json")
vs = load("vectors/rollover_vector_set.json")
mp = load("wg2_d5_coverage_v0.1.json")

# 1. every listed file exists with the listed digest and size
listed = set()
for f in man["files"]:
    p = os.path.join(HERE, f["path"])
    if not os.path.exists(p):
        problems.append("missing file: %s" % f["path"])
        continue
    listed.add(f["path"])
    n = os.path.getsize(p)
    if n != f["bytes"]:
        problems.append("%s: %d bytes on disk, %d in manifest" % (f["path"], n, f["bytes"]))
    d = sha(p)
    if d != f["sha256"]:
        problems.append("%s: sha256 %s on disk, %s in manifest" % (f["path"], d[:12], f["sha256"][:12]))

# 2. no file present that the manifest does not list (manifest itself and run outputs excepted)
GENERATED = {"manifest.json", "out.json", "claim_report.json"}
# files that sit beside the package on purpose (the published run log) are declared, not tolerated:
# every one still has to exist, and everything not declared is still a failure
OUTSIDE = {e["path"]: e.get("why", "") for e in man.get("not_part_of_package", []) if isinstance(e, dict)}
for rel, why in OUTSIDE.items():
    if not why or len(why) < 30:
        problems.append("not_part_of_package entry %s has no reason" % rel)
_where = {e["path"]: e.get("where", "package") for e in man.get("not_part_of_package", []) if isinstance(e, dict)}
for rel in list(OUTSIDE):
    if _where.get(rel) == "package" and not os.path.exists(os.path.join(HERE, rel)):
        problems.append("not_part_of_package declares %s as living in the package, and it is not present here: "
                        "an exception for a file that is not there hides the next one that is" % rel)
for e in man.get("not_part_of_package", []):
    if e.get("where", "package") != "package":
        if not str(e.get("url", "")).startswith("https://"):
            problems.append("not_part_of_package %s says it lives elsewhere (%r) and gives no https url for it"
                            % (e["path"], e.get("where")))
        if man["external_record"]["locator"].rstrip("/") not in str(e.get("url", "")):
            problems.append("not_part_of_package %s points outside the declared external record" % e["path"])
for dirpath, _, names in os.walk(HERE):
    for n in names:
        rel = os.path.relpath(os.path.join(dirpath, n), HERE).replace(os.sep, "/")
        if rel not in GENERATED and rel not in listed and rel not in OUTSIDE:
            problems.append("unlisted file present: %s" % rel)

# 2b. every anchor names a clause that the shipped clause index contains
_ci_path = os.path.join(HERE, "clause_index.json")
if not os.path.exists(_ci_path):
    problems.append("clause_index.json is missing: anchors cannot be checked against the requirements chapter")
else:
    _ci = json.load(open(_ci_path, encoding="utf-8"))
    _known = {c["clause"] for c in _ci["clauses"]}
    for e in mp["mapping"]:
        _m = re.search(r"§(\d\.\d+(?:\.\d+)?[a-z]?)", e.get("reason_anchor", ""))
        _cid = "R-" + _m.group(1) if _m else None
        if not _cid:
            problems.append("%s: reason_anchor names no section number (%r)" % (e["vector_id"], e.get("reason_anchor")))
        elif _cid not in _known:
            problems.append("%s: anchor §%s is not a clause in clause_index.json (%d clauses indexed)"
                            % (e["vector_id"], _m.group(1), len(_known)))
if OUTSIDE:
    print("declared outside the package: " + ", ".join(sorted(OUTSIDE)))

# 3. mapping covers the vector set one-to-one, and declared counts match the entries
ids = [v["vector_id"] for v in vs["vectors"]]
mids = [m["vector_id"] for m in mp["mapping"]]
if len(set(ids)) != len(ids):
    problems.append("duplicate vector_id in vector set")
if sorted(ids) != sorted(mids):
    problems.append("mapping is not one-to-one with the vector set: %s vs %s" % (sorted(ids), sorted(mids)))
counts = {}
for m in mp["mapping"]:
    counts[m["wg2_outcome"]] = counts.get(m["wg2_outcome"], 0) + 1
for k, v in mp["coverage"].items():
    if counts.get(k, 0) != v:
        problems.append("coverage[%s]: declared %s, counted %d" % (k, v, counts.get(k, 0)))

# 4. enum values are inside the declared vocabularies (hand-rolled: no jsonschema required)
VOK = {"reproducible", "rejected", "not-reproducible", "untested", "malformed"}
WOK = {"permit", "block", "indeterminate", "stated absence of a decision", "remediate", "escalate"}
for v in vs["vectors"]:
    if v["expected_verdict"] not in VOK:
        problems.append("%s: expected_verdict outside vocabulary: %r" % (v["vector_id"], v["expected_verdict"]))
for m in mp["mapping"]:
    if m["wg2_outcome"] not in WOK:
        problems.append("%s: wg2_outcome outside vocabulary: %r" % (m["vector_id"], m["wg2_outcome"]))

# 5. the digest the mapping claims for the vector set matches the file on disk
claim = (mp.get("source_vector_set") or {}).get("sha256") or ""
actual = sha(os.path.join(HERE, "vectors", "rollover_vector_set.json"))
if claim and claim != actual:
    problems.append("mapping cites vector-set sha256 %s, file is %s" % (claim[:12], actual[:12]))

print("manifest files: %d | vectors: %d | mapping entries: %d" % (len(man["files"]), len(ids), len(mids)))
print("vector-set sha256: %s" % actual)
print("distinct wg2 buckets used: %d of 6" % len([k for k, v in counts.items() if v]))
_anch = collections.Counter(e["reason_anchor"] for e in mp["mapping"])
print("anchor distribution: " + ", ".join("%s=%d" % (k.split(" ")[-1], v) for k, v in sorted(_anch.items(), key=lambda kv: -kv[1])))

# 6. every mapping entry carries a stated reason anchor (B5)
import re as _re
_ANCHOR = _re.compile(r"^(FG-TIDA-WG2-004\s*§\s*\d+(\.\d+)*|no anchor: editorial)$")
for m in mp["mapping"]:
    a = m.get("reason_anchor")
    if not a:
        problems.append("%s: no reason_anchor field" % m["vector_id"])
    elif not _ANCHOR.match(a):
        problems.append("%s: reason_anchor %r is neither a d4 clause id nor 'no anchor: editorial'"
                        % (m["vector_id"], a))


# 7. a clause anchor must carry a stated basis (B5, second half)
for m in mp["mapping"]:
    a = m.get("reason_anchor", "")
    b = (m.get("anchor_basis") or "").strip()
    if _ANCHOR.match(a) and not a.startswith("no anchor"):
        if len(b) < 20:
            problems.append("%s: clause anchor %s without a basis of at least 20 characters"
                            % (m["vector_id"], a))


# 8. the gap register must match the empty buckets exactly (R8)
_gp = os.path.join(HERE, "gaps.json")
if not os.path.exists(_gp):
    problems.append("gaps.json is missing")
else:
    gap = json.load(open(_gp, encoding="utf-8"))
    listed = {g.get("term"): g for g in gap.get("gaps", [])}
    from collections import Counter as _C
    _cnt = _C(m["wg2_outcome"] for m in mp["mapping"])
    for term in WOK:
        n = _cnt.get(term, 0)
        if n == 0 and term not in listed:
            problems.append("gap register: %r has no case and no entry" % term)
        if n > 0 and term in listed:
            problems.append("gap register: %r is listed as a gap but has %d case(s)" % (term, n))
    if set(listed) - set(WOK):
        problems.append("gap register names terms outside the vocabulary: %s" % sorted(set(listed) - set(WOK)))
    for term, g in listed.items():
        for f in ("why_no_case", "what_would_close", "owner", "boundary_source", "contributor_decision"):
            val = (g.get(f) or "").strip()
            need = 5 if f == "owner" else 40
            if len(val) < need:
                problems.append("gap register: %r %s is %d characters, needs %d — a short field is not a reason"
                                % (term, f, len(val), need))
        bs = (g.get("boundary_source") or "").strip()
        if not (bs.lower().startswith("absent") or "FG-TIDA-WG2-004" in bs):
            problems.append("gap register: %r boundary_source must start 'absent' or cite FG-TIDA-WG2-004" % term)
        wc = (g.get("what_would_close") or "").lower()
        if "case" not in wc:
            problems.append("gap register: %r what_would_close does not name the cases it promises" % term)


# 9. entry points declare their dependencies; the external record is public (R2, R4)
_eps = man.get("entry_points") or []
if not _eps:
    problems.append("manifest has no entry_points")
for _e in _eps:
    if not (_e.get("requires") or "").strip():
        problems.append("entry point %r does not declare requires" % _e.get("name"))
_ext = man.get("external_record") or {}
_loc = (_ext.get("locator") or "").strip()
if not _loc.startswith("https://"):
    problems.append("external_record.locator must be an https URL")
if "ai-seats-bridge" in _loc:
    problems.append("external_record points at the internal bridge, which a third party cannot fetch")
if not (_ext.get("kind") or "").strip():
    problems.append("external_record.kind is empty")


# 10. the defect catalogue must contain exactly one control that must PASS (R9)
_dp = os.path.join(HERE, "defects.json")
if not os.path.exists(_dp):
    problems.append("defects.json is missing")
else:
    _cat = json.load(open(_dp, encoding="utf-8"))
    _ent = _cat.get("defects") or []
    _clean = [e for e in _ent if e.get("expected") == "pass" or e.get("id") == "C1"]
    _mut = [e for e in _ent if e.get("expected") == "pass" or e.get("id") == "C1"]
    if len(_clean) < 1:
        problems.append("the defect catalogue has no clean control: an auditor that rejects "
                        "everything would score the same as one that is right")
    if len(_clean) > 1:
        problems.append("the defect catalogue has more than one clean control (%d)" % len(_clean))
    _cc = [d for d in _cat.get("defects", []) if d.get("expect") == "PASS"]
    if len(_cc) != 1:
        problems.append("the defect catalogue must carry exactly one entry expecting PASS (found %d); a catalogue "
                        "whose only pass-expectation can be relabelled proves nothing" % len(_cc))
    elif not str(_cc[0].get("mutation", "")).lower().startswith("none"):
        problems.append("the entry expecting PASS must be an unmutated control (mutation starts 'none')")


# 11. a claim report, if present, must hold the fields a reader needs and must not
#     claim independence it cannot show (eqr-conformance-03 section 18)
_rp = os.path.join(HERE, "claim_report.json")
if os.path.exists(_rp):
    _r = json.load(open(_rp, encoding="utf-8"))
    for _k in ("profile_id", "vector_corpus_sha256", "implementation_sha256", "runner",
               "environment", "execution", "independent_reproduction"):
        if _k not in _r:
            problems.append("claim_report.json lacks %s" % _k)
    _ex = _r.get("execution") or {}
    for _k in ("timestamp_utc", "command", "attempted", "passed", "failed", "individual_results"):
        if _k not in _ex:
            problems.append("claim_report.execution lacks %s" % _k)
    if _ex.get("passed", 0) + _ex.get("failed", 0) != _ex.get("attempted", -1):
        problems.append("claim_report counts do not add up: passed+failed != attempted")
    if _r.get("independent_reproduction") is True:
        _att = os.path.join(HERE, "attestations", "third_party_rerun.json")
        if not os.path.exists(_att):
            problems.append("claim_report says independent_reproduction=true but no "
                            "attestations/third_party_rerun.json names the third party")

if problems:
    print("\nPROBLEMS (%d):" % len(problems))
    for p in problems:
        print("  - " + p)
    print("\nRESULT: FAIL")
    sys.exit(3)
print("\nRESULT: PASS")
