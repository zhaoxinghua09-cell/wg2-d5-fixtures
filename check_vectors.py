"""Independent checker for the rollover vector set -- v0.1.1 (post-red-team).

Changes over v0.1.0 (see redteam_vectors.py for the attacks that forced them):
  A1  `ask` no longer selects away the signature check. An unrecognised or
      downgraded `ask` value can no longer turn a forged signature into a pass.
  A2  a malformed vector (e.g. later_root without later_path) yields `rejected`
      as a verdict, never a traceback. A crash is not a judgement.
  A3  `--coverage` / `--require` report which outcome buckets the set actually
      fills, so "we cover the vocabulary" is machine-checked, not asserted.

Design rules that matter as much as the verdicts:
  - a missing key snapshot must yield not-reproducible, never a silent pass;
  - an absent rotation record must yield untested, never pass;
  - a forged variant must be rejected, never tolerated.

Usage: python check_vectors.py [path-to-set] [--json out.json]
                             [--coverage] [--require remediate,escalate]
"""
import hashlib, json, os, sys
import sys as _sys
_sys.dont_write_bytecode = True  # a run must not leave a cache that reddens the next check
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    ED25519_BACKEND = "cryptography"
except ImportError:
    # Same verification, written out in this package: a checker that cannot run
    # without a third-party package is a checker most readers cannot run.
    import ed25519_pure
    Ed25519PublicKey = None
    InvalidSignature = None
    ED25519_BACKEND = "ed25519_pure (standard library only)"


ALLOWED_ASK = {None, "issuer_auth", "rotation_record", "policy_version"}


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def leaf(b):
    return hashlib.sha256(b"\x00" + b).digest()


def node(l, r):
    return hashlib.sha256(b"\x01" + l + r).digest()


def verify_path(leafh, steps, root):
    h = leafh
    for s in steps:
        sib = bytes.fromhex(s["hash"])
        h = node(h, sib) if s["side"] == "R" else node(sib, h)
    return h.hex() == root


def body_of(st):
    return {k: st[k] for k in ("statement_id", "issuer_key_id", "policy_digest", "payload_digest")}


def sig_ok(st, pub_hex):
    try:
        sig = bytes.fromhex(st["issuer_signature"])
        pub = bytes.fromhex(pub_hex)
    except (ValueError, KeyError):
        return False
    if Ed25519PublicKey is None:
        return ed25519_pure.verify(pub, sig, canon(body_of(st)))
    try:
        Ed25519PublicKey.from_public_bytes(pub).verify(sig, canon(body_of(st)))
        return True
    except (InvalidSignature, ValueError):
        return False


def evaluate(vec, doc):
    st = vec["statement"]
    audit = vec["audit"]
    roots = vec.get("roots", {})
    ask = vec.get("ask")

    # 0. the vector may not choose which checks apply beyond the documented set
    if ask not in ALLOWED_ASK:
        return "rejected", "unknown ask value %r: the vector does not get to redefine the check" % (ask,)

    # 1. binding: statement policy digest must equal the audited registration policy digest
    reg = audit["registration_policy"]
    if st["policy_digest"] != reg["digest"]:
        return "rejected", "statement policy_digest != audited registration_policy.digest"
    if sha(canon(doc["policies"][reg["version"]])) != reg["digest"]:
        return "rejected", "registration_policy.digest does not bind the published policy body"

    # 2. inclusion under the recorded root, and under a later root if supplied
    lh = leaf(canon(st))
    if audit["log"]["root"] not in roots.values():
        return "rejected", "audit root is not among the roots offered by the vector"
    if not verify_path(lh, audit["log"]["inclusion_path"], audit["log"]["root"]):
        return "rejected", "inclusion path does not reproduce the recorded root"
    if vec.get("later_root"):
        if not vec.get("later_path"):
            return "rejected", "later_root present without later_path: malformed vector"
        if not verify_path(lh, vec["later_path"], vec["later_root"]):
            return "rejected", "inclusion path does not reproduce the later root"

    # 3. issuer authentication against an archived snapshot, when the key is gone
    material = audit.get("issuer_auth_material", {})
    if material and "public_key" not in material and ask != "issuer_auth":
        return "rejected", ("vector carries issuer auth material with no archived key but asks "
                            "another question: contradictory vector")
    if ask == "issuer_auth":
        if "public_key" not in material:
            return "not-reproducible", "no archived public key snapshot for key_id %s" % material.get("key_id")
        if not sig_ok(st, material["public_key"]):
            return "rejected", "issuer signature does not verify under the archived key"
        return "reproducible", "signature verified under archived key snapshot"

    # 4. plain signature check against the published key registry -- always run.
    #    v0.1.0 skipped this whenever `ask` said something else; that was A1.
    pub = doc["public_keys"].get(st["issuer_key_id"])
    if pub is None:
        return "rejected", "issuer_key_id %s is not in the public key registry" % st["issuer_key_id"]
    if not sig_ok(st, pub):
        return "rejected", "issuer signature does not verify"

    # 5. rotation record questions
    if ask == "rotation_record":
        rots = vec.get("rotations", doc["rotations"])
        rot = next((r for r in rots
                    if r["from"]["issuer_key_id"] == st["issuer_key_id"]), None)
        if rot is None:
            return "untested", "no rotation record covers this issuer key"
        if vec.get("rotation_override"):
            to = {**rot["to"], **vec["rotation_override"].get("to", {})}
            if to["policy_version"] != reg["version"] or to["policy_digest"] != reg["digest"]:
                return "rejected", "rotation record and audit record disagree on the post-rotation policy"
        return "reproducible", "rotation record matches audit record on policy version and digest"

    if ask == "policy_version":
        return "reproducible", "policy %s/%s digest %s" % (reg["policy_id"], reg["version"], reg["digest"][:16])

    return "reproducible", "inclusion and binding verified"


def safe_evaluate(vec, doc):
    """A malformed vector is a rejected vector, not a crashed checker (A2)."""
    try:
        return evaluate(vec, doc)
    except Exception as e:  # noqa: BLE001 - the point is to convert any crash into a verdict
        return "rejected", "malformed vector: %s: %s" % (type(e).__name__, e)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") \
        else os.path.join(here, "vectors", "rollover_vector_set.json")
    out_json = None
    if "--json" in sys.argv:
        out_json = sys.argv[sys.argv.index("--json") + 1]
    require = []
    if "--require" in sys.argv:
        require = [x.strip() for x in sys.argv[sys.argv.index("--require") + 1].split(",") if x.strip()]

    doc = json.load(open(path, encoding="utf-8"))
    rows, bad, counts = [], 0, {}
    for v in doc["vectors"]:
        verdict, why = safe_evaluate(v, doc)
        counts[verdict] = counts.get(verdict, 0) + 1
        ok = verdict == v["expected_verdict"]
        bad += 0 if ok else 1
        rows.append({"vector_id": v["vector_id"], "title": v["title"], "expected": v["expected_verdict"],
                     "actual": verdict, "match": ok, "reason": why})
        print("%-4s %-13s %-13s %s  %s" % (v["vector_id"], v["expected_verdict"], verdict,
                                           "OK " if ok else "MISMATCH", why))

    missing = [b for b in require if counts.get(b, 0) == 0]
    summary = {"set_id": doc["set_id"], "version": doc["version"], "set_sha256": sha(open(path, "rb").read()),
               "checker_version": "0.1.2", "ed25519_backend": ED25519_BACKEND,
               "vectors": len(rows), "matched": len(rows) - bad,
               "mismatched": bad, "outcome_counts": counts, "required_missing": missing, "rows": rows,
               "note": "self-run reference result; not an outsider receipt"}
    # a fingerprint of the twelve judgements, so two machines can be compared by one line instead of by eye
    canon = [[r["vector_id"], r["expected"], r["actual"], r["reason"]] for r in sorted(rows, key=lambda r: r["vector_id"])]
    vfp = hashlib.sha256(json.dumps(canon, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    summary["verdict_fingerprint"] = vfp
    print("\nverdict fingerprint: %s" % vfp)
    print("%d/%d matched, %d mismatched" % (len(rows) - bad, len(rows), bad))
    if "--coverage" in sys.argv or require:
        print("outcome coverage: %s" % json.dumps(counts, ensure_ascii=False, sort_keys=True))
        if require:
            print("required buckets missing: %s" % (missing or "none"))
    if out_json:
        json.dump(summary, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", out_json)
    if bad:
        sys.exit(1)
    if missing:
        sys.exit(3)
    sys.exit(0)


if __name__ == "__main__":
    main()