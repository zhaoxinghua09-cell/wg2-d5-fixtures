"""Attenuation checker: R1 as a decision procedure with six rules, each shown to be load-bearing.

Rules run in a fixed order and each names itself in the verdict, so a rejection says which rule
fired rather than only that something failed. `--self-test` deletes one rule at a time and requires
some case to flip: a rule that can be removed without changing any verdict is not a rule, it is a
comment.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = ["unknown_critical", "depth", "actions", "resources", "amount", "prohibition"]


def load(name):
    return json.loads(open(os.path.join(HERE, name), "rb").read().decode("utf-8"))


def ts(s):
    return s


def derive(parent, ch, skip=()):
    """Return (decision, rule). First failing rule wins; order is part of the answer."""
    if "unknown_critical" not in skip and ch.get("unknown_critical"):
        return "reject", "unknown_critical"
    if "depth" not in skip:
        if not isinstance(ch.get("depth"), int) or ch["depth"] >= parent["depth"] or ch["depth"] < 0:
            return "reject", "depth"
    if "actions" not in skip:
        extra = [a for a in ch.get("actions", []) if a not in parent["actions"]]
        if extra:
            return "reject", "actions"
    if "resources" not in skip:
        extra = [r for r in ch.get("resources", []) if r not in parent["resources"]]
        if extra:
            return "reject", "resources"
    if "amount" not in skip:
        if not isinstance(ch.get("amount_max"), int) or ch["amount_max"] > parent["amount_max"]:
            return "reject", "amount"
        if ch.get("valid_from", "") < parent.get("valid_from", "") or \
                ch.get("valid_to", "") > parent.get("valid_to", ""):
            return "reject", "amount"
    if "prohibition" not in skip:
        for p in parent.get("prohibitions", []):
            if p["action"] in ch.get("actions", []) and p["resource"] in ch.get("resources", []):
                return "reject", "prohibition"
    return "allow", "attenuated"


def fingerprint(cases):
    lines = []
    for c in cases:
        d, r = derive(c["parent"], c["child"])
        lines.append("%s|%s|%s" % (c["case_id"], d, r))
    lines.sort()
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def check_structure(cases, clauses, expectations):
    errs = []
    ids = [c["case_id"] for c in cases]
    if len(set(ids)) != len(ids):
        errs.append("duplicate case ids")
    for c in cases:
        if c["clause_anchor"] not in clauses:
            errs.append("%s: clause %s not declared" % (c["case_id"], c["clause_anchor"]))
        if c["expect"] not in ("allow", "reject"):
            errs.append("%s: expect must be allow or reject" % c["case_id"])
        for k in ("actions", "resources", "amount_max", "depth", "prohibitions", "valid_from", "valid_to"):
            if k not in c["parent"] or k not in c["child"]:
                errs.append("%s: envelope missing %s" % (c["case_id"], k))
        blob = json.dumps({k: v for k, v in c.items() if k not in ("expect",)},
                          ensure_ascii=False)
        if '"expect"' in blob or '"decision"' in blob:
            errs.append("%s: input carries its own answer" % c["case_id"])
    if len({c["clause_anchor"] for c in cases}) < 4:
        errs.append("fewer than four distinct clause anchors: the cases cannot be separating one rule from another")
    for cid in ids:
        if cid not in expectations:
            errs.append("%s: no expectation entry" % cid)
    return errs


def main():
    ap = argparse.ArgumentParser(description="Attenuation family: R1 as six rules, six cases")
    ap.add_argument("--self-test", action="store_true",
                    help="drop one rule at a time; every rule must change at least one verdict")
    ap.add_argument("--fingerprint", action="store_true")
    a = ap.parse_args()

    cases = load("cases.json")["cases"]
    clauses = load("clauses.json")["clauses"]
    exp = load("expectations.json")["expectations"]

    errs = check_structure(cases, clauses, exp)
    if errs:
        for e in errs:
            print("STRUCT", e)
        print("RESULT: FAIL")
        return 1

    bad = 0
    for c in cases:
        d, r = derive(c["parent"], c["child"])
        e = exp[c["case_id"]]
        ok = d == e["decision"] and r == e["rule"]
        bad += 0 if ok else 1
        print("  %-3s %-6s rule=%-16s clause=%s %s" %
              (c["case_id"], d, r, c["clause_anchor"], "" if ok else "MISMATCH wants %s/%s" % (e["decision"], e["rule"])))

    print("  fingerprint: %s" % fingerprint(cases))
    if a.fingerprint:
        return 0

    if a.self_test:
        print("  -- rule drop --")
        dead = []
        for rule in RULES:
            flipped = 0
            for c in cases:
                d0, _ = derive(c["parent"], c["child"])
                d1, _ = derive(c["parent"], c["child"], skip=(rule,))
                if d0 != d1:
                    flipped += 1
            print("  %-16s flips %d case(s)%s" % (rule, flipped, "" if flipped else "  <- decorative"))
            if not flipped:
                dead.append(rule)
        if dead:
            print("DEAD RULES: %s" % ", ".join(dead))
            print("RESULT: FAIL")
            return 1
        print("  clean control: all six rules load-bearing")

    print("RESULT: %s (%d/%d matched)" % ("PASS" if not bad else "FAIL", len(cases) - bad, len(cases)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
