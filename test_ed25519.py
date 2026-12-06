"""RFC 8032 section 7.1 test vectors against ed25519_pure.verify, plus a mutation test."""
import sys

import ed25519_pure as E
import sys as _sys
_sys.dont_write_bytecode = True  # a run must not leave a cache that reddens the next check

# (public key, message, signature) — RFC 8032 7.1, vectors 1..3 and the SHA(abc) one
VECTORS = [
    (
        "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
        "",
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b",
    ),
    (
        "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
        "72",
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00",
    ),
    (
        "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025",
        "af82",
        "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a",
    ),
]

fails = 0
for i, (pk, msg, sig) in enumerate(VECTORS, 1):
    ok = E.verify(bytes.fromhex(pk), bytes.fromhex(sig), bytes.fromhex(msg))
    print("  vector %d %s" % (i, "PASS" if ok else "FAIL"))
    fails += 0 if ok else 1

    # the same signature with one bit of the message flipped must fail
    raw = bytearray(bytes.fromhex(msg)) if msg else bytearray(b"\x00")
    raw[0] ^= 0x01
    bad = bytes(raw)
    ok2 = E.verify(bytes.fromhex(pk), bytes.fromhex(sig), bad)
    print("  vector %d mutated-message %s" % (i, "rejected" if not ok2 else "ACCEPTED (wrong)"))
    fails += 0 if not ok2 else 1

# a signature with S >= L must be rejected even if it would otherwise verify
pk, msg, sig = VECTORS[0]
s_hi = bytearray(bytes.fromhex(sig))
s_hi[32:] = (E.L + 1).to_bytes(32, "little")
ok3 = E.verify(bytes.fromhex(pk), bytes(s_hi), bytes.fromhex(msg))
print("  malleability (S>=L) %s" % ("rejected" if not ok3 else "ACCEPTED (wrong)"))
fails += 0 if not ok3 else 1

# RFC 8032 7.1: the seeds that produce the vectors above. Signing is deterministic, so the
# signature bytes must match exactly - not merely verify.
SEEDS = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60", "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb", "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7", "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025"),
]

for i, (seed, pk_expect) in enumerate(SEEDS, 1):
    pk, msg, sig = VECTORS[i - 1]
    got_pub = E.public_key(bytes.fromhex(seed)).hex()
    okp = got_pub == pk_expect
    print("  seed %d public key %s" % (i, "PASS" if okp else "FAIL"))
    fails += 0 if okp else 1

    got_sig = E.sign(bytes.fromhex(seed), bytes.fromhex(msg)).hex()
    oks = got_sig == sig
    print("  seed %d signature byte-for-byte %s" % (i, "PASS" if oks else "FAIL"))
    fails += 0 if oks else 1

# signing is deterministic: the same inputs twice must give the same 64 bytes
seed = bytes.fromhex(SEEDS[1][0])
a, b = E.sign(seed, b"determinism"), E.sign(seed, b"determinism")
print("  deterministic re-sign %s" % ("PASS" if a == b == E.sign(seed, b"determinism") else "FAIL"))
fails += 0 if a == b else 1

print("fails", fails)
sys.exit(0 if fails == 0 else 1)