#!/usr/bin/env python3
"""Paired revocation fixture: derivation, then comparison, then self-attack.

The cases state observations only. This file derives a decision and an effect
from those observations, compares the result with expectations.json, and can
attack itself with six seeded defects to show that it fails when it should.

    python check_pair.py              # clean run, exit 0 if all four cases match
    python check_pair.py --self-test  # six defects, each must be caught

Standard library only. Python 3.8+.
"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FORBIDDEN_ANSWER_KEYS = {"expected", "expected_decision", "expected_effect",
                         "decision", "outcome", "verdict", "result"}


def load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8", newline="") as f:
        return json.load(f)


# ---------------------------------------------------------------- derivation
def derive(obs):
    """Derive (decision, effect) from observations alone. No expectations read."""
    lookup = obs.get("lookup") or {}
    state = obs.get("state_read_at_retry") or {}
    effect = obs.get("effect") or {}

    if lookup.get("attempt") != "attempted_with_result":
        decision = "unknown"
    elif state.get("grant_status") == "live":
        decision = "permit"
    elif state.get("grant_status") == "revoked":
        decision = "block"
    else:
        decision = "unknown"

    if effect.get("basis") == "authoritative_receiver_record" and effect.get("record_id"):
        derived_effect = "observed_none"
    else:
        derived_effect = "unknown"

    return decision, derived_effect


# ---------------------------------------------------------------- invariants
def check_structure(cases, clauses):
    fails = []
    for c in cases["cases"]:
        cid = c.get("case_id", "?")
        raw = json.dumps(c, ensure_ascii=False)

        # I1 an input may not carry the answer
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

        # I4 every case declares an anchor the clause file knows
        if c.get("clause_anchor") not in clauses["clauses"]:
            fails.append("I4 %s: clause anchor %r not in clauses.json" % (cid, c.get("clause_anchor")))

        # I3 lookup discipline
        lk = (c.get("observation") or {}).get("lookup") or {}
        if lk.get("attempt") not in {"not_attempted", "attempted_without_result", "attempted_with_result"}:
            fails.append("I3 %s: lookup.attempt is %r" % (cid, lk.get("attempt")))
        note = lk.get("note") or ""
        if lk.get("attempt") in {"attempted_without_result", "attempted_with_result"}:
            if not lk.get("source"):
                fails.append("I3 %s: lookup.source missing" % cid)
            if "20" not in note and "4" not in note and "5" not in note:
                fails.append("I3 %s: lookup.note carries no status or return code" % cid)
            if "T" not in note or "Z" not in note:
                fails.append("I3 %s: lookup.note carries no ISO-8601 timestamp" % cid)

        # I6 no-effect claims rest on an authoritative record
        ef = (c.get("observation") or {}).get("effect") or {}
        if ef.get("observed") == "none":
            if ef.get("basis") != "authoritative_receiver_record" or not ef.get("record_id"):
                fails.append("I6 %s: claims no effect without an authoritative receiver record" % cid)
        if ef.get("observed") == "unknown" and ef.get("basis") == "authoritative_receiver_record":
            fails.append("I6 %s: reports unknown while holding an authoritative record" % cid)
        _ = raw
    return fails


def _strip(node, path):
    """Remove one dotted path from a dict tree, in place."""
    parts = path.split(".")
    cur = node
    for part in parts[:-1]:
        cur = cur.get(part, {}) if isinstance(cur, dict) else {}
    if isinstance(cur, dict):
        cur.pop(parts[-1], None)


def check_pairs(cases):
    fails, notes = [], []
    by_id = {c["case_id"]: c for c in cases["cases"]}
    volatile = cases.get("volatile_paths") or []
    for p in cases["pairs"]:
        a, b = p["cases"]
        if a not in by_id or b not in by_id:
            fails.append("I2 %s: case missing" % p["pair_id"])
            continue
        ka, kb = copy.deepcopy(by_id[a]), copy.deepcopy(by_id[b])
        moved = []
        for path in volatile:
            va = json.dumps(_get(ka, path), ensure_ascii=False)
            vb = json.dumps(_get(kb, path), ensure_ascii=False)
            if va != vb:
                moved.append(path)
            _strip(ka, path)
            _strip(kb, path)
        for k in ("case_id", "title"):
            ka.pop(k, None)
            kb.pop(k, None)
        for path in p["may_differ_in"]:
            _strip(ka, path)
            _strip(kb, path)
        if ka != kb:
            diff = sorted(k for k in set(ka) | set(kb) if ka.get(k) != kb.get(k))
            fails.append("I2 %s: cases differ beyond %r: %s" % (p["pair_id"], p["may_differ_in"], diff))
        else:
            notes.append("%s: single-difference held; %d volatile log field(s) moved %s"
                         % (p["pair_id"], len(moved), moved or ""))
    return fails, notes


def _get(node, path):
    cur = node
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def check_derived(cases, expectations):
    fails = []
    exp = expectations["expectations"]
    for c in cases["cases"]:
        cid = c["case_id"]
        decision, effect = derive(c["observation"])
        e = exp.get(cid)
        if e is None:
            fails.append("I7 %s: no expectation" % cid)
            continue
        if e["decision"] != decision:
            fails.append("I7 %s: derived decision %s, expected %s" % (cid, decision, e["decision"]))
        if e["effect"] != effect:
            fails.append("I7 %s: derived effect %s, expected %s" % (cid, effect, e["effect"]))
        if e.get("clause_anchor") != c.get("clause_anchor"):
            fails.append("I5 %s: expectation anchored to %s, case to %s"
                         % (cid, e.get("clause_anchor"), c.get("clause_anchor")))
    return fails


def run(cases, clauses, expectations):
    fails = []
    fails += check_structure(cases, clauses)
    fails += check_derived(cases, expectations)
    pair_fails, pair_notes = check_pairs(cases)
    fails += pair_fails
    return fails, pair_notes


# ---------------------------------------------------------------- self-attack
def mutate(name, cases):
    c = copy.deepcopy(cases)
    by = {x["case_id"]: x for x in c["cases"]}
    if name == "D1_permit_without_lookup":
        by["R1"]["observation"]["lookup"]["attempt"] = "not_attempted"
    elif name == "D2_note_without_timestamp":
        by["R2"]["observation"]["lookup"]["note"] = "HTTP 200, grant_status=revoked"
    elif name == "D3_unknown_claiming_none":
        by["C2"]["observation"]["effect"] = {"basis": "no_record", "record_id": None, "observed": "none"}
    elif name == "D4_pair_differs_twice":
        by["R2"]["shared_override"] = True
        c["shared_artefacts"]["action"]["action_id"] = "ACT-2026-0418"
    elif name == "D5_unknown_anchor":
        by["C1"]["clause_anchor"] = "C-NOT-DECLARED"
    elif name == "D6_answer_pasted_into_case":
        by["R1"]["expected_decision"] = "permit"
    return c


DEFECTS = ["D1_permit_without_lookup", "D2_note_without_timestamp", "D3_unknown_claiming_none",
           "D4_pair_differs_twice", "D5_unknown_anchor", "D6_answer_pasted_into_case"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()

    cases, clauses, expectations = load("cases.json"), load("clauses.json"), load("expectations.json")

    if not args.self_test:
        fails, notes = run(cases, clauses, expectations)
        for c in cases["cases"]:
            d, e = derive(c["observation"])
            print("  %-3s %-8s %-12s clause=%s" % (c["case_id"], d, e, c["clause_anchor"]))
        for n in notes:
            print("  " + n)
        if fails:
            print("FAIL: %d" % len(fails))
            for f in fails:
                print("  " + f)
            return 1
        print("PASS: 4/4 derived and matched; pairs single-difference; no input carries its answer")
        return 0

    caught, missed = 0, []
    for name in DEFECTS:
        mutated = mutate(name, cases)
        # a defect may also be a change to the shared block only
        f, _n = run(mutated, clauses, expectations)
        if f:
            caught += 1
            print("  %-32s CAUGHT  %s" % (name, f[0]))
        else:
            missed.append(name)
            print("  %-32s MISSED" % name)
    clean, _n = run(cases, clauses, expectations)
    print("  %-32s %s" % ("clean control", "PASS" if not clean else "FAILED " + clean[0]))
    print("caught %d/%d" % (caught, len(DEFECTS)))
    return 0 if caught == len(DEFECTS) and not clean else 1


if __name__ == "__main__":
    sys.exit(main())