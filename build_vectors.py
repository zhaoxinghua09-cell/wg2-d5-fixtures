"""Build a self-contained rollover vector set (key + registration policy rolled together).

Deterministic keys derive from fixed seed strings, so anyone can regenerate and compare.
Output: vectors/rollover_vector_set.json  (public material only)
"""
import hashlib, json, os, sys
try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives import serialization
    _BACKEND = "cryptography"
except ImportError:
    Ed25519PrivateKey = None
    _BACKEND = "ed25519_pure (standard library only)"
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import ed25519_pure


OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vectors")
os.makedirs(OUT, exist_ok=True)


def canon(o):
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def keypair(seed):
    raw = hashlib.sha256(seed.encode()).digest()
    if Ed25519PrivateKey is None:
        sk = ed25519_pure.Signer(raw)
        return sk, sk.public_bytes().hex()
    sk = Ed25519PrivateKey.from_private_bytes(raw)
    pub = sk.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return sk, pub.hex()


def leaf(b):
    return hashlib.sha256(b"\x00" + b).digest()


def node(l, r):
    return hashlib.sha256(b"\x01" + l + r).digest()


def merkle(leaves):
    lv = [leaf(x) for x in leaves]
    levels = [lv]
    while len(lv) > 1:
        nxt = [node(lv[i], lv[i + 1]) if i + 1 < len(lv) else node(lv[i], lv[i])
               for i in range(0, len(lv), 2)]
        levels.append(nxt)
        lv = nxt
    return levels


def path(levels, idx):
    p = []
    for lv in levels[:-1]:
        sib = idx ^ 1
        if sib >= len(lv):
            sib = idx
        p.append({"side": "R" if sib > idx else "L", "hash": lv[sib].hex()})
        idx //= 2
    return p


def verify_path(leafh, p, root):
    h = leafh
    for step in p:
        sib = bytes.fromhex(step["hash"])
        h = node(h, sib) if step["side"] == "R" else node(sib, h)
    return h.hex() == root


sk1, pub1 = keypair("uibc-rollover-issuer-K1")
sk2, pub2 = keypair("uibc-rollover-issuer-K2")
skx, pubx = keypair("uibc-rollover-forged-KX")

POL1 = {"policy_id": "uibc-reg-policy", "version": "1.0.0",
        "issuer_auth": "ed25519-sig-over-statement-digest",
        "key_binding": "jwk-thumbprint", "log": "sha256-merkle-v1"}
POL2 = {"policy_id": "uibc-reg-policy", "version": "2.0.0",
        "issuer_auth": "ed25519-sig-over-statement-digest",
        "key_binding": "jwk-thumbprint", "log": "sha256-merkle-v1",
        "require_rotation_record": True}
pol1_d, pol2_d = sha(canon(POL1)), sha(canon(POL2))

PAYLOAD = {"action": "agent-run", "run_id": "run-0001", "result": "ok"}
pay_d = sha(canon(PAYLOAD))


def statement(sid, key_id, pol_digest, signer, payload=PAYLOAD):
    body = {"statement_id": sid, "issuer_key_id": key_id, "policy_digest": pol_digest,
            "payload_digest": sha(canon(payload))}
    sig = signer.sign(canon(body)).hex()
    return dict(body, issuer_signature=sig)


S1 = statement("S-0001", "K1", pol1_d, sk1)
S2 = statement("S-0002", "K2", pol2_d, sk2)

LEAVES = [canon(S1), canon(PAYLOAD), canon({"note": "padding-1"})]
LEVELS = merkle(LEAVES)
ROOT = LEVELS[-1][0].hex()
P1 = path(LEVELS, 0)

# shifted log after rotation: same leaf sits at a new index in the continued log
LEAVES2 = LEAVES + [canon(S2), canon({"note": "padding-2"})]
LEVELS2 = merkle(LEAVES2)
ROOT2 = LEVELS2[-1][0].hex()
P1_2 = path(LEVELS2, 0)

ROT = {"rotation_id": "ROT-0001", "service": "ts.example",
       "from": {"issuer_key_id": "K1", "policy_version": "1.0.0", "policy_digest": pol1_d},
       "to": {"issuer_key_id": "K2", "policy_version": "2.0.0", "policy_digest": pol2_d},
       "effective_at": "2026-12-04T00:00:00Z", "log_index": 3}

AUDIT = {
    "audit_record_id": "AR-0001",
    "statement_id": "S-0001",
    "registration_policy": {"policy_id": "uibc-reg-policy", "version": "1.0.0", "digest": pol1_d},
    "issuer_auth_material": {"scheme": "ed25519", "key_id": "K1", "public_key": pub1,
                             "signed_message_scheme": "canonical-json-body"},
    "log": {"root": ROOT, "leaf_index": 0, "inclusion_path": P1},
}

STATEMENTS = {"S-0001": S1, "S-0002": S2}
KEYS = {"K1": pub1, "K2": pub2, "KX": pubx}
POLICIES = {"1.0.0": POL1, "2.0.0": POL2}
ROTATIONS = [ROT]

vectors = []


def add(vid, title, expect, **kw):
    vectors.append(dict(vector_id=vid, title=title, expected_verdict=expect, **kw))


add("V01", "inclusion across rotation: S-0001 verifies against the original tree", "reproducible",
    statement=S1, audit=AUDIT, roots={"log": ROOT})
add("V02", "log keeps growing after rotation; the old receipt still verifies inclusion", "reproducible",
    statement=S1, audit=AUDIT, roots={"log": ROOT, "log_later": ROOT2}, later_root=ROOT2,
    later_path=P1_2)
add("V03", "after rotation the auditor can name the policy version in force", "reproducible",
    statement=S1, audit=AUDIT, roots={"log": ROOT}, ask="policy_version")
add("V04", "after rotation, replay issuer authentication (key snapshot on file)", "reproducible",
    statement=S1, audit=AUDIT, roots={"log": ROOT}, ask="issuer_auth")
add("V05", "after rotation with no key snapshot: must report not reproducible, never pass silently", "not-reproducible",
    statement=S1, audit={**AUDIT, "issuer_auth_material": {"scheme": "ed25519", "key_id": "K1"}},
    roots={"log": ROOT}, ask="issuer_auth")

forged_pol = dict(AUDIT, registration_policy={"policy_id": "uibc-reg-policy", "version": "1.0.0", "digest": pol2_d})
add("V06", "forged policy digest (claims 1.0.0, digest is 2.0.0)", "rejected",
    statement=S1, audit=forged_pol, roots={"log": ROOT})

bad_path = json.loads(json.dumps(AUDIT))
bad_path["log"]["inclusion_path"][0]["hash"] = "00" * 32
add("V07", "the receipt's inclusion path is tampered with", "rejected", statement=S1, audit=bad_path, roots={"log": ROOT})

sigswap = dict(S1, issuer_signature=skx.sign(canon(
    {k: S1[k] for k in ("statement_id", "issuer_key_id", "policy_digest", "payload_digest")})).hex())
SL = [canon(sigswap), canon(PAYLOAD)]
SLV = merkle(SL)
SROOT = SLV[-1][0].hex()
AUD8 = {**AUDIT, "log": {"root": SROOT, "leaf_index": 0, "inclusion_path": path(SLV, 0)}}
add("V08", "issuer signature made with an unregistered key (inclusion itself holds; only the signature check should stop it)", "rejected",
    statement=sigswap, audit=AUD8, roots={"log": SROOT})

add("V09", "rotation record missing: that period is untested, never a pass", "untested",
    statement=S1, audit=AUDIT, roots={"log": ROOT}, ask="rotation_record", rotations=[])

add("V10", "rotation record and audit record disagree on the policy", "rejected",
    statement=S1, audit=AUDIT, roots={"log": ROOT}, ask="rotation_record", rotations=[ROT],
    rotation_override={"to": {"policy_version": "9.9.9"}})

add("V11", "S-0002 registered under policy 2.0.0 after rotation; verifies", "reproducible",
    statement=S2, audit={**AUDIT, "audit_record_id": "AR-0002", "statement_id": "S-0002",
                         "registration_policy": {"policy_id": "uibc-reg-policy", "version": "2.0.0", "digest": pol2_d},
                         "issuer_auth_material": {"scheme": "ed25519", "key_id": "K2", "public_key": pub2,
                                                  "signed_message_scheme": "canonical-json-body"},
                         "log": {"root": ROOT2, "leaf_index": 3,
                                 "inclusion_path": path(LEVELS2, 3)}},
    roots={"log": ROOT2})

add("V12", "change one byte of the policy object and the digest changes (binding is effective)", "rejected",
    statement=S1, audit={**AUDIT, "registration_policy": {"policy_id": "uibc-reg-policy", "version": "1.0.0",
                                                          "digest": sha(canon({**POL1, "log": "sha256-merkle-v1 "}))}},
    roots={"log": ROOT})

doc = {
    "set_id": "uibc-rollover-vectors",
    "version": "0.1.0",
    "generated_for": "SCITT/VAP rollover reproducibility question (RFC 9943 5.1.1.2)",
    "boundary": "Self-run reference set. Produced by the UIBC seats, not an outsider receipt. No external claim is made about any other implementation.",
    "canonicalization": "json.dumps(sort_keys=True, separators=(',',':'), ensure_ascii=False).encode('utf-8')",
    "hashes": {"leaf": "sha256(0x00||canonical_bytes)", "node": "sha256(0x01||left||right)"},
    "verdicts": ["reproducible", "not-reproducible", "rejected", "untested"],
    "public_keys": KEYS,
    "policies": POLICIES,
    "policy_digests": {"1.0.0": pol1_d, "2.0.0": pol2_d},
    "statements": STATEMENTS,
    "rotations": ROTATIONS,
    "vectors": vectors,
}
p = os.path.join(OUT, "rollover_vector_set.json")
json.dump(doc, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("wrote", p, os.path.getsize(p), "bytes")
print("vectors", len(vectors), "root", ROOT[:16])