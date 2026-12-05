#!/usr/bin/env python
"""Write claim_report.json in the shape draft-watts-eqr-conformance-03 section 18 asks for.

Fields required there: profile identifier, vector corpus digest, implementation digest,
runner identity, runtime and OS, invocation, UTC time, attempted / passed / failed / skipped,
per-vector outcomes, and independent_reproduction. The last one is false here, and the
validator refuses a true value unless an attestation file names a third party.

Standard library only. Run check_vectors.py first: it writes out.json.
"""
import datetime, hashlib, json, os, platform, sys

HERE = os.path.dirname(os.path.abspath(__file__))
man = json.load(open(os.path.join(HERE, "manifest.json"), encoding="utf-8"))
res_path = os.path.join(HERE, "out.json")
if not os.path.exists(res_path):
    sys.stderr.write("run check_vectors.py --json out.json first\n")
    sys.exit(2)
res = json.load(open(res_path, encoding="utf-8"))


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


rows = res.get("rows") or []
attempted = res.get("vectors") or len(rows)
passed = res.get("matched", 0)


def _ok(r):
    if "ok" in r:
        return bool(r["ok"])
    return r.get("expected") == r.get("actual")
vec = next(f["path"] for f in man["files"] if f["path"].startswith("vectors/"))
report = {
    "profile_id": "wg2-d5-fixtures/" + man["version"],
    "conformance_claim_level": "vector-profile",
    "vector_corpus_sha256": sha(os.path.join(HERE, vec)),
    "implementation_sha256": sha(os.path.join(HERE, "check_vectors.py")),
    "runner": {"identity": os.environ.get("USERNAME") or os.environ.get("USER") or "contributor",
               "note": "the contributor; not an independent runner"},
    "environment": {"runtime": "CPython " + platform.python_version(),
                    "os": platform.system() + " " + platform.release()},
    "execution": {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command": "python check_vectors.py " + vec + " --json out.json",
        "attempted": attempted,
        "passed": passed,
        "failed": attempted - passed,
        "skipped": 0,
        "individual_results": [{"id": r.get("id"), "expected": r.get("expected"),
                                "actual": r.get("actual"), "ok": _ok(r)}
                               for r in rows],
    },
    "independent_reproduction": False,
    "note": "false because no unrelated third party has re-run this set; setting it true requires "
            "an attestation file naming that party, which the validator checks",
}
json.dump(report, open(os.path.join(HERE, "claim_report.json"), "w", encoding="utf-8"),
          indent=2, ensure_ascii=False)
print("wrote claim_report.json: attempted %d, passed %d, failed %d"
      % (attempted, passed, attempted - passed))
