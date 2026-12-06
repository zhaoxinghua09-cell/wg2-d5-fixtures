#!/usr/bin/env python3
"""d5_lint.py - one generic linter for every artifact in the WG2 D5 family.

Why this exists: each artifact in this family shipped with its own bespoke
self-check, so the answer to "is this package sound?" depended on which script
you happened to run. This linter asks the same questions of every package:

  L01 manifest missing or unparsable
  L02 declared file missing, wrong size, or wrong digest
  L03 file present but not declared
  L04 subdirectory carrying its own manifest, verified as an independent artifact
  L05 CRLF in a text file            (the defect that killed WG0-056 and D29)
  L06 UTF-8 BOM
  L07 secret-shaped string            (sk-, ghp_, github_pat_, AKIA, PRIVATE KEY)
  L08 absolute local path             (C:\\, /Users/, /home/<user>/)
  L09 python file does not compile
  L10 entry point names a file that is not in the package
  L11 entry point exits non-zero                       (only with --run)
  L12 two runs of an entry point disagree              (only with --twice)
  L13 declared json file does not parse

Usage:
  python d5_lint.py <dir> [--json out.json] [--run] [--twice] [--quiet]

Exit: 0 all clear, 1 problems found, 2 usage/crash.

std, restricted to: it must itself be LF-only, dependency-free (stdlib), and
have no side effects on the package it inspects.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

TEXT_EXT = {".md", ".json", ".jsonl", ".py", ".txt", ".rst", ".yml", ".yaml",
            ".cfg", ".csv", ".html", ".tsv"}
BIN_EXT = {".zip", ".png", ".jpg", ".jpeg", ".docx", ".pdf", ".gif", ".whl"}
GENERATED = {"manifest.json", "out.json", "out_nocrypt.json", "claim_report.json"}
SKIP_DIRS = {"__pycache__", ".git", ".github", ".idea", ".pytest_cache"}

SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|AKIA[0-9A-Z]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)")
ABS_RE = re.compile(r"([A-Za-z]:\\\\|[A-Za-z]:\\|/Users/[A-Za-z0-9._-]+/|/home/[a-z0-9]+/)")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def norm_files(man):
    """Accept both manifest shapes: files=[{path,bytes,sha256}] and files={path:{...}}."""
    out = []
    f = man.get("files")
    if isinstance(f, list):
        for e in f:
            out.append((e["path"], e.get("bytes"), e.get("sha256")))
    elif isinstance(f, dict):
        for p, e in f.items():
            out.append((p, e.get("bytes"), e.get("sha256")))
    return out


class Lint:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.problems = []   # (code, path, detail)
        self.notes = []      # informational
        self.verified = []   # artifacts verified, incl. siblings
        self.entry_rc = {}

    def add(self, code, path, detail):
        self.problems.append((code, path, detail))

    # ---------- per-artifact ----------
    def lint_one(self, adir, label):
        mpath = os.path.join(adir, "manifest.json")
        if not os.path.exists(mpath):
            self.add("L01", label, "manifest.json missing")
            return
        try:
            man = json.loads(open(mpath, "rb").read().decode("utf-8"))
        except Exception as e:
            self.add("L01", label, "manifest unparsable: %s" % e)
            return

        declared = {}
        for p, nb, sh in norm_files(man):
            declared[p.replace("\\", "/")] = (nb, sh)
        if not declared:
            self.add("L01", label, "manifest declares no files")
            return

        # L02 digests
        for p, (nb, sh) in sorted(declared.items()):
            fp = os.path.join(adir, p)
            if not os.path.exists(fp):
                self.add("L02", label + "/" + p, "declared but missing")
                continue
            raw = open(fp, "rb").read()
            if nb is not None and len(raw) != nb:
                self.add("L02", label + "/" + p, "size %d != declared %d" % (len(raw), nb))
            if sh and sha(raw) != sh:
                self.add("L02", label + "/" + p, "sha256 differs from declared")

        # sibling artifacts
        sibs = {s.get("dir") for s in (man.get("sibling_artifacts") or []) if s.get("dir")}
        for name in sorted(os.listdir(adir)):
            d = os.path.join(adir, name)
            if os.path.isdir(d) and name not in SKIP_DIRS and os.path.exists(
                    os.path.join(d, "manifest.json")):
                if sibs and name not in sibs:
                    self.notes.append("%s/%s has its own manifest but is not in sibling_artifacts"
                                      % (label, name))
                if not sibs:
                    self.notes.append("%s/%s verified as independent artifact" % (label, name))
                self.lint_one(d, label + "/" + name)

        # L03 undeclared files
        for dirpath, dirnames, filenames in os.walk(adir):
            dirnames[:] = [x for x in dirnames if x not in SKIP_DIRS]
            if os.path.abspath(dirpath) != adir and os.path.exists(
                    os.path.join(dirpath, "manifest.json")):
                dirnames[:] = []           # handled by its own pass
                continue
            for fn in filenames:
                if fn.endswith((".pyc", ".pyo")):
                    continue
                rel = os.path.relpath(os.path.join(dirpath, fn), adir).replace("\\", "/")
                if rel in declared or fn in GENERATED:
                    continue
                if rel == "manifest.json":
                    continue
                self.add("L03", label + "/" + rel, "present but not declared")

        # L14 one page per language: the public page is English, the Chinese copy is a separate .zh-CN file
        main_readme = os.path.join(adir, "README.md")
        if os.path.exists(main_readme):
            body = open(main_readme, encoding="utf-8", errors="replace").read()
            cjk = sum(1 for ch in body if "\u4e00" <= ch <= "\u9fff")
            if cjk:
                self.add("L14", label + "/README.md",
                         "%d CJK characters; the public README is English only" % cjk)
            zh_readme = os.path.join(adir, "README.zh-CN.md")
            if os.path.exists(zh_readme):
                if "README.zh-CN.md" not in declared and label.count("/") == 0:
                    self.add("L14", label + "/README.zh-CN.md", "present but not declared")
                if "README.md" not in open(zh_readme, encoding="utf-8", errors="replace").read():
                    self.add("L14", label + "/README.zh-CN.md", "does not link back to README.md")

        # L05/L06/L07/L08/L13 on declared text files
        for p in sorted(declared):
            fp = os.path.join(adir, p)
            if not os.path.exists(fp):
                continue
            ext = os.path.splitext(p)[1].lower()
            if ext in BIN_EXT:
                continue
            raw = open(fp, "rb").read()
            if raw.startswith(b"\xef\xbb\xbf"):
                self.add("L06", label + "/" + p, "UTF-8 BOM")
            if ext not in TEXT_EXT and b"\r" not in raw:
                continue
            if b"\r" in raw:
                n = raw.count(b"\r\n") + raw.count(b"\r") - raw.count(b"\r\n")
                self.add("L05", label + "/" + p, "%d CR (CRLF lines or bare CR)" % n)
            try:
                txt = raw.decode("utf-8")
            except UnicodeDecodeError as e:
                self.add("L05", label + "/" + p, "not valid UTF-8: %s" % e)
                continue
            m = SECRET_RE.search(txt)
            if m:
                self.add("L07", label + "/" + p, "secret-shaped string: " + m.group(0)[:12] + "...")
            # L08 only for prose and json, python legitimately contains path regexes
            if ext != ".py":
                m = ABS_RE.search(txt)
                if m:
                    self.add("L08", label + "/" + p, "absolute path: " + m.group(0))
            if ext == ".py":
                try:
                    compile(txt, p, "exec")
                except SyntaxError as e:
                    self.add("L09", label + "/" + p, "syntax error line %s: %s" % (e.lineno, e.msg))
            if ext in (".json", ".jsonl"):
                try:
                    if ext == ".json":
                        json.loads(txt)
                    else:
                        for ln in txt.splitlines():
                            if ln.strip():
                                json.loads(ln)
                except Exception as e:
                    self.add("L13", label + "/" + p, "json does not parse: %s" % str(e)[:70])

        # L10 entry points
        for ep in (man.get("entry_points") or []):
            cmd = ep.get("command", "")
            mm = re.match(r"\s*python(?:3)?\s+([\w./\\-]+\.py)", cmd)
            if not mm:
                self.notes.append("%s entry '%s' not a plain python file command; not checked"
                                  % (label, ep.get("name")))
                continue
            target = mm.group(1).replace("\\", "/")
            if not os.path.exists(os.path.join(adir, target)):
                self.add("L10", label, "entry '%s' runs missing file %s" % (ep.get("name"), target))

        self.verified.append((label, len(declared)))

    # ---------- run ----------
    def run_entry(self, adir, label, ep, twice):
        cmd = ep.get("command", "")
        mm = re.match(r"\s*python(?:3)?\s+([\w./\\-]+\.py)(.*)$", cmd)
        if not mm:
            return
        script, rest = mm.group(1), mm.group(2)
        args = [sys.executable, script] + rest.split()
        want = ep.get("expect_exit", 0)
        outs = []
        for _ in range(2 if twice else 1):
            p = subprocess.run(args, cwd=adir, capture_output=True, text=True, timeout=900)
            outs.append(p.returncode)
            if p.returncode != want:
                self.add("L11", label + "/" + ep.get("name", script),
                         "exit %d (declared %d): %s" % (p.returncode, want,
                                                        (p.stderr or p.stdout).strip().splitlines()[-1][:120]
                                                        if (p.stderr or p.stdout).strip() else "no output"))
                break
        self.entry_rc[label + "/" + ep.get("name", script)] = outs
        if twice and len(outs) == 2 and outs[0] != outs[1]:
            self.add("L12", label + "/" + ep.get("name"), "exit codes differ between runs %s" % outs)

    def walk_entries(self, adir, label, run, twice):
        mpath = os.path.join(adir, "manifest.json")
        if not os.path.exists(mpath):
            return
        man = json.loads(open(mpath, "rb").read().decode("utf-8"))
        for ep in (man.get("entry_points") or []):
            if run:
                self.run_entry(adir, label, ep, twice)
        for name in sorted(os.listdir(adir)):
            d = os.path.join(adir, name)
            if os.path.isdir(d) and name not in SKIP_DIRS and os.path.exists(
                    os.path.join(d, "manifest.json")):
                self.walk_entries(d, label + "/" + name, run, twice)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--json", metavar="OUT")
    ap.add_argument("--run", action="store_true", help="execute every declared entry point")
    ap.add_argument("--twice", action="store_true", help="run each entry point twice (implies --run)")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    if not os.path.isdir(a.dir):
        print("not a directory: " + a.dir)
        return 2
    twice = a.twice
    run = a.run or a.twice

    L = Lint(a.dir)
    L.lint_one(L.root, ".")
    L.walk_entries(L.root, ".", run, twice)

    if not a.quiet:
        print("d5_lint  %s" % L.root)
        for label, n in L.verified:
            print("  artifact %-40s %3d declared files verified" % (label, n))
        for n in L.notes:
            print("  note: " + n)
        for k, v in L.entry_rc.items():
            print("  ran %-55s exits %s" % (k, v))
        for code, path, detail in L.problems:
            print("  %s %-50s %s" % (code, path, detail))
        print("problems: %d" % len(L.problems))
        print("RESULT: " + ("PASS" if not L.problems else "FAIL"))

    if a.json:
        doc = {"dir": L.root,
               "verified": L.verified,
               "entry_exits": L.entry_rc,
               "notes": L.notes,
               "problems": [{"code": c, "path": p, "detail": d} for c, p, d in L.problems],
               "result": "PASS" if not L.problems else "FAIL"}
        open(a.json, "w", encoding="utf-8", newline="\n").write(
            json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    return 0 if not L.problems else 1


if __name__ == "__main__":
    sys.exit(main())