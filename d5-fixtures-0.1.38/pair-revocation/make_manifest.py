"""manifest.json + cross-run verdict fingerprint for pair-revocation.

Coverage rule (changed in 0.1.1): the manifest pins every file in this
directory except manifest.json itself. The 0.1.0 version listed five filenames
by hand, which left make_manifest.py and verdict_fingerprint.txt unpinned - the
generator and the evidence. Anything unpinned can be rewritten without the
manifest noticing, which defeats the point of having one.

Order: fingerprint first (it writes a file), manifest second (it hashes it).
"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = {"manifest.json"}


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def listed():
    return [n for n in sorted(os.listdir(HERE))
            if os.path.isfile(os.path.join(HERE, n))
            and n not in SKIP and not n.endswith((".pyc", ".pyo"))]


def fingerprint():
    r = subprocess.run([sys.executable, "check_pair.py"], cwd=HERE, capture_output=True, text=True)
    lines = [l.strip() for l in r.stdout.splitlines() if l.strip().startswith(("R1", "R2", "C1", "C2"))]
    if len(lines) < 4:
        print("FAIL expected 4 verdict lines, got %d" % len(lines))
        return None, r.returncode
    fp = hashlib.sha256(("\n".join(lines)).encode()).hexdigest()
    open(os.path.join(HERE, "verdict_fingerprint.txt"), "w", encoding="utf-8", newline="\n").write(
        "\n".join(lines) + "\n\nverdict fingerprint: " + fp + "\nexit: %d\n" % r.returncode)
    return fp, r.returncode


def build():
    entries, crlf = {}, []
    for name in listed():
        p = os.path.join(HERE, name)
        raw = open(p, "rb").read()
        if b"\r" in raw:
            crlf.append(name)
        entries[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    m = {"set_id": "wg2-d5-pair-revocation", "version": "0.1.1",
         "coverage": "every file in this directory except manifest.json",
         "text_newlines": "LF only; checked on every run",
         "files": entries,
         "total_bytes": sum(v["bytes"] for v in entries.values())}
    return json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n", m, crlf


if "--check" in sys.argv:
    text, m, _ = build()
    cur = open(os.path.join(HERE, "manifest.json"), encoding="utf-8", newline="").read()
    same = cur == text
    print("manifest matches: %s (%d files)" % (same, len(m["files"])))
    sys.exit(0 if same else 1)

fp, rc = fingerprint()
if fp is None:
    sys.exit(2)
text, m, crlf = build()
if crlf:
    print("CRLF in:", crlf)
    sys.exit(2)
open(os.path.join(HERE, "manifest.json"), "w", encoding="utf-8", newline="\n").write(text)
again, _, _ = build()
if again != text:
    print("FAIL manifest is not a fixed point of its own file set")
    sys.exit(2)
print("manifest written, total", m["total_bytes"], "bytes over", len(m["files"]), "files")
print("manifest sha256", hashlib.sha256(text.encode()).hexdigest())
print("verdict fingerprint", fp, "| exit", rc)