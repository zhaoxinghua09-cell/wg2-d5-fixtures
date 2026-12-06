#!/usr/bin/env python3
"""Rebuild manifest.json for this family and print the verdict fingerprint.

    python make_manifest.py            # rewrite verdict_fingerprint.txt then manifest.json
    python make_manifest.py --check    # verify without writing, exit 1 if anything differs

Coverage rule, and the reason this file changed in 0.1.1: the manifest covers
*every* file in this directory except manifest.json itself. The earlier version
listed six hand-picked files and therefore left two unpinned - this generator
and verdict_fingerprint.txt, i.e. the generator and the evidence. A manifest
that cannot notice its own fingerprint file being rewritten is not a manifest,
it is a table of contents.

Order matters: the fingerprint is computed first, because it writes a file that
the manifest then has to hash.
"""
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = {"manifest.json"}
SKIP_EXT = (".pyc", ".pyo")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def listed():
    out = []
    for name in sorted(os.listdir(HERE)):
        p = os.path.join(HERE, name)
        if not os.path.isfile(p) or name in SKIP or name.endswith(SKIP_EXT):
            continue
        out.append(name)
    return out


def fingerprint():
    out = subprocess.run([sys.executable, os.path.join(HERE, "check_ext.py"), "--fingerprint"],
                         capture_output=True, text=True)
    text = out.stdout.strip()
    if len(text.split(": ")[-1]) != 64:
        print("FAIL fingerprint not 64 hex: %r" % text[:120])
        return None
    with open(os.path.join(HERE, "verdict_fingerprint.txt"), "w",
              encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    return text


def build():
    files = {}
    for rel in listed():
        files[rel] = {"bytes": os.path.getsize(os.path.join(HERE, rel)),
                      "sha256": sha(os.path.join(HERE, rel))}
    man = {"set_id": "wg2-d5-ext-seven", "version": "0.1.1",
           "coverage": "every file in this directory except manifest.json",
           "text_newlines": "LF only; every file above is checked for CR by the parent package's audit",
           "total_bytes": sum(v["bytes"] for v in files.values()), "files": files}
    return json.dumps(man, ensure_ascii=False, indent=1) + "\n", len(files)


def main():
    check = "--check" in sys.argv
    mp = os.path.join(HERE, "manifest.json")
    if check:
        text, n = build()
        cur = open(mp, encoding="utf-8", newline="").read() if os.path.exists(mp) else ""
        same = cur == text
        print("manifest matches: %s (%d files)" % (same, n))
        if not same:
            print("  hint: run python make_manifest.py")
        return 0 if same else 1

    fp = fingerprint()
    if fp is None:
        return 1
    text, n = build()
    with open(mp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    again, _ = build()
    if again != text:
        print("FAIL manifest is not a fixed point of its own file set")
        return 1
    print("wrote manifest.json %d bytes, %d files, total %d bytes" % (
        len(text.encode()), n, json.loads(text)["total_bytes"]))
    print(fp)
    return 0


if __name__ == "__main__":
    sys.exit(main())