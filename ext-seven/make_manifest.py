#!/usr/bin/env python3
"""Rebuild manifest.json for this family and print the verdict fingerprint.

    python make_manifest.py            # rewrite manifest.json
    python make_manifest.py --check    # verify without writing, exit 1 if anything differs
"""
import hashlib, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LISTED = ["README.md", "cases.json", "expectations.json", "clauses.json", "defects.json", "check_ext.py"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main():
    check = "--check" in sys.argv
    files = {}
    for rel in LISTED:
        p = os.path.join(HERE, rel)
        if not os.path.exists(p):
            print("FAIL missing", rel)
            return 1
        files[rel] = {"bytes": os.path.getsize(p), "sha256": sha(p)}
    man = {"set_id": "wg2-d5-ext-seven", "version": "0.1.0",
           "text_newlines": "LF only; every file above is checked for CR by the parent package's audit",
           "total_bytes": sum(v["bytes"] for v in files.values()), "files": files}
    text = json.dumps(man, ensure_ascii=False, indent=1) + "\n"
    mp = os.path.join(HERE, "manifest.json")
    if check:
        cur = open(mp, encoding="utf-8", newline="").read() if os.path.exists(mp) else ""
        print("manifest matches: %s" % (cur == text))
        return 0 if cur == text else 1
    with open(mp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote manifest.json %d bytes, %d files, total %d bytes" % (
        len(text.encode()), len(files), man["total_bytes"]))
    out = subprocess.run([sys.executable, os.path.join(HERE, "check_ext.py"), "--fingerprint"],
                         capture_output=True, text=True)
    fp = out.stdout.strip().split(": ")[-1]
    with open(os.path.join(HERE, "verdict_fingerprint.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(out.stdout.strip() + "\n")
    print(out.stdout.strip())
    return 0 if len(fp) == 64 else 1


if __name__ == "__main__":
    sys.exit(main())