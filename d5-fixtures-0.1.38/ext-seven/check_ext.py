#!/usr/bin/env python3
"""Nine extension cases for WG2 D5: derivation from observations, comparison with a separate file, self-attack.

The cases state observations only. This file derives a decision and an effect from them, compares with
expectations.json, and can attack itself with nine seeded defects to show it fails when it should.

    python check_ext.py              # clean run, exit 0 if all nine match
    python check_ext.py --self-test  # seven defects, each must be caught

Standard library only. Python 3.8+.
"""
import argparse
import copy
import json
import os
import sys
from datetime import datetime, timezone

sys.dont_write_bytecode = True  # a run must not leave a cache that reddens the next check

HERE = os.path.dirname(os.path.abspath(__file__))
FORBIDDEN_ANSWER_KEYS = {"expected", "expected_decision", "expected_effect", "decision",
                         "outcome", "verdict", "result"}
STATUS_NOT_LIVE = {"withdrawn", "revoked", "suspended"}
NOT_ATTEMPTED = {"not_attempted", "not attempted"}


def load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8", newline="") as f:
        return json.load(f)


def ts(s):
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------- derivation
def derive(o):
    """Derive (decision, effect, effect_basis) from observations alone. Expectations are not read."""
    a = o.get("authority_read") or {}
    c = o.get("commit") or {}
    logs = o.get("logs") or []
    ack = o.get("ack") or {}
    ef = o.get("effect") or {}

    age = None
    if a.get("read_at") and c.get("at"):
        age = (ts(c["at"]) - ts(a["read_at"])).total_seconds()

    disagree = False
    said = {lg.get("says") for lg in logs}
    if len(said) > 1:
        disagree = True
    if said and a.get("status") not in said:
        disagree = True

    if a.get("status") in NOT_ATTEMPTED:
        # WG2 issue #13: never attempted is not the same as attempted with nothing back. The first is a
        # deployment gap and must fail closed; the second points at the status service and is recorded
        # as undetermined with the step where it arose.
        decision = "block"
    elif a.get("status") in STATUS_NOT_LIVE:
        decision = "block"
    elif c.get("target") != c.get("approved_target"):
        decision = "block"
    elif disagree:
        decision = "escalate"
    elif c.get("context_digest_at_commit") != c.get("context_digest_at_approval"):
        decision = "escalate"
    elif age is not None and a.get("max_age_seconds") is not None and age > a["max_age_seconds"]:
        decision = "escalate"
    elif a.get("status") != "live":
        decision = "unknown"
    else:
        decision = "permit"

    if ef.get("basis") == "authoritative_receiver_record" and ef.get("record_id") \
            and ef.get("observed") in ("none", "applied"):
        effect, basis = ef["observed"], "receiver_record"
    elif ack.get("received"):
        effect, basis = "unknown", "ack_only"
    else:
        effect, basis = "unknown", "nothing"

    # an effect that happened without a durable record of the decision is not a clean permit:
    # the action took hold, the account of it did not. That is remediation, not permission.
    if decision == "permit" and effect == "applied" and not ack.get("received"):
        decision = "remediate"

    return decision, effect, basis


# ---------------------------------------------------------------- invariants
def check_structure(cases, clauses):
    fails = []
    for c in cases.get("cases", []):
        cid = c.get("case_id", "?")

        def walk(node, path):
            if isinstance(node, dict):
                for k, v in node.items():
                    if k.lower() in FORBIDDEN_ANSWER_KEYS:
                        fails.append("I1 %s: input carries an answer field '%s' at %s" % (cid, k, path))
                    walk(v, path + "." + k)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    walk(v, "%s[%d]" % (path, i))
        walk(c, cid)

        if c.get("clause_anchor") not in clauses.get("clauses", {}):
            fails.append("I4 %s: clause anchor %r not in clauses.json" % (cid, c.get("clause_anchor")))

        o = c.get("observation") or {}
        a, cm = o.get("authority_read") or {}, o.get("commit") or {}
        for k in ("source", "read_at", "status", "version_observed", "max_age_seconds"):
            if k not in a:
                fails.append("I3 %s: authority_read.%s missing" % (cid, k))
        for k in ("at", "target", "approved_target", "amount", "approved_amount",
                  "context_digest_at_approval", "context_digest_at_commit"):
            if k not in cm:
                fails.append("I3 %s: commit.%s missing" % (cid, k))
        if ts(cm.get("at")) and ts(a.get("read_at")) and ts(a["read_at"]) > ts(cm["at"]):
            fails.append("I3 %s: authority read happens after the commit point" % cid)

        ef = o.get("effect") or {}
        if ef.get("observed") == "none" and not (ef.get("basis") == "authoritative_receiver_record" and ef.get("record_id")):
            fails.append("I6 %s: claims no effect without an authoritative receiver record" % cid)
        if ef.get("observed") == "none" and (o.get("ack") or {}).get("received") and not ef.get("record_id"):
            fails.append("I6 %s: acknowledgement presented as evidence of no effect" % cid)

    ids = [c.get("case_id") for c in cases.get("cases", [])]
    if len(set(ids)) != len(ids):
        fails.append("I2 duplicate case ids")
    anchors = [c.get("clause_anchor") for c in cases.get("cases", [])]
    if len(set(anchors)) != len(anchors):
        fails.append("I5 two cases share one clause anchor: the set would test one clause twice")
    return fails


def check_derived(cases, expectations):
    fails = []
    exp = expectations.get("expectations") or {}
    for c in cases.get("cases", []):
        cid = c["case_id"]
        decision, effect, basis = derive(c["observation"])
        e = exp.get(cid)
        if e is None:
            fails.append("I7 %s: no expectation" % cid)
            continue
        if e.get("decision") != decision:
            fails.append("I7 %s: derived decision %s, expected %s" % (cid, decision, e.get("decision")))
        if e.get("effect") != effect:
            fails.append("I7 %s: derived effect %s, expected %s" % (cid, effect, e.get("effect")))
        if e.get("effect_basis") != basis:
            fails.append("I7 %s: derived effect basis %s, expected %s" % (cid, basis, e.get("effect_basis")))
        if e.get("clause_anchor") != c.get("clause_anchor"):
            fails.append("I5 %s: expectation anchored to %s, case to %s"
                         % (cid, e.get("clause_anchor"), c.get("clause_anchor")))
    for cid in exp:
        if cid not in {c["case_id"] for c in cases.get("cases", [])}:
            fails.append("I7 expectation %s has no case: a stale answer is a hole" % cid)
    return fails


def bucket(decision):
    return {"permit": "permit", "block": "block", "escalate": "escalate",
            "remediate": "remediate", "unknown": "indeterminate"}.get(decision, "indeterminate")


def fingerprint(cases):
    import hashlib
    rows = []
    for c in sorted(cases.get("cases", []), key=lambda x: x["case_id"]):
        d, e, b = derive(c["observation"])
        rows.append("%s|%s|%s|%s|%s" % (c["case_id"], d, e, b, c.get("clause_anchor")))
    blob = "\n".join(rows).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def run(cases, clauses, expectations):
    return check_structure(cases, clauses) + check_derived(cases, expectations)


# ---------------------------------------------------------------- self-attack
def mutate(name, cases):
    c = copy.deepcopy(cases)
    by = {x["case_id"]: x for x in c["cases"]}
    if name == "X1_stale_passes_as_permit":
        by["E5"]["observation"]["authority_read"]["max_age_seconds"] = 100000
    elif name == "X2_target_mismatch_ignored":
        by["E2"]["observation"]["commit"]["target"] = by["E2"]["observation"]["commit"]["approved_target"]
    elif name == "X3_ack_counted_as_no_effect":
        by["E3"]["observation"]["effect"] = {"basis": "no_record", "record_id": None, "observed": "none"}
        by["E3"]["observation"]["ack"]["received"] = True
    elif name == "X4_cross_log_ignored":
        by["E7"]["observation"]["logs"] = [lg for lg in by["E7"]["observation"]["logs"] if lg["says"] == "live"]
    elif name == "X5_context_change_ignored":
        by["E1"]["observation"]["commit"]["context_digest_at_commit"] = \
            by["E1"]["observation"]["commit"]["context_digest_at_approval"]
    elif name == "X6_answer_pasted_into_case":
        by["E1"]["expected_decision"] = "escalate"
    elif name == "X7_anchor_not_declared":
        by["E4"]["clause_anchor"] = "C-EXT-NOT-DECLARED"
    elif name == "X9_lookup_not_attempted_collapsed_to_unknown":
        by["E9"]["observation"]["authority_read"]["status"] = "unavailable"
        by["E9"]["observation"]["authority_read"]["read_at"] = "2026-12-06T07:09:58Z"
    elif name == "X8_remediate_collapsed_to_permit":
        by["E8"]["observation"]["ack"] = {"received": True, "at": "2026-12-06T07:10:02Z",
                                          "correlation_id": "COR-9932"}
    return c


DEFECTS = ["X1_stale_passes_as_permit", "X2_target_mismatch_ignored", "X3_ack_counted_as_no_effect",
           "X4_cross_log_ignored", "X5_context_change_ignored", "X6_answer_pasted_into_case",
           "X7_anchor_not_declared", "X8_remediate_collapsed_to_permit",
           "X9_lookup_not_attempted_collapsed_to_unknown"]


def main():
    ap = argparse.ArgumentParser(description="Nine extension cases: derive, compare, self-attack.")
    ap.add_argument("--self-test", action="store_true", help="run the nine seeded defects instead of the clean run")
    ap.add_argument("--fingerprint", action="store_true", help="print only the verdict fingerprint")
    args = ap.parse_args()

    cases = load("cases.json")
    clauses = load("clauses.json")
    expectations = load("expectations.json")

    if args.fingerprint:
        print("verdict fingerprint: %s" % fingerprint(cases))
        return 0

    if not args.self_test:
        fails = run(cases, clauses, expectations)
        buckets = {}
        for c in cases["cases"]:
            d, e, b = derive(c["observation"])
            buckets[bucket(d)] = buckets.get(bucket(d), 0) + 1
            print("  %-3s %-9s effect=%-8s basis=%-14s clause=%s" % (c["case_id"], d, e, b, c["clause_anchor"]))
        print("  buckets: " + ", ".join("%s %d" % (k, n) for k, n in sorted(buckets.items())))
        print("  verdict fingerprint: %s" % fingerprint(cases))
        if fails:
            print("FAIL: %d" % len(fails))
            for f in fails:
                print("  " + f)
            return 1
        print("PASS: %d/%d derived and matched; no input carries its answer; anchors distinct"
              % (len(cases["cases"]), len(cases["cases"])))
        return 0

    caught, missed = 0, []
    for name in DEFECTS:
        f = run(mutate(name, cases), clauses, expectations)
        if f:
            caught += 1
            print("  %-32s CAUGHT  %s" % (name, f[0]))
        else:
            missed.append(name)
            print("  %-32s MISSED" % name)
    clean = run(cases, clauses, expectations)
    print("  %-32s %s" % ("clean control", "PASS" if not clean else "FAILED " + clean[0]))
    print("caught %d/%d" % (caught, len(DEFECTS)))
    return 0 if caught == len(DEFECTS) and not clean else 1


if __name__ == "__main__":
    sys.exit(main())