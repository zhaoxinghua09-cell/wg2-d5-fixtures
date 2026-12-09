# -*- coding: utf-8 -*-
"""Axis family: the same held grant set evaluated under a declared aggregation policy.

A holder may present one of several grants, each permitting something different. Whether its
effective authority is the union of what any one chain permits (disjunctive) or the meet of all
of them (conjunctive) is a policy, not a property of the token. This checker refuses to guess:
an undeclared policy is a rejection, not a default.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = ["policy", "fold", "ceiling"]
POLICIES = ("conjunctive", "disjunctive")


def load(name):
    return json.loads(open(os.path.join(HERE, name), "rb").read().decode("utf-8"))


def _norm(g):
    return {"actions": list(g.get("actions", [])), "resources": list(g.get("resources", [])),
            "amount_max": g.get("amount_max"), "prohibitions": list(g.get("prohibitions", []))}


def permits(parent, req):
    """Does this single grant permit the request, with no reference to any other grant?"""
    p = _norm(parent)
    if [a for a in req.get("actions", []) if a not in p["actions"]]:
        return False
    if [r for r in req.get("resources", []) if r not in p["resources"]]:
        return False
    if isinstance(req.get("amount_max"), int) and isinstance(p["amount_max"], int):
        if req["amount_max"] > p["amount_max"]:
            return False
    for pr in p["prohibitions"]:
        if pr["action"] in req.get("actions", []) and pr["resource"] in req.get("resources", []):
            return False
    return True


def under_conjunctive(parents, req):
    """The meet: the request must sit inside every parent at once."""
    return all(permits(p, req) for p in parents)


def under_disjunctive(parents, req):
    """Any one chain that permits suffices; the others are not consulted."""
    return any(permits(p, req) for p in parents)


def derive(case):
    policy = case.get("policy")
    if policy not in POLICIES:
        return "reject", "policy"
    req = case["request"]
    parents = case["parents"]
    ok = under_conjunctive(parents, req) if policy == "conjunctive" else under_disjunctive(parents, req)
    if not ok:
        return "reject", "fold"
    # A permitted request that only one grant supports, under a conjunctive policy, would mean the
    # fold was not applied; the ceiling rule names the case where the two policies disagree.
    if policy == "disjunctive" and not under_conjunctive(parents, req):
        return "allow", "ceiling"
    return "allow", "fold"


def fingerprint(cases):
    body = "\n".join("%s|%s|%s" % (c["case_id"], *derive(c)) for c in cases)
    return hashlib.sha256(body.encode()).hexdigest()


def check_structure(cases, clauses):
    errs = []
    ids = [c["case_id"] for c in cases]
    if len(set(ids)) != len(ids):
        errs.append("duplicate case ids")
    for c in cases:
        if c["clause_anchor"] not in clauses:
            errs.append("%s: clause %s not declared" % (c["case_id"], c["clause_anchor"]))
        if len(c.get("parents", [])) < 2:
            errs.append("%s: an axis case needs at least two grants" % c["case_id"])
        if not isinstance(c.get("request"), dict):
            errs.append("%s: no request" % c["case_id"])
        if c.get("policy") in POLICIES and not any(c["policy"] == p for p in POLICIES):
            errs.append("%s: bad policy" % c["case_id"])
    if not any(c.get("policy") not in POLICIES for c in cases):
        errs.append("no undeclared-policy case: the refusal to default is asserted, not tested")
    if not any(c.get("policy") == "conjunctive" for c in cases):
        errs.append("no conjunctive case")
    if not any(c.get("policy") == "disjunctive" for c in cases):
        errs.append("no disjunctive case")
    return errs


def main():
    ap = argparse.ArgumentParser(description="Axis family: aggregation policy as a declared choice")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--fingerprint", action="store_true")
    a = ap.parse_args()

    cases = load("cases.json")["cases"]
    clauses = load("clauses.json")["clauses"]
    exp = load("expectations.json")["expectations"]

    errs = check_structure(cases, clauses)
    if errs:
        for e in errs:
            print("STRUCT", e)
        print("RESULT: FAIL")
        return 1

    bad = 0
    for c in cases:
        d, r = derive(c)
        e = exp[c["case_id"]]
        ok = d == e["decision"] and r == e["rule"]
        bad += 0 if ok else 1
        print("  %-4s %-6s rule=%-12s clause=%-16s policy=%s %s" %
              (c["case_id"], d, r, c["clause_anchor"], c.get("policy"),
               "" if ok else "MISMATCH wants %s/%s" % (e["decision"], e["rule"])))

    print("  fingerprint: %s" % fingerprint(cases))
    if a.fingerprint:
        return 0

    if a.self_test:
        print("  -- rule drop --")
        dead = []
        for rule in RULES:
            flipped = []
            for c in cases:
                d0, _ = derive(c)
                c2 = dict(c)
                if rule == "policy":
                    c2.pop("policy", None)
                elif rule == "fold":
                    c2["parents"] = c["parents"][:1]
                else:
                    if c.get("policy") == "disjunctive":
                        c2["policy"] = "conjunctive"
                d1, _ = derive(c2)
                if d0 != d1:
                    flipped.append(c["case_id"])
            print("  %-10s flips %d case(s)%s" % (rule, len(flipped), ("  " + ",".join(flipped)) if flipped else "  <- decorative"))
            if not flipped:
                dead.append(rule)
        if dead:
            print("DEAD RULES: %s" % ", ".join(dead))
            print("RESULT: FAIL")
            return 1
        print("  clean control: all %d rules load-bearing" % len(RULES))

    print("RESULT: %s (%d/%d matched)" % ("PASS" if not bad else "FAIL", len(cases) - bad, len(cases)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())