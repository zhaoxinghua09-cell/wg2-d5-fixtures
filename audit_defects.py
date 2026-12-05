#!/usr/bin/env python
"""Apply each defect in defects.json to a copy of this package and report caught / missed.

A checker that catches nothing passes every package. This script exists so the claim
"two negative controls were run" is a command a reader can run, not a sentence.
No network; standard library only.
"""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
cat = json.load(open(os.path.join(HERE, "defects.json"), encoding="utf-8"))
rows = []
for d in cat["defects"]:
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "pkg")
        shutil.copytree(HERE, work)
        try:
            if d["id"] == "D1":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m = json.load(open(p, encoding="utf-8"))
                m["coverage"]["permit"] = m["coverage"]["permit"] - 1
                json.dump(m, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D2":
                p = os.path.join(work, "coverage_wg2.py")
                s = open(p, encoding="utf-8").read()
                s = s.replace("RESULT: %s", "RESULT:  %s", 1)
                open(p, "w", encoding="utf-8", newline="\n").write(s)
            elif d["id"] == "D3":
                p = os.path.join(work, "vectors", "rollover_vector_set.json")
                v = json.load(open(p, encoding="utf-8"))
                v["vectors"] = v["vectors"][:-1]
                json.dump(v, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D4":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m = json.load(open(p, encoding="utf-8"))
                m["mapping"][0]["wg2_outcome"] = "allow"
                json.dump(m, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D8":
                p = os.path.join(work, "gaps.json")
                g2 = json.load(open(p, encoding="utf-8"))
                for e in g2["gaps"]:
                    if e.get("term") == "remediate":
                        e["why_no_case"] = "because"
                json.dump(g2, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D9":
                p = os.path.join(work, "manifest.json")
                m2 = json.load(open(p, encoding="utf-8"))
                m2["external_record"]["locator"] = "https://github.com/zhaoxinghua09-cell/ai-seats-bridge"
                json.dump(m2, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D10":
                p = os.path.join(work, "manifest.json")
                m3 = json.load(open(p, encoding="utf-8"))
                for _e in m3["entry_points"]:
                    if _e.get("name") == "check":
                        _e.pop("requires", None)
                json.dump(m3, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D7":
                p = os.path.join(work, "gaps.json")
                g = json.load(open(p, encoding="utf-8"))
                g["gaps"] = [x for x in g["gaps"] if x.get("term") != "escalate"]
                json.dump(g, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            elif d["id"] == "D5":
                open(os.path.join(work, "notes.txt"), "w", encoding="utf-8").write("extra\n")
            if d["id"] == "D6":
                subprocess.run([sys.executable, os.path.join(work, "check_vectors.py"),
                                os.path.join(work, "vectors", "rollover_vector_set.json"),
                                "--json", os.path.join(work, "out.json")],
                               capture_output=True, text=True, timeout=120, cwd=work)
                r = subprocess.run([sys.executable, os.path.join(work, "coverage_wg2.py"),
                                    os.path.join(work, "out.json"),
                                    os.path.join(work, "wg2_d5_coverage_v0.1.json"),
                                    "--require", "remediat"], capture_output=True, text=True, timeout=120)
                caught = r.returncode == 4
            else:
                r = subprocess.run([sys.executable, os.path.join(work, "validate_manifest.py")],
                                   capture_output=True, text=True, timeout=120)
                caught = r.returncode == 3
            needle = d.get("needle", "")
            semantic = needle and needle in r.stdout
            first = next((ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith("- ")), "")
            if not caught:
                verdict = "MISSED"
            elif semantic:
                verdict = "caught"
            else:
                verdict = "caught-by-digest"
            rows.append((d["id"], verdict, first[:96]))
        except Exception as e:  # noqa: BLE001
            rows.append((d["id"], "UNREACHABLE", type(e).__name__))

print("defect catalogue: %d entries" % len(cat["defects"]))
for i, s, msg in rows:
    print("  %-3s %-11s %s" % (i, s, msg))
missed = [r for r in rows if r[1] != "caught"]
print("\nRESULT: %s (caught %d/%d)" % ("PASS" if not missed else "FAIL", len(rows) - len(missed), len(rows)))
sys.exit(0 if not missed else 3)
