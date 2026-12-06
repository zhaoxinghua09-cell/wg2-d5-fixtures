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

if not os.path.exists(os.path.join(HERE, "pack.py")):
    problems.append("pack.py is missing: a manifest lets a reader check each member, but only a fixed "
                    "packer lets them rebuild the archive itself and compare one digest")

# and no shipped text file may carry a platform line ending: the same bytes must hash the same everywhere
for f in man["files"]:
    if f["path"].endswith((".md", ".py", ".json", ".txt", ".rst")):
        q = os.path.abspath(os.path.join(HERE, f["path"]))
        if os.path.commonpath([HERE, q]) != HERE:
            continue  # not ours to open; the traversal check below reports it
        if not os.path.isfile(q):
            continue  # the presence check reports it
        raw = open(q, "rb").read()
        if b"\r\n" in raw or b"\r" in raw.replace(b"\r\n", b""):
            problems.append("%s: CRLF (or a lone CR) in a shipped text file; the file would hash differently "
                            "on another platform, which is exactly how 0.1.23's rebuild claim turned out to "
                            "hold on one machine only" % f["path"])

# 2. no file present that the manifest does not list (manifest itself and run outputs excepted)
GENERATED = {"manifest.json", "out.json", "out_nocrypt.json", "claim_report.json"}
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
# 1c. a subdirectory carrying its own manifest.json is a separate artifact: verify it against its own
# manifest, and do not count its files here. This is how the sibling fixture family (pair-revocation) is
# checked by the same run instead of being flagged as foreign or ignored outright.
nested_dirs = []
for dirpath, dirnames, names in os.walk(HERE):
    dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".git", ".hg", ".svn")]
    if dirpath != HERE and "manifest.json" in names:
        nested_dirs.append(dirpath)


def _entries(nm):
    files = nm.get("files")
    if isinstance(files, dict):
        return list(files.items())
    return [(f["path"], f) for f in (files or [])]


for nd in nested_dirs:
    rel_dir = os.path.relpath(nd, HERE).replace(os.sep, "/")
    try:
        nm = json.load(open(os.path.join(nd, "manifest.json"), encoding="utf-8"))
    except ValueError as e:
        problems.append("separate artifact %s: its manifest.json does not parse (%s)" % (rel_dir, e))
        continue
    n_ok = 0
    for p, e in _entries(nm):
        fp = os.path.join(nd, p)
        if not os.path.exists(fp):
            problems.append("separate artifact %s: manifest lists %s, which is not present" % (rel_dir, p))
            continue
        raw = open(fp, "rb").read()
        if len(raw) != e.get("bytes") or hashlib.sha256(raw).hexdigest() != e.get("sha256"):
            problems.append("separate artifact %s: %s does not match its own manifest "
                            "(%d bytes / %s on disk)" % (rel_dir, p, len(raw), hashlib.sha256(raw).hexdigest()[:12]))
            continue
        n_ok += 1
    print("separate artifact verified: %s (%d files, own manifest%s)" % (
        rel_dir, n_ok, "" if n_ok == len(_entries(nm)) else " — INCOMPLETE"))

for dirpath, dirnames, names in os.walk(HERE):
    # bytecode caches and the VCS directory are made by *using* a clone, never shipped:
    # a good tree must not go red because a reviewer cloned it before checking it
    dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".git", ".hg", ".svn")]
    if any(dirpath == d or dirpath.startswith(d + os.sep) for d in nested_dirs):
        continue
    for n in names:
        if n.endswith((".pyc", ".pyo")):
            continue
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

# 11b. every claim the README makes must be recomputable from the package
_cp = os.path.join(HERE, "claims.json")
if not os.path.exists(_cp):
    problems.append("claims.json is missing: the README's numbers are then unchecked prose")
else:
    _cl = json.load(open(_cp, encoding="utf-8")).get("claims") or []
    if len(_cl) < 5:
        problems.append("claims.json lists %d claims; a claim register that thin does not cover the summary"
                        % len(_cl))
    _ids = [c.get("id") for c in _cl]
    if len(set(_ids)) != len(_ids):
        problems.append("claims.json repeats an id: %s" % sorted(i for i in set(_ids) if _ids.count(i) > 1))
    for _c in _cl:
        if "{" not in str(_c.get("template", "")):
            problems.append("claim %r has a template with no slot: it cannot follow its fact" % _c.get("id"))

# 12. a manifest path must stay inside the package, and be listed once
import posixpath as _pp
_seen_paths = []
_pkg_real = os.path.realpath(HERE)
for f in man["files"]:
    rel = f["path"]
    if rel in _seen_paths:
        problems.append("manifest lists %s twice: a second row is how a digest gets quietly replaced" % rel)
    _seen_paths.append(rel)
    if "\\" in rel:
        problems.append("manifest path %r uses a backslash; paths are forward-slashed posix relative" % rel)
    if rel.startswith("/") or (len(rel) > 1 and rel[1] == ":"):
        problems.append("manifest path %r is absolute; a package cannot vouch for a file outside itself" % rel)
    if ".." in rel.split("/") or rel != _pp.normpath(rel):
        problems.append("manifest path %r walks out of the package (or is not normalised); "
                        "a digest for a file the package does not contain proves nothing about the package" % rel)
    _full = os.path.realpath(os.path.join(HERE, rel))
    if not (_full == _pkg_real or _full.startswith(_pkg_real + os.sep)):
        problems.append("manifest path %r resolves outside the package directory" % rel)

# 13. the clause index must be internally consistent before it is used to judge anchors
if os.path.exists(_ci_path):
    _ids = [c.get("clause") for c in _ci["clauses"]]
    if len(set(_ids)) != len(_ids):
        _dup = sorted({i for i in _ids if _ids.count(i) > 1})
        problems.append("clause_index.json repeats %s: a duplicate id makes an anchor resolve twice" % _dup)
    if _ci.get("count") != len(_ci["clauses"]):
        problems.append("clause_index.json declares count=%r and carries %d clauses"
                        % (_ci.get("count"), len(_ci["clauses"])))
    if not re.fullmatch(r"[0-9a-f]{64}", str(_ci.get("source_sha256", ""))):
        problems.append("clause_index.json has no 64-hex source_sha256: a transcription nobody can tie "
                        "to a source file is a list of preferences")
    for c in _ci["clauses"]:
        if len((c.get("text_head") or "").strip()) < 20:
            problems.append("clause_index.json clause %r has no head text: an id with no text behind it "
                            "can be invented freely" % c.get("clause"))
        if not str(c.get("clause", "")).startswith("R-"):
            problems.append("clause_index.json clause id %r does not use the R- prefix" % c.get("clause"))

    _want = hashlib.sha256("\n".join("%s\t%s" % (c["clause"], (c.get("text_head") or "").strip())
                                       for c in _ci["clauses"]).encode("utf-8")).hexdigest()
    if _ci.get("clauses_sha256") != _want:
        problems.append("clause_index.json clauses_sha256 does not match its own clauses: a clause was edited "
                        "and the edit not declared (recomputed %s, declared %s)"
                        % (_want[:12], str(_ci.get("clauses_sha256"))[:12]))

# 14. the basis must belong to the clause it is attached to (heuristic, stated as one)
_WORD = re.compile(r"[a-z]{5,}")
_ci_text = {c["clause"]: (c.get("text_head") or "") for c in _ci["clauses"]} if os.path.exists(_ci_path) else {}
for e in mp["mapping"]:
    _a = e.get("reason_anchor", "")
    _m2 = re.search(r"§(\d\.\d+(?:\.\d+)?)", _a)
    if not _m2:
        continue
    _cid2 = "R-" + _m2.group(1)
    _head = _ci_text.get(_cid2, "")
    if not _head:
        continue
    _b = e.get("anchor_basis") or ""
    _shared = set(_WORD.findall(_head.lower())) & set(_WORD.findall(_b.lower()))
    if len(_shared) < 2:
        problems.append("%s: anchor_basis shares %d long word(s) with the head of %s (%s); a basis that "
                        "borrows nothing from the clause is attached, not derived — heuristic, and stated as one"
                        % (e["vector_id"], len(_shared), _cid2, ", ".join(sorted(_shared)) or "none"))

# 15. invisible characters are how a wrong id passes a reader's eye
_INVISIBLE = {"\u200b": "zero-width space", "\u200c": "zero-width non-joiner", "\u200d": "zero-width joiner",
              "\u200e": "left-to-right mark", "\u200f": "right-to-left mark", "\ufeff": "byte-order mark",
              "\u00a0": "non-breaking space", "\u2060": "word joiner"}
def _scan(label, s):
    for ch, nm in _INVISIBLE.items():
        if ch in s:
            problems.append("%s contains a %s: it survives a copy-paste and defeats a visual check" % (label, nm))
for e in mp["mapping"]:
    _scan("%s reason_anchor" % e["vector_id"], str(e.get("reason_anchor", "")))
if os.path.exists(_ci_path):
    for c in _ci["clauses"]:
        _scan("clause_index.json %s" % c.get("clause"), str(c.get("clause", "")))

# 16. an undetermined outcome must say what lookup produced it (WG2 issue #2, Lars)
LOOKUP = ("not attempted", "attempted without result", "attempted with result")
_lk = collections.Counter(e.get("lookup_attempt") for e in mp["mapping"])
for e in mp["mapping"]:
    _la = e.get("lookup_attempt")
    if _la not in LOOKUP:
        problems.append("%s: lookup_attempt %r is not one of the three recorded lookup states"
                        % (e["vector_id"], _la))
    if e["wg2_outcome"] in ("permit", "block") and _la != "attempted with result":
        problems.append("%s: outcome %r is a decision yet the lookup is recorded as %r; a decision with no "
                        "lookup behind it is the same defect in the other direction"
                        % (e["vector_id"], e["wg2_outcome"], _la))
    if e["wg2_outcome"] in ("indeterminate", "stated absence of a decision"):
        if _la == "attempted with result":
            problems.append("%s: outcome %r is undetermined yet the lookup is recorded as having produced a "
                            "result; one of the two records is wrong" % (e["vector_id"], e["wg2_outcome"]))
        if len((e.get("lookup_note") or "").strip()) < 40:
            problems.append("%s: an undetermined outcome needs a lookup_note of at least 40 characters saying "
                            "what was asked and what came back; otherwise 'indeterminate' is also what a party "
                            "that asked nothing would write" % e["vector_id"])
print("lookup record: " + ", ".join("%s=%d" % (k, _lk.get(k, 0)) for k in LOOKUP))

# 16b. the note must name the source it asked and carry a timestamp or a return code
_TS = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
_RC = re.compile(r"(status\s+\d{3}|rc=\d+|returned\s+no|no record returned)", re.I)
for e in mp["mapping"]:
    _src = (e.get("lookup_source") or "").strip()
    _note = (e.get("lookup_note") or "")
    if len(_src) < 12:
        problems.append("%s: lookup_source is empty or too short to name anything: %r" % (e["vector_id"], _src))
        continue
    if _src.lower() not in _note.lower():
        problems.append("%s: lookup_note does not name the source it claims to have asked (%r); a note that "
                        "does not repeat the source cannot show what was consulted" % (e["vector_id"], _src))
    _rest = re.sub(re.escape(_src), "", _note, count=1, flags=re.I)
    if not (_TS.search(_rest) or _RC.search(_rest)):
        problems.append("%s: lookup_note carries neither an ISO-8601 timestamp nor a status/return code outside "
                        "the source string; the time of the lookup is a fact about the note, not part of the "
                        "name of what was asked (red team round 7)" % e["vector_id"])

# 17. the package must ship a second code path, and must say in prose what a second
#     path by the same author does not establish
_so = os.path.join(HERE, "second_opinion.py")
if not os.path.exists(_so):
    problems.append("second_opinion.py is missing: one implementation checking one corpus cannot tell a "
                    "correct corpus from a shared mistake")
else:
    _head = open(_so, encoding="utf-8").read(1200).lower()
    if "same author" not in _head:
        problems.append("second_opinion.py must state in its header that it is a second code path by the same "
                        "author, not an independent party")
_rm = open(os.path.join(HERE, "README.md"), encoding="utf-8").read()
if "## What this does not establish" not in _rm:
    problems.append("README has no 'What this does not establish' section: a package that lists only what it "
                    "does is a sales page")
else:
    _sec = _rm.split("## What this does not establish", 1)[1].split("\n## ", 1)[0]
    _bul = [ln.strip() for ln in _sec.splitlines() if ln.strip().startswith("- ")]
    if len(_bul) < 4:
        problems.append("the 'What this does not establish' section carries %d bullets; four is the floor "
                        "for a package that makes a verification claim" % len(_bul))
    for _ln in _bul:
        if len(_ln) < 25:
            problems.append("a bullet in 'What this does not establish' is too short to say anything: %r" % _ln[:40])
if "not two independent parties" not in _rm:
    problems.append("README never says that two code paths by one author are not two independent parties; "
                    "without that sentence the second path reads as an independence claim")

if problems:
    print("\nPROBLEMS (%d):" % len(problems))
    for p in problems:
        print("  - " + p)
    print("\nRESULT: FAIL")
    sys.exit(3)
print("\nRESULT: PASS")
