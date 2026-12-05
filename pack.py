#!/usr/bin/env python
"""Rebuild the distribution archive from this directory, byte for byte.

The manifest pinning every member is only half a guarantee: a reader who cannot rebuild the archive can
verify the files but not that the archive they hold is the archive we meant. So the order, the timestamps
and the compression level are fixed here rather than left to the local clock.

    python pack.py ../d5-fixtures-0.1.23.zip     # from inside the unpacked package
    sha256sum ../d5-fixtures-0.1.23.zip          # compare with the digest in the run log

Exit 0 if the archive was written. This script is not part of the manifest: it lists itself.
"""
import json, os, sys, zipfile

FIXED = (1980, 1, 1, 0, 0, 0)


def build(here, out):
    man = json.load(open(os.path.join(here, "manifest.json"), encoding="utf-8"))
    prefix = "d5-fixtures-" + man["version"] + "/"
    paths = sorted(f["path"] for f in man["files"])
    # sibling families carry their own manifests: they are not in files[], but they are in the archive
    for s in man.get("sibling_artifacts", []):
        d = os.path.join(here, s["dir"])
        for dirpath, dirnames, names in os.walk(d):
            dirnames[:] = [x for x in dirnames if x not in ("__pycache__", ".git", ".hg", ".svn")]
            for n in names:
                if n.endswith((".pyc", ".pyo")):
                    continue
                paths.append(os.path.relpath(os.path.join(dirpath, n), here).replace(os.sep, "/"))
    paths = sorted(set(paths))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for rel in paths:
            zi = zipfile.ZipInfo(prefix + rel, date_time=FIXED)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zi.create_system = 3
            z.writestr(zi, open(os.path.join(here, rel), "rb").read(), compresslevel=9)
        zi = zipfile.ZipInfo(prefix + "manifest.json", date_time=FIXED)
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        zi.create_system = 3
        z.writestr(zi, open(os.path.join(here, "manifest.json"), "rb").read(), compresslevel=9)
    return os.path.getsize(out)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "repacked.zip")
    n = build(here, out)
    import hashlib
    print("wrote %s %d bytes %s" % (out, n, hashlib.sha256(open(out, "rb").read()).hexdigest()))
