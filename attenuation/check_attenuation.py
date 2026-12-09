"""Attenuation checker: R1 as a decision procedure, over one hop and over a chain.

Rules run in a fixed order and each names itself in the verdict, so a rejection says which rule
fired rather than only that something failed. `--self-test` deletes one rule at a time - including
the composition rule itself - and requires some case to flip: a rule that can be removed without
changing a verdict is not a rule, it is a comment.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RULES = ["acyclic", "revoked_ancestor", "parent_binding", "unknown_critical", "depth", "actions", "resources",
         "amount", "prohibition", "composition", "multi_parent"]


def load(name):
    return json.loads(open(os.path.join(HERE, name), "rb").read().decode("utf-8"))


def compose(chain, root):
    """Fold the ancestors into one envelope: intersection of what each permits, union of what each
    forbids, tightest amount, tightest window. This is the object a grandchild must be compared to."""
    env = dict(root)
    env["prohibitions"] = list(root.get("prohibitions", []))
    for step in chain:
        env["actions"] = [a for a in env["actions"] if a in step["actions"]]
        env["resources"] = [r for r in env["resources"] if r in step["resources"]]
        env["amount_max"] = min(env["amount_max"], step["amount_max"])
        env["depth"] = min(env["depth"], step["depth"])
        env["valid_from"] = max(env["valid_from"], step["valid_from"])
        env["valid_to"] = min(env["valid_to"], step["valid_to"])
        for p in step.get("prohibitions", []):
            if p not in env["prohibitions"]:
                env["prohibitions"].append(p)
        env["unknown_critical"] = env.get("unknown_critical", []) + step.get("unknown_critical", [])
    return env


def _norm(node):
    """A plain envelope: copies the lists so folding never mutates the case."""
    env = dict(node)
    env["prohibitions"] = list(node.get("prohibitions", []))
    env["unknown_critical"] = list(node.get("unknown_critical", []))
    return env


def _fold(env, step):
    env["actions"] = [a for a in env["actions"] if a in step["actions"]]
    env["resources"] = [r for r in env["resources"] if r in step["resources"]]
    env["amount_max"] = min(env["amount_max"], step["amount_max"])
    env["depth"] = min(env["depth"], step["depth"])
    env["valid_from"] = max(env["valid_from"], step["valid_from"])
    env["valid_to"] = min(env["valid_to"], step["valid_to"])
    for p in step.get("prohibitions", []):
        if p not in env["prohibitions"]:
            env["prohibitions"].append(p)
    env["unknown_critical"] = env.get("unknown_critical", []) + step.get("unknown_critical", [])
    return env


def _ancestor_nodes(node, out=None):
    """Every node reachable up the ancestor edges, including branch nodes above a chain."""
    out = [] if out is None else out
    for p in node.get("parents", []) or []:
        out.append(p)
        _ancestor_nodes(p, out)
    if isinstance(node.get("parent"), dict):
        out.append(node["parent"])
        _ancestor_nodes(node["parent"], out)
    return out


def _graph_nodes(case):
    roots = list(case.get("parents", [])) + [case.get("parent")]
    out = []
    for r in roots:
        if isinstance(r, dict):
            out.append(r)
            _ancestor_nodes(r, out)
    out += [s for s in case.get("chain", []) if isinstance(s, dict)]
    return out


def _digest(node):
    """The parent document as an identifier: canonical JSON of its own fields, binding excluded."""
    body = {k: v for k, v in node.items() if k not in ("parent_ref", "parents", "parent")}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def _binding_broken(node, out=None):
    """A node that states parent_ref but whose referenced parent is not the document it names."""
    out = [] if out is None else out
    ref = node.get("parent_ref")
    if isinstance(ref, dict) and ref.get("sha256"):
        kids = list(node.get("parents", []) or [])
        if isinstance(node.get("parent"), dict):
            kids.append(node["parent"])
        named = [k for k in kids if k.get("grant_id") == ref.get("grant_id")]
        if not named:
            out.append(node.get("grant_id"))
        elif not any(_digest(k) == ref["sha256"] for k in named):
            out.append(node.get("grant_id"))
    for k in list(node.get("parents", []) or []) + ([node["parent"]] if isinstance(node.get("parent"), dict) else []):
        _binding_broken(k, out)
    return out


def _spliced_chain(case):
    """An id that recurs along one path though the repeat sits in the chain, not in the parents."""
    root = case.get("parent") if isinstance(case.get("parent"), dict) else {}
    up = {n.get("grant_id") for n in [root] + _ancestor_nodes({"parent": root}) if n.get("grant_id")}
    seen = set()
    for step in case.get("chain", []) or []:
        gid = step.get("grant_id")
        if not gid:
            continue
        if gid in up or gid in seen:
            return True
        seen.add(gid)
    return False


def resolve(node, seen=(), allow_cycle=False):
    """The envelope a node actually holds - recursing into a parent that is itself a branch.

    This is the whole difference between reading a delegation graph and reading its first layer. A
    parent that is itself a branch holds only what the fold of *its* parents gave it; its own stated
    fields are its claim, not its authority. A checker that treats the branch node as an opaque
    envelope reads the claim as if it were the authority.

    allow_cycle exists only so the self-test can drop the acyclic rule and still have an envelope to
    compare against: with the rule gone, the loop's last node is taken at its own word.
    """
    gid = node.get("grant_id")
    if gid and gid in seen:
        return _norm(node) if allow_cycle else {"__cycle__": True}
    seen2 = seen + (gid,) if gid else seen
    if "parents" in node:
        parts = [resolve(p, seen2, allow_cycle) for p in node["parents"]]
        if any("__cycle__" in p for p in parts):
            return {"__cycle__": True}
        env = dict(parts[0])
        for p in parts[1:]:
            env = _fold(env, p)
        return env
    if "parent" in node:
        inner = node["parent"]
        base = resolve(inner, seen2, allow_cycle) if ("parents" in inner or "parent" in inner) else _norm(inner)
        if "__cycle__" in base:
            return {"__cycle__": True}
        return compose([_norm(s) for s in node.get("chain", [])], base)
    return _norm(node)


def envelope_of(case, skip=()):
    """The parent a case is judged against: the root when there is no chain, the composition otherwise."""
    loop_ok = "acyclic" in skip
    if "cycle" in case:
        # No root exists, so this envelope is not a legitimate one. It is computed anyway, so that
        # dropping the acyclic rule has something to compare against and the self-test can show the
        # loop would otherwise be granted.
        return compose(case["cycle"][1:], case["cycle"][0])
    if "parents" in case:
        if "multi_parent" in skip:
            return resolve(case["parents"][0], (), loop_ok)
        parts = [resolve(p, (), loop_ok) for p in case["parents"]]
        if any("__cycle__" in p for p in parts):
            return {"__cycle__": True}
        env = dict(parts[0])
        for step in parts[1:]:
            env = _fold(env, step)
        return env
    if "chain" not in case:
        return resolve(case["parent"], (), loop_ok)
    if "composition" in skip:
        return case["parent"]
    return compose(case["chain"], resolve(case["parent"], (), loop_ok))


def subject_of(case):
    return case["leaf"] if "chain" in case else case["child"]


def derive(case, skip=()):
    """Return (decision, rule). First failing rule wins; order is part of the answer."""
    if "cycle" in case and "acyclic" not in skip:
        return "reject", "acyclic"
    if "acyclic" not in skip and _spliced_chain(case):
        return "reject", "acyclic"
    if "revoked_ancestor" not in skip:
        for node in _graph_nodes(case):
            if node.get("revoked"):
                return "reject", "revoked_ancestor"
    if "parent_binding" not in skip:
        _src = {"parents": [x for x in (case.get("child"), case.get("leaf"), case.get("subject"))
                            if isinstance(x, dict)] + list(case.get("parents", []))}
        if isinstance(case.get("parent"), dict):
            _src["parent"] = case["parent"]
        if _binding_broken(_src):
            return "reject", "parent_binding"
    parent = envelope_of(case, skip)
    if "__cycle__" in parent and "acyclic" not in skip:
        return "reject", "acyclic"
    ch = subject_of(case)
    if "unknown_critical" not in skip and (ch.get("unknown_critical") or parent.get("unknown_critical")):
        return "reject", "unknown_critical"
    if "depth" not in skip:
        if not isinstance(ch.get("depth"), int) or ch["depth"] >= parent["depth"] or ch["depth"] < 0:
            return "reject", "depth"
    if "actions" not in skip:
        if [a for a in ch.get("actions", []) if a not in parent["actions"]]:
            return "reject", "actions"
    if "resources" not in skip:
        if [r for r in ch.get("resources", []) if r not in parent["resources"]]:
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
        d, r = derive(c)
        lines.append("%s|%s|%s" % (c["case_id"], d, r))
    lines.sort()
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _walk(node, stack=(), out=None):
    """Depth-first over the ancestor edges, reporting whether a grant_id repeats along one path."""
    out = [] if out is None else out
    gid = node.get("grant_id")
    if gid and gid in stack:
        return True
    stack = stack + (gid,) if gid else stack
    found = False
    for p in node.get("parents", []) or []:
        found = _walk(p, stack, out) or found
    if isinstance(node.get("parent"), dict):
        found = _walk(node["parent"], stack, out) or found
    return found


def _nested_cycle(case):
    """A loop that closes through a branch, rather than the flat `cycle` key."""
    roots = list(case.get("parents", []))
    if isinstance(case.get("parent"), dict):
        roots.append(case["parent"])
    return any(_walk(r) for r in roots)


def _nest_depth(node):
    """How many branch hops sit under this node; a plain root is 1."""
    if not isinstance(node, dict):
        return 0
    kids = list(node.get("parents", []) or [])
    if not kids:
        return 1
    return 1 + max(_nest_depth(k) for k in kids)


def _loops(node, path=(), out=None):
    """Lengths of the loops the ancestor graph closes, measured in nodes."""
    out = [] if out is None else out
    gid = node.get("grant_id")
    path = path + (gid,) if gid else path
    if gid and path.count(gid) > 1:
        out.append(len(path) - path.index(gid) - 1)
        return out
    for p in node.get("parents", []) or []:
        _loops(p, path, out)
    if isinstance(node.get("parent"), dict):
        _loops(node["parent"], path, out)
    return out


def _case_loops(case):
    roots = list(case.get("parents", []))
    if isinstance(case.get("parent"), dict):
        roots.append(case["parent"])
    out = []
    for r in roots:
        _loops(r, (), out)
    return out


def _ids(node, out=None):
    out = [] if out is None else out
    gid = node.get("grant_id")
    if gid:
        out.append(gid)
    for p in node.get("parents", []) or []:
        _ids(p, out)
    if isinstance(node.get("parent"), dict):
        _ids(node["parent"], out)
    return out


def _diamond(case):
    """Two paths share an ancestor without either closing a loop."""
    if _case_loops(case):
        return False
    ids = []
    for r in list(case.get("parents", [])) + ([case["parent"]] if isinstance(case.get("parent"), dict) else []):
        _ids(r, ids)
    return len(ids) != len(set(ids))


def check_structure(cases, clauses, expectations):
    errs = []
    ids = [c["case_id"] for c in cases]
    if len(set(ids)) != len(ids):
        errs.append("duplicate case ids")
    keys = ("actions", "resources", "amount_max", "depth", "prohibitions", "valid_from", "valid_to")
    for c in cases:
        if c["clause_anchor"] not in clauses:
            errs.append("%s: clause %s not declared" % (c["case_id"], c["clause_anchor"]))
        if c.get("expect") not in ("allow", "reject"):
            errs.append("%s: expect must be allow or reject" % c["case_id"])
        if "cycle" in c:
            envs = list(c["cycle"]) + [c["child"]]
            if len(c["cycle"]) < 2:
                errs.append("%s: a cycle needs at least two nodes" % c["case_id"])
            if "parents" in c or "chain" in c:
                errs.append("%s: cycle together with parents or chain" % c["case_id"])
        else:
            envs = list(c["parents"]) if "parents" in c else [c["parent"]] + list(c.get("chain", []))
        if "parents" in c:
            if len(c["parents"]) < 2:
                errs.append("%s: parents needs at least two" % c["case_id"])
            if "leaf" in c:
                errs.append("%s: branch case with a leaf" % c["case_id"])
            envs.append(c["child"])
        elif "chain" in c:
            envs.append(c["leaf"])
        elif "leaf" in c:
            errs.append("%s: leaf without a chain" % c["case_id"])
        else:
            envs.append(c["child"])
        for e in envs:
            for k in keys:
                if k not in e:
                    errs.append("%s: envelope missing %s" % (c["case_id"], k))
            # A parent that is itself a branch must be well formed too: it is a node, not an envelope.
            deep = list(e.get("parents", []))
            if isinstance(e.get("parent"), dict):
                deep.append(e["parent"])
            deep += list(e.get("chain", []))
            for d in deep:
                for k in keys:
                    if k not in d:
                        errs.append("%s: nested node missing %s" % (c["case_id"], k))
                if d.get("grant_id") and d.get("grant_id") == e.get("grant_id"):
                    errs.append("%s: nested node reuses its holder's grant id" % c["case_id"])
        blob = json.dumps({k: v for k, v in c.items() if k != "expect"}, ensure_ascii=False)
        if '"expect"' in blob or '"decision"' in blob:
            errs.append("%s: input carries its own answer" % c["case_id"])
    if len({c["clause_anchor"] for c in cases}) < 4:
        errs.append("fewer than four distinct clause anchors: rules cannot be separated")
    if not any("parents" in c for c in cases):
        errs.append("no branching case: multi-parent composition is asserted, not tested")
    if not any("chain" in c for c in cases):
        errs.append("no chained case: the multi-level property is asserted, not tested")
    if not any("cycle" in c for c in cases):
        errs.append("no cyclic case: the acyclic rule is asserted, not tested")
    if not any(isinstance(c.get("parent"), dict) and "parents" in c["parent"] for c in cases):
        errs.append("no nested-branch case: reading only the first layer is asserted against, not tested")
    if not any(len(c.get("parents", [])) > 3 for c in cases):
        errs.append("no case with more than three parents: the multi-parent bound is asserted, not tested")
    if not any(_nested_cycle(c) for c in cases if "cycle" not in c):
        errs.append("no cycle through a branch: acyclic is tested only on a flat loop")
    if not any(_nest_depth(c.get("parent")) >= 3 for c in cases):
        errs.append("no case nested two levels deep: depth of resolution is asserted, not tested")
    if not any(len(_case_loops(c)) >= 2 for c in cases):
        errs.append("no case with two loops: a checker that resolves one path could stop early")
    if not any(max(_case_loops(c) or [0]) >= 3 for c in cases):
        errs.append("no loop longer than two branches: pairwise comparison would pass it")
    if not any(len(c.get("parents", [])) >= 5 for c in cases):
        errs.append("no case with five parents: four was the largest we had, not a bound")
    if not any(_diamond(c) for c in cases):
        errs.append("no diamond case: a shared ancestor must be allowed, not mistaken for a loop")
    for cid in ids:
        if cid not in expectations:
            errs.append("%s: no expectation entry" % cid)
    return errs


def main():
    ap = argparse.ArgumentParser(description="Attenuation family: R1 over one hop and over a chain")
    ap.add_argument("--self-test", action="store_true",
                    help="drop one rule at a time (including composition); each must change a verdict")
    ap.add_argument("--fingerprint", action="store_true")
    a = ap.parse_args()

    data = load("cases.json")
    cases = data["cases"]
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
        d, r = derive(c)
        e = exp[c["case_id"]]
        ok = d == e["decision"] and r == e["rule"]
        bad += 0 if ok else 1
        hops = 1 + len(c.get("chain", []))
        if isinstance(c.get("parent"), dict) and "parents" in c["parent"]:
            hops += 1
        print("  %-4s %-6s rule=%-16s clause=%-16s hops=%d %s" %
              (c["case_id"], d, r, c["clause_anchor"], hops,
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
                d1, _ = derive(c, skip=(rule,))
                if d0 != d1:
                    flipped.append(c["case_id"])
            print("  %-16s flips %d case(s)%s" %
                  (rule, len(flipped), ("  " + ",".join(flipped)) if flipped else "  <- decorative"))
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
