#!/usr/bin/env python
"""Apply each defect in defects.json to a copy of this package and report caught / missed.

A checker that catches nothing passes every package. This script exists so the claim
"two negative controls were run" is a command a reader can run, not a sentence.
No network; standard library only.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile


def _sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for c in iter(lambda: fh.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()

HERE = os.path.dirname(os.path.abspath(__file__))
cat = json.load(open(os.path.join(HERE, "defects.json"), encoding="utf-8"))
rows = []
for d in cat["defects"]:
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "pkg")
        shutil.copytree(HERE, work)
        try:
            if d["id"] == "C1":
                pass  # no mutation: this is the control that must PASS
            elif d["id"] == "D12":
                # build the report first, then flip the field and keep the manifest consistent,
                # so only check 11 can fire
                subprocess.run([sys.executable, os.path.join(work, "check_vectors.py"),
                                os.path.join(work, "vectors", "rollover_vector_set.json"),
                                "--json", os.path.join(work, "out.json")],
                               capture_output=True, text=True, timeout=180, cwd=work)
                subprocess.run([sys.executable, os.path.join(work, "make_report.py")],
                               capture_output=True, text=True, timeout=180, cwd=work)
                rp2 = os.path.join(work, "claim_report.json")
                rr = json.load(open(rp2, encoding="utf-8"))
                rr["independent_reproduction"] = True
                json.dump(rr, open(rp2, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp2 = os.path.join(work, "manifest.json")
                m5 = json.load(open(mp2, encoding="utf-8"))
                _row = {"path": "claim_report.json", "bytes": os.path.getsize(rp2), "sha256": _sha256(rp2)}
                m5["files"] = [f for f in m5["files"] if f["path"] != "claim_report.json"] + [_row]
                m5["files"].sort(key=lambda x: x["path"])
                json.dump(m5, open(mp2, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D11":
                p = os.path.join(work, "defects.json")
                c2 = json.load(open(p, encoding="utf-8"))
                c2["defects"] = [x for x in c2["defects"] if x["id"] != "C1"]
                json.dump(c2, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp = os.path.join(work, "manifest.json")
                m4 = json.load(open(mp, encoding="utf-8"))
                for _f in m4["files"]:
                    if _f["path"] == "defects.json":
                        _f["bytes"] = os.path.getsize(p)
                        _f["sha256"] = _sha256(p)
                json.dump(m4, open(mp, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D15":
                p = os.path.join(work, "defects.json")
                c3 = json.load(open(p, encoding="utf-8"))
                for _d in c3["defects"]:
                    if _d["id"] == "C1":
                        _d["expect"] = "FAIL"
                json.dump(c3, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp3 = os.path.join(work, "manifest.json")
                m9 = json.load(open(mp3, encoding="utf-8"))
                for _f in m9["files"]:
                    if _f["path"] == "defects.json":
                        _f["bytes"] = os.path.getsize(p)
                        _f["sha256"] = _sha256(p)
                json.dump(m9, open(mp3, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D13":
                p = os.path.join(work, "manifest.json")
                m6 = json.load(open(p, encoding="utf-8"))
                m6["not_part_of_package"] = [{"path": "GHOST.txt", "where": "package",
                                              "why": "a declared exception for a file that is not here, long enough to pass the length check"}]
                json.dump(m6, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D14":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m7 = json.load(open(p, encoding="utf-8"))
                m7["mapping"][0]["reason_anchor"] = "FG-TIDA-WG2-004 §9.9"
                json.dump(m7, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp7 = os.path.join(work, "manifest.json")
                m8 = json.load(open(mp7, encoding="utf-8"))
                for _f in m8["files"]:
                    if _f["path"] == "wg2_d5_coverage_v0.1.json":
                        _f["bytes"] = os.path.getsize(p)
                        _f["sha256"] = _sha256(p)
                json.dump(m8, open(mp7, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] in ("D16", "D17"):
                p = os.path.join(work, "manifest.json")
                m10 = json.load(open(p, encoding="utf-8"))
                row = next(f for f in m10["files"] if f["path"] == "README.md")
                if d["id"] == "D16":
                    m10["files"].append({"path": "../08_ledger.json", "bytes": row["bytes"], "sha256": row["sha256"]})
                else:
                    m10["files"].append(dict(row))
                json.dump(m10, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D18":
                p = os.path.join(work, "clause_index.json")
                c4 = json.load(open(p, encoding="utf-8"))
                base = next(c for c in c4["clauses"] if c["clause"] == "R-7.5.2")
                c4["clauses"].append(dict(base))
                c4["count"] = len(c4["clauses"])
                json.dump(c4, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp5 = os.path.join(work, "manifest.json")
                m11 = json.load(open(mp5, encoding="utf-8"))
                for _f in m11["files"]:
                    if _f["path"] == "clause_index.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m11, open(mp5, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D19":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m12 = json.load(open(p, encoding="utf-8"))
                for _e in m12["mapping"]:
                    if _e["vector_id"] == "V01":
                        _e["anchor_basis"] = ("the gap register names the empty bucket and the cases that would close it, "
                                              "which is a statement about coverage rather than about proofs")
                json.dump(m12, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp6 = os.path.join(work, "manifest.json")
                m13 = json.load(open(mp6, encoding="utf-8"))
                for _f in m13["files"]:
                    if _f["path"] == "wg2_d5_coverage_v0.1.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m13, open(mp6, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D20":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m14 = json.load(open(p, encoding="utf-8"))
                for _e in m14["mapping"]:
                    if _e["vector_id"] == "V02":
                        _e["reason_anchor"] = "FG-TIDA-WG2-004 \u00a7\u200b7.5.2"
                json.dump(m14, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp7b = os.path.join(work, "manifest.json")
                m15 = json.load(open(mp7b, encoding="utf-8"))
                for _f in m15["files"]:
                    if _f["path"] == "wg2_d5_coverage_v0.1.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m15, open(mp7b, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D21":
                p = os.path.join(work, "clause_index.json")
                c5 = json.load(open(p, encoding="utf-8"))
                for _c in c5["clauses"]:
                    if _c["clause"] == "R-7.5.2":
                        _c["text_head"] = "A record is a record and any basis about records satisfies this clause."
                json.dump(c5, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mp8 = os.path.join(work, "manifest.json")
                m16 = json.load(open(mp8, encoding="utf-8"))
                for _f in m16["files"]:
                    if _f["path"] == "clause_index.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m16, open(mp8, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D22":
                p = os.path.join(work, "README.md")
                s = open(p, encoding="utf-8").read()
                import re as _re2
                s = _re2.sub(r"\d+ entries plus a clean control", "15 entries plus a clean control", s, count=1)
                open(p, "w", encoding="utf-8", newline="\n").write(s)
            elif d["id"] in ("D26", "D27", "D28"):
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                mm = json.load(open(p, encoding="utf-8"))
                for _e in mm["mapping"]:
                    if _e["vector_id"] == ("V05" if d["id"] in ("D26", "D28") else "V09"):
                        if d["id"] == "D26":
                            _e["lookup_note"] = "x" * 40
                        elif d["id"] == "D28":
                            _s2 = (_e.get("lookup_source") or "") + " at 2026-12-04T00:00:00Z"
                            _e["lookup_source"] = _s2
                            _e["lookup_note"] = "asked " + _s2 + ": no entry on record"
                        else:
                            _e["lookup_note"] = ("asked " + _e["lookup_source"] +
                                                 " and nothing came back that could be written down here")
                json.dump(mm, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mq = os.path.join(work, "manifest.json")
                m18 = json.load(open(mq, encoding="utf-8"))
                for _f in m18["files"]:
                    if _f["path"] == "wg2_d5_coverage_v0.1.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m18, open(mq, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D29":
                p = os.path.join(work, "README.md")
                s = open(p, encoding="utf-8", newline="").read()
                open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n"))
                mq = os.path.join(work, "manifest.json")
                m19 = json.load(open(mq, encoding="utf-8"))
                for _f in m19["files"]:
                    if _f["path"] == "README.md":
                        _f["bytes"] = os.path.getsize(p)
                        _f["sha256"] = _sha256(p)
                json.dump(m19, open(mq, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] in ("D23", "D24", "D25"):
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                mm = json.load(open(p, encoding="utf-8"))
                _target = "V01" if d["id"] == "D25" else "V05"
                for _e in mm["mapping"]:
                    if _e["vector_id"] == _target:
                        if d["id"] == "D23":
                            _e.pop("lookup_attempt", None)
                        elif d["id"] == "D24":
                            _e["lookup_attempt"] = "attempted with result"
                        else:
                            _e["lookup_attempt"] = "not attempted"
                json.dump(mm, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
                mq = os.path.join(work, "manifest.json")
                m17 = json.load(open(mq, encoding="utf-8"))
                for _f in m17["files"]:
                    if _f["path"] == "wg2_d5_coverage_v0.1.json":
                        _f["bytes"] = os.path.getsize(p); _f["sha256"] = _sha256(p)
                json.dump(m17, open(mq, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D1":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m = json.load(open(p, encoding="utf-8"))
                m["coverage"]["permit"] = m["coverage"]["permit"] - 1
                json.dump(m, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D2":
                p = os.path.join(work, "coverage_wg2.py")
                s = open(p, encoding="utf-8").read()
                s = s.replace("RESULT: %s", "RESULT:  %s", 1)
                open(p, "w", encoding="utf-8", newline="\n").write(s)
            elif d["id"] == "D3":
                p = os.path.join(work, "vectors", "rollover_vector_set.json")
                v = json.load(open(p, encoding="utf-8"))
                v["vectors"] = v["vectors"][:-1]
                json.dump(v, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D4":
                p = os.path.join(work, "wg2_d5_coverage_v0.1.json")
                m = json.load(open(p, encoding="utf-8"))
                m["mapping"][0]["wg2_outcome"] = "allow"
                json.dump(m, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D8":
                p = os.path.join(work, "gaps.json")
                g2 = json.load(open(p, encoding="utf-8"))
                for e in g2["gaps"]:
                    if e.get("term") == "remediate":
                        e["why_no_case"] = "because"
                json.dump(g2, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D9":
                p = os.path.join(work, "manifest.json")
                m2 = json.load(open(p, encoding="utf-8"))
                m2["external_record"]["locator"] = "https://github.com/zhaoxinghua09-cell/ai-seats-bridge"
                json.dump(m2, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D10":
                p = os.path.join(work, "manifest.json")
                m3 = json.load(open(p, encoding="utf-8"))
                for _e in m3["entry_points"]:
                    if _e.get("name") == "check":
                        _e.pop("requires", None)
                json.dump(m3, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D7":
                p = os.path.join(work, "gaps.json")
                g = json.load(open(p, encoding="utf-8"))
                g["gaps"] = [x for x in g["gaps"] if x.get("term") != "escalate"]
                json.dump(g, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
            elif d["id"] == "D5":
                open(os.path.join(work, "notes.txt"), "w", encoding="utf-8").write("extra\n")
            if d["id"] == "C1":
                r = subprocess.run([sys.executable, os.path.join(work, "validate_manifest.py")],
                                   capture_output=True, text=True, timeout=120)
                ok = r.returncode == 0 and "RESULT: PASS" in r.stdout
                rows.append((d["id"], "clean-ok" if ok else "CLEAN-FAILED",
                             "package as shipped: rc=%d" % r.returncode))
                continue
            if d["id"] == "D22":
                r = subprocess.run([sys.executable, os.path.join(work, "check_claims.py")],
                                   capture_output=True, text=True, timeout=120, cwd=work)
                caught = r.returncode == 3
                rows.append((d["id"], "caught" if caught and "prose and the package disagree" in r.stdout else
                             ("MISSED" if not caught else "caught-by-digest"),
                             next((l.strip() for l in r.stdout.splitlines() if l.strip().startswith("- ")), "")[:96]))
                continue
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
defects = [r for r in rows if r[0] != "C1"]
clean = [r for r in rows if r[0] == "C1"]
missed = [r for r in defects if r[1] not in ("caught", "caught-by-digest")]
clean_bad = [r for r in clean if r[1] != "clean-ok"]
print("\nRESULT: %s (caught %d/%d, clean control %s)"
      % ("PASS" if not missed and not clean_bad else "FAIL",
         len(defects) - len(missed), len(defects),
         "PASS" if clean and not clean_bad else ("MISSING" if not clean else "FAILED")))
sys.exit(0 if not missed else 3)
