"""A second code path over the attenuation cases, written to disagree if it can.

`check_attenuation.py` decides by walking a rule list and returning at the first failure. This file
computes every predicate against the composed envelope first, then reports the highest-priority
failure - same answers, different shape, so a coding mistake in one is unlikely to be reproduced in
the other.

Honesty about what this is: a second implementation **by the same author, in the same session**. It
is not an independent re-run and not a third party. It rules out a mistake in one file; it does not
rule out a shared misreading of the requirement.

`--compare` runs both paths and reports agreement in the form the interop reports use ("n/n agreed,
0 skipped").
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PRIORITY = ["acyclic", "revoked_ancestor", "unknown_critical", "depth", "actions", "resources", "amount",
            "prohibition"]


def load(name):
    return json.loads(open(os.path.join(HERE, name), "rb").read().decode("utf-8"))


def strictest(envelopes):
    """Fold leaf-upward: start narrow, keep narrowing, rather than starting at the root."""
    acts = set(envelopes[0]["actions"])
    res = set(envelopes[0]["resources"])
    amount = envelopes[0]["amount_max"]
    depth = envelopes[0]["depth"]
    vfrom, vto = envelopes[0]["valid_from"], envelopes[0]["valid_to"]
    proh = list(envelopes[0].get("prohibitions", []))
    crit = list(envelopes[0].get("unknown_critical", []))
    for e in envelopes[1:]:
        acts &= set(e["actions"])
        res &= set(e["resources"])
        amount = e["amount_max"] if e["amount_max"] < amount else amount
        depth = e["depth"] if e["depth"] < depth else depth
        vfrom = max(vfrom, e["valid_from"])
        vto = min(vto, e["valid_to"])
        for p in e.get("prohibitions", []):
            if p not in proh:
                proh.append(p)
        crit += e.get("unknown_critical", [])
    return {"actions": acts, "resources": res, "amount_max": amount, "depth": depth,
            "valid_from": vfrom, "valid_to": vto, "prohibitions": proh,
            "unknown_critical": crit}


def collect(node, out=None, stack=()):
    """Every ancestor, walking through a parent that is itself a branch.

    Returns (envelopes, cyclic). A repeated grant_id along one path is a cycle: the graph has no root,
    so no envelope exists and the answer is not "narrow" but "undefined".
    """
    out = [] if out is None else out
    gid = node.get("grant_id")
    if gid and gid in stack:
        return out, True
    stack = stack + (gid,) if gid else stack
    out.append(node)
    cyclic = False
    for p in node.get("parents", []) or []:
        _, cyc = collect(p, out, stack)
        cyclic = cyclic or cyc
    if "parent" in node:
        _, cyc = collect(node["parent"], out, stack)
        cyclic = cyclic or cyc
    for s in node.get("chain", []) or []:
        out.append(s)
    return out, cyclic


def verdict(case):
    roots = list(case["cycle"]) if "cycle" in case else \
        list(case["parents"]) if "parents" in case else [case["parent"]]
    envelopes, cyclic = [], "cycle" in case
    for r in roots:
        part, cyc = collect(r)
        envelopes += part
        cyclic = cyclic or cyc
    envelopes += list(case.get("chain", []))
    env = strictest(envelopes)
    leaf = case.get("leaf") or case["child"]
    fails = set()

    if cyclic:
        return "reject", "acyclic"
    if any(n.get("revoked") for n in (case.get("chain") or [])):
        return "reject", "revoked_ancestor"
    if leaf.get("unknown_critical") or env["unknown_critical"]:
        fails.add("unknown_critical")
    if not isinstance(leaf.get("depth"), int) or leaf["depth"] >= env["depth"] or leaf["depth"] < 0:
        fails.add("depth")
    if not set(leaf["actions"]).issubset(env["actions"]):
        fails.add("actions")
    if not set(leaf["resources"]).issubset(env["resources"]):
        fails.add("resources")
    if leaf["amount_max"] > env["amount_max"]:
        fails.add("amount")
    if leaf["valid_from"] < env["valid_from"] or leaf["valid_to"] > env["valid_to"]:
        fails.add("amount")
    for p in env["prohibitions"]:
        if p["action"] in leaf["actions"] and p["resource"] in leaf["resources"]:
            fails.add("prohibition")

    if not fails:
        return "allow", "attenuated"
    for r in PRIORITY:
        if r in fails:
            return "reject", r
    return "reject", "unclassified"


def mine():
    cases = load("cases.json")["cases"]
    return {c["case_id"]: verdict(c) for c in cases}


def theirs():
    out = subprocess.run([sys.executable, os.path.join(HERE, "check_attenuation.py")],
                         capture_output=True, text=True)
    res = {}
    for line in out.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[0].startswith("A") and parts[0][1:].isdigit():
            res[parts[0]] = (parts[1], parts[2].split("=")[-1])
    return res


def main():
    cases = load("cases.json")["cases"]
    a = mine()
    bad = [c["case_id"] for c in cases if a[c["case_id"]][0] != c["expect"]]
    for c in cases:
        d, r = a[c["case_id"]]
        mark = "" if d == c["expect"] else "  MISMATCH wants %s" % c["expect"]
        print("  %-4s %-6s %-16s%s" % (c["case_id"], d, r, mark))
    print("  fingerprint: %s" % hashlib.sha256(
        "\n".join("%s|%s|%s" % (k, a[k][0], a[k][1]) for k in sorted(a)).encode()).hexdigest())

    if "--compare" in sys.argv:
        b = theirs()
        agree = sum(1 for k in a if k in b and a[k] == b[k])
        skipped = sum(1 for k in a if k not in b)
        print("  compare: %d/%d agreed, %d skipped" % (agree, len(a), skipped))
        if agree != len(a) or skipped:
            print("RESULT: FAIL (second path disagrees)")
            return 1

    print("RESULT: %s" % ("PASS" if not bad else "FAIL"))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())