"""Ed25519 signing and verification, pure Python, no third-party packages.

RFC 8032 sections 5.1.5, 5.1.6 and 5.1.7 written out, so that the fixture package can be
checked *and rebuilt* on a machine that has no `cryptography` installed. Verification came
first (0.1.27); signing followed in 0.1.44 because `build_vectors.py` still exited 5 without
the library while the README said "no third-party packages".

Signing here is deterministic - RFC 8032 derives the nonce from the key and the message, so the
same seed and message give the same 64 bytes on every machine and every backend. That is what
lets a rebuild be compared byte for byte rather than merely checked.

It is not constant time, and it is not a general-purpose crypto library: it signs the fixture
keys this package owns. A verifier that is slow but always answers beats one that is fast and
not installed; the same trade applies to the signer that produces the vectors it verifies.

Checked against RFC 8032 section 7.1 test vectors by test_ed25519.py.
"""
import hashlib

P = 2 ** 255 - 19
L = 2 ** 252 + 27742317777372353535851937790883648493
D = (-121665 * pow(121666, P - 2, P)) % P
I = pow(2, (P - 1) // 4, P)


def _inv(x):
    return pow(x, P - 2, P)


def _recover_x(y, sign):
    if y >= P:
        return None
    x2 = (y * y - 1) * _inv(D * y * y + 1) % P
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (P + 3) // 8, P)
    if (x * x - x2) % P != 0:
        x = x * I % P
    if (x * x - x2) % P != 0:
        return None
    if (x & 1) != sign:
        x = P - x
    return x


# extended coordinates (X, Y, Z, T) with x = X/Z, y = Y/Z, x*y = T/Z
def _add(p1, p2):
    X1, Y1, Z1, T1 = p1
    X2, Y2, Z2, T2 = p2
    a = (Y1 - X1) * (Y2 - X2) % P
    b = (Y1 + X1) * (Y2 + X2) % P
    c = T1 * 2 * D * T2 % P
    dd = Z1 * 2 * Z2 % P
    e, f, g, h = b - a, dd - c, dd + c, b + a
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _double(p1):
    X1, Y1, Z1, _T1 = p1
    a = X1 * X1 % P
    b = Y1 * Y1 % P
    c = 2 * Z1 * Z1 % P
    h = a + b
    e = h - (X1 + Y1) * (X1 + Y1)
    g = a - b
    f = c + g
    return (e * f % P, g * h % P, f * g % P, e * h % P)


def _mul(s, point):
    q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            q = _add(q, point)
        point = _double(point)
        s >>= 1
    return q


def _equal(p1, p2):
    X1, Y1, Z1, _ = p1
    X2, Y2, Z2, _ = p2
    return (X1 * Z2 - X2 * Z1) % P == 0 and (Y1 * Z2 - Y2 * Z1) % P == 0


_GY = 4 * _inv(5) % P
_GX = _recover_x(_GY, 0)
G = (_GX, _GY, 1, _GX * _GY % P)


def _decode_point(b):
    if len(b) != 32:
        return None
    y = int.from_bytes(b, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % P)


def _encode_point(Pt):
    X, Y, Z, _ = Pt
    zi = _inv(Z)
    x, y = X * zi % P, Y * zi % P
    b = bytearray(y.to_bytes(32, "little"))
    b[31] |= (x & 1) << 7
    return bytes(b)


def public_key(seed):
    """Derive the 32-byte public key from a 32-byte private seed (RFC 8032 5.1.5)."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return _encode_point(_mul(a, G))


def sign(seed, message):
    """Sign `message` with a 32-byte seed (RFC 8032 5.1.6). Deterministic: same input, same bytes."""
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    h = hashlib.sha512(seed).digest()
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    prefix = h[32:]
    pub = _encode_point(_mul(a, G))
    r = int.from_bytes(hashlib.sha512(prefix + message).digest(), "little") % L
    Rs = _encode_point(_mul(r, G))
    k = int.from_bytes(hashlib.sha512(Rs + pub + message).digest(), "little") % L
    S = (r + k * a) % L
    return Rs + S.to_bytes(32, "little")


class Signer:
    """Same four calls the `cryptography` object offers, so callers need no branch."""

    def __init__(self, seed):
        self.seed = seed
        self.public = public_key(seed)

    def public_bytes(self):
        return self.public

    def sign(self, message):
        return sign(self.seed, message)


def verify(public_key, signature, message):
    """Return True if `signature` (64 bytes) is valid for `message` under `public_key` (32 bytes)."""
    if len(signature) != 64 or len(public_key) != 32:
        return False
    A = _decode_point(public_key)
    if A is None:
        return False
    Rs = signature[:32]
    R = _decode_point(Rs)
    if R is None:
        return False
    S = int.from_bytes(signature[32:], "little")
    if S >= L:
        return False
    k = int.from_bytes(hashlib.sha512(Rs + public_key + message).digest(), "little") % L
    left = _mul(S, G)
    right = _add(R, _mul(k, A))
    return _equal(left, right)