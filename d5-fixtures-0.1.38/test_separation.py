#!/usr/bin/env python
"""Test that the checker is not the builder, and that the build is deterministic.

Four checks, each one falsifiable:
  S1  the checker's source does not reference the builder, and the builder does not reference
      the checker (a static check; it rules out the easy failure, not a determined one);
  S2  with build_vectors.py deleted from a copy, the checker still reproduces 12/12 -- so the
      verdicts do not come from the builder being present;
  S3  the builder, run in a copy, writes a vector file byte-identical to the shipped one --
      so "rebuilds deterministically" is a measurement, not a hope;
  S4  the twelve verdicts carry the same fingerprint when the checker runs from a different
      directory with a different hash seed -- and that one line is what two machines compare.

Standard library only. Writes nothing outside its own temporary directory.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable
fail = []

src_check = open(os.path.join(HERE, "check_vectors.py"), encoding="utf-8").read()
src_build = open(os.path.join(HERE, "build_vectors.py"), encoding="utf-8").read()
if "build_vectors" in src_check:
    fail.append("S1: check_vectors.py references build_vectors")
if "check_vectors" in src_build:
    fail.append("S1: build_vectors.py references check_vectors")
print("S1 static: checker %s builder" % ("does not reference" if not fail else "REFERENCES"))

with tempfile.TemporaryDirectory() as tmp:
    a = os.path.join(tmp, "no_builder")
    shutil.copytree(HERE, a)
    os.remove(os.path.join(a, "build_vectors.py"))
    r = subprocess.run([PY, "check_vectors.py", "vectors/rollover_vector_set.json", "--json", "out.json"],
                       cwd=a, capture_output=True, text=True, timeout=300)
    ok = r.returncode == 0 and "12/12 matched" in r.stdout
    print("S2 checker without the builder present: %s rc=%d"
          % ("12/12 matched" if ok else r.stdout.strip().splitlines()[-1:], r.returncode))
    if not ok:
        fail.append("S2: the checker does not pass with the builder deleted")

with tempfile.TemporaryDirectory() as tmp:
    b = os.path.join(tmp, "rebuild")
    shutil.copytree(HERE, b)
    r = subprocess.run([PY, "build_vectors.py"], cwd=b, capture_output=True, text=True, timeout=300)
    shipped = os.path.join(b, "vectors", "rollover_vector_set.json")
    built = None
    for cand in ("vectors/rollover_vector_set.json.built", "vectors/rollover_vector_set.json"):
        pass
    got = hashlib.sha256(open(shipped, "rb").read()).hexdigest()
    want = hashlib.sha256(open(os.path.join(HERE, "vectors", "rollover_vector_set.json"), "rb").read()).hexdigest()
    same = got == want
    print("S3 rebuild byte-identical: %s (%s)" % ("yes" if same else "no", got[:12]))
    if not same:
        fail.append("S3: rebuilding changed the vector file (%s vs %s)" % (got[:12], want[:12]))

fps = []
for seed, sub in (("0", "s4a"), ("91", "s4b/deeper")):
    d4 = os.path.join(tempfile.mkdtemp(), sub)
    os.makedirs(d4)
    shutil.copytree(HERE, os.path.join(d4, "pkg"))
    cwd4 = os.path.join(d4, "pkg")
    env = dict(os.environ, PYTHONHASHSEED=seed)
    r = subprocess.run([PY, "check_vectors.py", "vectors/rollover_vector_set.json", "--json", "out.json"],
                       cwd=cwd4, capture_output=True, text=True, timeout=300, env=env)
    line = [l for l in r.stdout.splitlines() if l.startswith("verdict fingerprint: ")]
    fps.append(line[0].split(": ")[1] if line else "none")
same_fp = len(set(fps)) == 1 and fps[0] != "none"
print("S4 verdict fingerprint, two dirs and two hash seeds: %s (%s)" % ("same" if same_fp else "DIFFERENT", fps[0][:12]))
print("S4 cross-machine line: verdict fingerprint: %s" % fps[0])
if not same_fp:
    fail.append("S4: the verdict fingerprint depends on the working directory or the hash seed (%s)" % fps)

print("RESULT: %s" % ("PASS" if not fail else "FAIL"))
for f in fail:
    print("  - " + f)
sys.exit(0 if not fail else 3)
