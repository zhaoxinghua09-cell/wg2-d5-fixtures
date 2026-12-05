"""manifest.json + cross-run verdict fingerprint for pair-revocation 0.1.0."""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILES = ["README.md", "cases.json", "expectations.json", "clauses.json", "check_pair.py"]
TEXT_EXT = (".md", ".py", ".json", ".txt")

entries = {}
crlf = []
for name in FILES:
    p = os.path.join(HERE, name)
    raw = open(p, "rb").read()
    if name.endswith(TEXT_EXT) and (b"\r\n" in raw or b"\r" in raw.replace(b"\r\n", b"")):
        crlf.append(name)
    entries[name] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

m = {
    "set_id": "wg2-d5-pair-revocation",
    "version": "0.1.0",
    "text_newlines": "LF only; checked on every run",
    "files": entries,
    "total_bytes": sum(v["bytes"] for v in entries.values()),
}
if crlf:
    print("CRLF in:", crlf)
    sys.exit(2)

out = json.dumps(m, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
open(os.path.join(HERE, "manifest.json"), "w", encoding="utf-8", newline="\n").write(out)
print("manifest written, total", m["total_bytes"], "bytes over", len(entries), "files")
print("manifest sha256", hashlib.sha256(out.encode()).hexdigest())

# verdict fingerprint: the four derived verdicts, one line
r = subprocess.run([sys.executable, "check_pair.py"], cwd=HERE, capture_output=True, text=True)
lines = [l.strip() for l in r.stdout.splitlines() if l.strip().startswith(("R1", "R2", "C1", "C2"))]
fp = hashlib.sha256(("\n".join(lines)).encode()).hexdigest()
print("verdict fingerprint", fp, "| exit", r.returncode)
open(os.path.join(HERE, "verdict_fingerprint.txt"), "w", encoding="utf-8", newline="\n").write(
    "\n".join(lines) + "\n\nverdict fingerprint: " + fp + "\nexit: %d\n" % r.returncode)