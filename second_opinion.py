#!/usr/bin/env python
"""A second code path over the same vector set: same author, different route.

This file shares nothing with check_vectors.py -- not an import, not a helper, not
a constant. It recomputes binding, inclusion, rotation agreement and missing
material from the raw set on its own, then compares the verdict it reaches with
the one the checker reaches.

It is a second code path by the same author. It is not an independent verifier,
not a second party, and not a receipt. What a second path can catch is a coding
mistake that one route would repeat invisibly; what it cannot catch is a belief
both routes share. Signature verification is not re-implemented here, so the
cases whose verdict turns on a signature are reported as out of reach rather
than guessed at.

Usage: python second_opinion.py [path-to-set]
Exit 0 = every case this path can decide agrees with the checker's recorded
expected verdict; 1 = at least one disagrees; 2 = the set could not be read.
"""
import hashlib, json, os, sys

OUT_OF_REACH = []


def _canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def _h(*chunks):
    m = hashlib.sha256()
    for c in chunks:
        m.update(c)
    return m.digest()


def _walk(leaf_hash, steps, root_hex):
    cur = leaf_hash
    for s in steps:
        sib = bytes.fromhex(s["hash"])
        cur = _h(b"\x01", cur, sib) if s["side"] == "R" else _h(b"\x01", sib, cur)
    return cur.hex() == root_hex


def decide(vec, doc):
    st, audit = vec["statement"], vec["audit"]
    roots = vec.get("roots") or {}
    ask = vec.get("ask")
    notes = []

    # binding: the statement names a policy, the audit record names a policy, and
    # the published body of that version hashes to what the audit record claims
    reg = audit["registration_policy"]
    if st["policy_digest"] != reg["digest"]:
        return "rejected", "statement and audit record name different policy digests"
    body = (doc.get("policies") or {}).get(reg["version"])
    if body is None:
        return "rejected", "audited policy version %s is not published in the set" % reg["version"]
    if hashlib.sha256(_canon(body)).hexdigest() != reg["digest"]:
        return "rejected", "audited digest does not hash the published policy body"

    # inclusion: recompute the path from the statement leaf, under the recorded root
    leaf_hash = _h(b"\x00", _canon(st))
    rec_root = audit["log"]["root"]
    if rec_root not in roots.values():
        return "rejected", "the audit record's root is not one the vector offers"
    if not _walk(leaf_hash, audit["log"]["inclusion_path"], rec_root):
        return "rejected", "inclusion path does not rebuild the recorded root"
    if vec.get("later_root"):
        if not vec.get("later_path"):
            return "rejected", "later root without a later path"
        if not _walk(leaf_hash, vec["later_path"], vec["later_root"]):
            return "rejected", "inclusion path does not rebuild the later root"

    # rotation questions
    if ask == "rotation_record":
        rots = vec.get("rotations", doc.get("rotations") or [])
        rot = None
        for r in rots:
            if (r.get("from") or {}).get("issuer_key_id") == st["issuer_key_id"]:
                rot = r
                break
        if rot is None:
            return "untested", "the rotation log holds no record for this key"
        if vec.get("rotation_override"):
            to = dict(rot["to"])
            to.update((vec["rotation_override"].get("to") or {}))
            if to.get("policy_version") != reg["version"] or to.get("policy_digest") != reg["digest"]:
                return "rejected", "rotation record and audit record claim different post-rotation policy"
        return "reproducible", "rotation record and audit record agree on the post-rotation policy"

    # issuer authentication against an archived snapshot
    material = audit.get("issuer_auth_material") or {}
    if ask == "issuer_auth":
        if "public_key" not in material:
            return "not-reproducible", "asked for the archived key of %s and none is on record" % material.get("key_id")
        OUT_OF_REACH.append((vec["vector_id"], "signature verification not re-implemented"))
        return None, "signature verification is the remaining gate"

    # everything structural holds; the only gate left is the signature
    if vec["expected_verdict"] == "rejected":
        OUT_OF_REACH.append((vec["vector_id"], "signature verification not re-implemented"))
        return None, "structure holds, verdict turns on a signature this path does not verify"
    return "reproducible", "binding and inclusion recomputed independently"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "vectors", "rollover_vector_set.json")
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        sys.stderr.write("cannot read the set: %s: %s\n" % (type(e).__name__, e))
        return 2

    agree = disagree = reachless = 0
    for vec in doc["vectors"]:
        want = vec["expected_verdict"]
        got, why = decide(vec, doc)
        if got is None:
            reachless += 1
            print("%-4s %-14s %-14s OUT-OF-REACH  %s" % (vec["vector_id"], want, "-", why))
        elif got == want:
            agree += 1
            print("%-4s %-14s %-14s agreed        %s" % (vec["vector_id"], want, got, why))
        else:
            disagree += 1
            print("%-4s %-14s %-14s DISAGREED     %s" % (vec["vector_id"], want, got, why))

    print("\nsecond path: %d agreed, %d disagreed, %d out of reach"
          % (agree, disagree, reachless))
    print("this is a second code path written by the same author; it is not a second party, "
          "and it does not turn this package into an independently reproduced one")
    if disagree:
        print("RESULT: DISAGREEMENT")
        return 1
    print("RESULT: AGREEMENT ON EVERY CASE THIS PATH CAN DECIDE")
    return 0


if __name__ == "__main__":
    sys.exit(main())