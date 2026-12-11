# Rollover vector set v0.1.0: reproducibility after key and policy rotate together

> **复跑入口 / Rerun entry**: [SynomosAI/open-review-bench · START.md](https://github.com/SynomosAI/open-review-bench/blob/main/START.md) — 十分钟检查环境、跑出回执、三个环境下的 acceptance 数字（65/61/60），以及台子**不主张什么**。

**The question this answers.** When a transparency service replaces its signing key and its registration
policy at the same time, can an offline auditor still tell which policy version a given Signed Statement was
issued under, and replay the issuer-authentication check as it stood then? When replay is impossible the
answer has to be "not reproducible", not a default pass.

Where this comes from: RFC 9943 5.1.1.2 requires the service to let an auditor reproduce the registration
check, and on 2026-12-05 an author on the SCITT list (the VAP draft) asked publicly for implementations and
test vectors on exactly this point.

Four things this README records about its own history, each measured rather than argued:

- 0.1.21 required a lookup note to name its source and carry a timestamp or return code. The seventh red-team
  round moved the timestamp into `lookup_source` itself, leaving the note with the phrase "asked <that long
  string>" and no time in it. 0.1.22 strips the quoted source first, then looks for a timestamp or return code
  in what remains; `D28` is that case. The hole was one I made in the previous version.
- 0.1.23 made the archive reproducible, not just the vector set: `pack.py` is in the package, with fixed
  1980-01-01 timestamps, manifest-ordered members and a fixed compression level, so unpacking and repacking
  gives the same digest. Until then only half the property held.
- 0.1.24: the "byte-identical rebuild" claim had been measured on Windows only. Cloning the published
  package anonymously onto a Linux machine turned S3 red - rebuild gave `b4f33e46`, the release had
  `5bed2d2b` - because `build_vectors.py` wrote text mode, so Windows produced CRLF and Linux LF. The fix
  pins `\n`.
- 0.1.25 generalises that: no text file in the package may contain CRLF or a lone CR. `D29` rewrites this
  README as CRLF and updates every digest - all digests agree, the bytes are still wrong - and must go red.

The Chinese originals of this head and of the increment notes 0.1.13-0.1.28 are in
[`README.zh-CN.md`](README.zh-CN.md).

## v0.1.50 - one page per language, and a file the README had been pointing at

Two compliance defects, both mine, both found by reading the package instead of trusting it.

**The public README was in Chinese.** It had grown that way one release at a time: every increment note from
0.1.13 onward was written in Chinese, and the head of the file was Chinese too. A reader arriving from the
ITU page gets an English landing page or none. So `README.md` is now English end to end, and the Chinese is
in `README.zh-CN.md` - the same text, unedited, with a link back and an explicit note that it is the copy a
machine translator can be pointed at. The same split applies to `CHANGELOG.md` and to `ext-seven/README.md`.

**The README cited `run_log_selfrun.json`, and no such file existed.** It had been described in prose since
the twelve-vector release and never created; `manifest.json` never declared it, so nothing checked. This is
the same class of defect as the `RUNLOG.txt` 404 closed in 0.1.46: a prose pointer with nothing behind it.
It now exists, generated from an actual `check_vectors.py` run, and it says in its first line that it is a
self-run and not a third party's receipt.

One consequence worth stating rather than hiding: translating the twelve titles changed the vector set's
bytes, so its digest moved from `b4f33e46...` to `929089d2...`. The verdict fingerprint did not move
(`66ceafe5...`), which is the check that says only prose changed. The claim this file has always made - that
digests pin bytes, not sentences - is exactly why the two numbers had to be separated here.

## Increments 0.1.44 to 0.1.49 (English summary)

The public README is English only; the Chinese notes for these six increments are kept verbatim in
`README.zh-CN.md`, which is the machine-translatable copy.

- **0.1.44** - rebuild signs without third-party packages. `ed25519_pure.py` implements RFC 8032 signing
  and public-key export; the vector set is byte-identical to the run that used `cryptography`
  (at 0.1.44: `b4f33e46...`, 22323 bytes, four combinations of OS and library availability; 0.1.50
  translated the twelve titles, so the set now reads `929089d2...`, 22452 bytes, and the separation test
  compares against the file on disk rather than against a remembered number).
- **0.1.45** - a changelog, because charter section 9 asks for one. `CHANGELOG.md`, `history.json` and
  `check_changelog.py`. Measured while filling it: from 0.1.2 to 0.1.44 no case's expected outcome was
  changed after publication (`expect_changed` is empty).
- **0.1.46** - case A21, a parent that is itself a branch. The 0.1.45 checker answers `allow` on it and
  the 0.1.46 checker answers `reject / actions`: same input, opposite answer. The mirror also gained
  `RUNLOG.txt`, which `manifest.json` had been pointing at while it returned 404.
- **0.1.47** - A22 (four parents) and A23 (a loop that closes through a branch).
- **0.1.48** - A24 (two levels of nesting), A25 (two disjoint loops), A26 (a loop three branches long).
- **0.1.49** - A27 (five parents) and A28 (a diamond: two paths share one ancestor, which is not a loop
  and must be allowed).

At 0.1.49 the attenuation family carries 28 cases over 10 rules, with nine structural assertions that fail
the package if a named shape has no case. The shape gaps are converged; what remains open is evidence
quality (named experts, an unrelated third party's rerun), not more shapes.
## How to run

```
python check_vectors.py                       # print one verdict per case
python check_vectors.py --json out.json       # save the result
python build_vectors.py                       # rebuild the set from fixed seeds; must be byte-identical
```

Requires Python 3.11+, **no third-party packages**. Ed25519 verification lives in `ed25519_pure.py`
(RFC 8032 5.1.7); if `cryptography` is installed it is used, otherwise the pure-Python path runs, and both
give the same verdicts. `test_ed25519.py` checks them against the RFC 8032 7.1 vectors, a one-bit message
change, and the S>=L malleability case.
## Four outcomes, no fifth

| outcome | meaning |
|---|---|
| `reproducible` | an auditor can recompute the policy version and digest in force at the time, and replay issuer authentication where a key snapshot exists |
| `not-reproducible` | the material is insufficient, and the set says so explicitly (in this set: the case with no key snapshot) |
| `rejected` | a hard check failed: policy digest not bound, inclusion path broken, signature invalid, rotation record contradicts the audit record |
| `untested` | no rotation record exists for that period, so the rule cannot run; reported as untested, never as a pass |
## The twelve vectors

| ID | scenario | expected |
|---|---|---|
| V01 | inclusion before rotation | reproducible |
| V02 | log keeps growing after rotation; old receipt still verifies inclusion (against both roots) | reproducible |
| V03 | after rotation, name the policy version and digest in force then | reproducible |
| V04 | after rotation, replay issuer authentication (key snapshot on file) | reproducible |
| V05 | after rotation, no key snapshot | **not-reproducible** |
| V06 | forged policy digest (claims 1.0.0, digest is 2.0.0) | rejected |
| V07 | inclusion path tampered with | rejected |
| V08 | inclusion holds but the signature comes from an unregistered key (signature check alone catches it) | rejected |
| V09 | rotation record missing | **untested** |
| V10 | rotation record and audit record disagree about the post-rotation policy | rejected |
| V11 | a new statement registered under the new policy after rotation | reproducible |
| V12 | change one byte of the policy object and the digest changes (binding is effective) | rejected |

Self-run result: 12/12 as expected, see `run_log_selfrun.json` (it carries the whole set's sha256).
## Boundaries, stated plainly

- This is a reference implementation and its reference results, **run by the same operator** - not a
  third party's receipt. If you run it and get something else, your environment and your log govern.
- No assertion is made about the behaviour of any other implementation (including SCITT/RATS companion
  work); this set only fixes what verdict a given input should receive.
- Keys are derived from fixed seeds for reproducibility only and **must not be used in production**.
- Not covered: a live TS registration interface, cross-log consistency, semantic-version rollback of policy.
## Files

- `vectors/rollover_vector_set.json` - the vector set (public material only: keys, policies, statements, rotation records, audit records)
- `check_vectors.py` - independent checker (does not import the generator)
- `build_vectors.py` - deterministic rebuild script
- `run_log_selfrun.json` - this self-run's record
## What this does not establish

- It does not establish that the fixtures are correct, only that a second code path reaches the same verdicts on the cases it can reach.
- The two code paths are by the same author writing in the same week; they are not two independent parties.
- It does not establish that any other implementation is wrong. It states what input deserves what verdict, nothing about who currently gets it right.
- It does not establish that the clause index is a faithful transcription of chapter 7; the source file is not in the package, so its digest can be replaced and nothing here would notice.
- It does not establish independence of the run. Every result in this package is self-run.
## Numbers this README is accountable for

`check_claims.py` recomputes each of these and looks for the sentence verbatim; `manifest files` is the length of the manifest's own list, the same number the validator prints, not one more. If the prose drifts, the
build fails; a digest can pin the bytes and still let the sentence lie.

manifest files: 46
21 checks with no third-party packages
29 entries plus a clean control
exactly 1 of them must pass
12 cases, each a single enforcement-relevant question over the same signed statement
distinct wg2 buckets used: 4 of 6
32 clauses of chapter 7
mapping entries: 12
anchor distribution: §7.5.2=6, §7.3.4=2, §7.4.2=1, §7.5.1=1, §7.5.3=1, §7.6.1=1
vector set 929089d2a806
## 0.1.29 - one linter, and manifests that cover their own evidence

0.1.28 shipped three families and three separate self-checks, so the answer to
"is this package sound?" depended on which script the reader happened to run.
0.1.29 adds `d5_lint.py`, which asks the same thirteen questions of every family
(L01-L13 in its header), and it caught three things in 0.1.28 on first run:

- `ext-seven/manifest.json` pinned six files and left `make_manifest.py` and
  `verdict_fingerprint.txt` out - the generator and the evidence. A manifest that
  cannot notice its own fingerprint being rewritten is a table of contents.
- `pair-revocation/manifest.json` had the same hole, same two files.
- the repaired WG0-056 copy declared its three source files but not `validate.py`,
  so the checker itself was outside the checked set.

All three generators now pin every file in their directory except `manifest.json`,
and the fingerprint file is written before the manifest that hashes it. The
verdict fingerprints did not move: `66ceafe5...` / `42488eeb...` / `bf4878dd...`.
That is the point - coverage grew, verdicts did not.

Run `python d5_lint.py .` from the package root; add `--run` to execute every
declared entry point, `--twice` to require identical exits on both runs.

The first `--run` also caught the README: it still said `manifest files: 46`
and `20 checks` while the package had grown past both, i.e. the sentence-writing
checker had itself gone out of the loop. A number in prose is a claim like any
other, and prose does not update itself. Both are corrected here, and `claims`
is now one of the entry points the linter executes.

One gate stays red on purpose. `coverage-require` demands a `remediate` and an
`escalate` case in the main twelve, and the main twelve have neither - ext-seven
carries them, a separate family with its own fingerprint. Rather than soften the
gate, its manifest entry declares `expect_exit: 3` and the reason.
## 0.1.30 - a cloned tree is not a broken tree

The mirror is public, so the first thing a reviewer does is clone it, and the
first command they run is the self-check. That is how this was found:

```
$ git clone https://github.com/zhaoxinghua09-cell/wg2-d5-fixtures
$ cd wg2-d5-fixtures && python audit_defects.py
D28 caught - unlisted file present: .git/packed-refs
RESULT: FAIL (caught 29/29, clean control FAILED)
```

All twenty-nine defects were still caught. The *control* failed, because the
clean tree had a `.git` directory and the unlisted-file scan counted its objects.
A reviewer would have read that as "this package is broken", when the package was
fine and the scanner was wrong - the same mistake as the `__pycache__` bug in
0.1.27, one layer out. A good tree must not go red because it was used.

`validate_manifest.py` and `pack.py` now skip `.git`, `.hg` and `.svn` alongside
`__pycache__`, in both the nested-artifact scan and the unlisted-file scan.
No verdict moved: `66ceafe5...` / `42488eeb...` / `bf4878dd...`.
## 0.1.31 - the clone must equal the zip

A digest-pinned package has one quiet enemy: the reader's own tooling. Git for
Windows rewrites LF to CRLF on checkout by default, so a reviewer who clones the
mirror and then runs the self-check would see D29 - "CRLF in a shipped text file"
- and conclude the package was sloppy, when the CRLF was created by their git two
seconds earlier. We spent the morning repairing exactly that defect; shipping a
package that can manufacture it on checkout would be careless.

So the package now carries `.gitattributes`:

```
* -text
```

No end-of-line conversion for any path, on any platform. The file is declared in
the manifest like every other file, so it is pinned too. Verified by cloning a
local repository and running the self-check inside the clone, not by trusting the
setting.
## 0.1.32 - the count, again

0.1.31 made the package 24 declared files by adding `.gitattributes`; the README
still said 23. `check_claims.py` caught it on the anonymous re-run rather than
here:

```
- claim 'files': the README does not contain 'manifest files: 46'; the prose and
  the package disagree
```

Third drift in one day, all in the same direction: the artifact moved, the
sentence did not. The fix is ordering rather than care - the counting checker now
runs before the archive is built:

```
python d5_lint.py . --run --twice
python pack.py ../d5-fixtures-0.1.32.zip
python d5_lint.py ../unpacked --run --twice
```
## 0.1.33 - the ninth case

Issue #13 (Lars Kroehl, MolTrust) separates "the lookup was never attempted" from
"the lookup was attempted and nothing came back". Both were being written down as
indeterminate; the owners differ - a deployment gap versus the status service - and
draft-kroehl-agentic-trust-aae-03 5.2 wants the first to fail closed rather than
report a check that did not happen.

Our own record showed the hole plainly: 10 attempted with result, 2 attempted
without result, **0 never attempted**. So the twelfth-and-a-half case became the
ninth extension case, E9, with its own clause (`C-EXT-LOOKUP`) and a ninth seeded
defect, X9, which records the never-attempted lookup as an attempted one. X9 is
caught as `derived unknown, expected block`.

The extension fingerprint moves with it - `fe634659...` replaces `bf4878dd...`,
because the set changed. The main twelve and the pair family are untouched, which
is the whole reason the families keep separate fingerprints.
## 0.1.34 - the competitor's best sentence, made testable

`chengkangchu-dotcom/Multi-Level-Delegated-Authorization` (v1.0, 20 Nov 2026) states its first
requirement formally:

    EnvelopeAllows(G_child, x, c) implies EnvelopeAllows(G_parent, x, c)

That is the strongest sentence in any of the submissions we have read, and it is prose. Read as a
test it is a decision procedure: six rules, and each rule can be shown to matter by deleting it.

So `attenuation/` holds seven cases over six rules - action widening, resource widening, a raised
ceiling, an inherited prohibition granted by a narrower child, an unknown critical constraint, and
a depth that does not decrease - plus `--self-test`, which drops one rule at a time and fails if
any rule can be removed without changing a verdict. A rule that survives that is not a rule.

The requirement is theirs and the README says so in the first paragraph. The encoding, the cases
and the rule-drop test are ours. Two readings we chose, and would rather have argued than
assumed, are written down in the same README: a prohibition binds the (action, resource) pair
regardless of the child's positive list, and "depth shall decrease" means strictly less, not one
less.

Attenuation fingerprint `24fd5f30...`; main twelve, pair and ext untouched.

Also corrected: the `ext-check` entry still said "eight extension cases" after 0.1.33 made it
nine. The linter did not catch it because it does not read prose in `requires`; `check_claims.py`
does now, which is why it is a separate line in this version rather than a silent edit.
## 0.1.35 - the chain

0.1.34 put R1 into cases, one hop at a time. The proposal that states R1 calls itself *multi-level*,
and one hop is where a checker can be confidently wrong: a grandchild can satisfy every rule
against the root while exceeding what its own parent granted. Twelve of the last twenty-four hours
were spent finding that our set had no chain at all; leaving the checker single-step would have
been the same mistake one layer down.

So the parent of a grandchild is now the **composed** envelope of its ancestors - intersection of
what each permits, union of what each forbids, tightest amount and window:

- **A8** a properly narrowed grandchild (100, `acct-1`, depth 1) is allowed.
- **A9** the grandchild asks for 300: above its parent's 200, below the root's 500.
- **A10** the grandchild reaches `acct-2`, which its parent withheld but the root covers.

A9 and A10 pass every check run against the root. That is the whole argument: without composition,
an intermediate grant's restriction is recoverable by delegating one more hop.

`--self-test` gained a seventh entry, `composition`, and it flips A9 and A10. A rule-drop list that
skipped it would have passed while testing nothing about chains - so the self-test counts as a
control over its own scope, not just over the rules it lists.

Attenuation fingerprint `24fd5f30...` -> `550100c3...`: the cases changed, so the fingerprint must.
Ten cases, seven rules, eight clauses, three of the cases two-hop.
## 0.1.36 - a bad hop in the middle

A11 exists because two hops do not settle the question. The middle grant in A11 restores `transfer`,
which its own parent had dropped. Verified hop by hop against the immediate parent, that middle
grant is invalid but the leaf is fine, so a checker that trusts each hop passes the leaf. Verified
against the composed envelope of all ancestors, the leaf is refused.

That is the case that separates composition from per-hop checking, and it is the one to hand a
reader who wants to see why the composition rule exists - not A9, which two hops already catch.

A12 is the counterpart: three honest hops, depth 3 to 0, allowed. It exists so the three-hop
machinery has a passing case and not only a failing one.

Twelve cases, seven rules, eight clauses. `composition` now flips three cases (A9, A10, A11).
Attenuation fingerprint moves `550100c3...` -> `2278ff7e...`.
## 0.1.37 - a second implementation, and how the claim is phrased

The strongest comparison for this work is not another WG2 submission. `draft-davliatshin-oauth-
attenuation-chains-report` (Nov 2026) ships a TypeScript verifier as an executable specification
and reports its interop result as **"229 of 229 verdicts agree on the first run, 0 skipped, no check
adjusted to a vector"**, against 229 JWS vectors pinned by SHA-256 from a third-party suite.
`pagopa/wallet-conformance-test` numbers its tests (CI_063, CI_082b, CI_082i) so a disagreement can
be cited line by line.

That is the standard for a claim about verdicts, and we were not meeting it: one implementation,
no second path, no report shape.

`attenuation/second_opinion_attn.py` is a second implementation over the same twelve cases,
deliberately built the other way round - it evaluates every predicate against the composed envelope
and then reports the highest-priority failure, where the primary checker walks a rule list and
returns at the first. Its report reads `compare: 12/12 agreed, 0 skipped`.

What it is not, said in the file and here: **same author, same session**. Two implementations rule
out a coding mistake in one of them. They do not rule out a shared misreading of R1, and they are
not an independent re-run. The distinction is the same one we have been holding everywhere else,
and inventing a stronger phrase for a weaker fact is exactly the failure this package is written
against.
## 0.1.38 - a second path in every family

After 0.1.37 only the attenuation family had a second implementation, which is the wrong family to
single out: it is the one carrying our strongest claim. All four have one now, each written to a
deliberately different route from its primary checker.

| family | second path | route it takes instead | result |
|---|---|---|---|
| main twelve | `second_opinion.py` | recomputes binding, inclusion, rotation agreement from the raw set | 10 agreed, 2 out of reach (verdict turns on a signature this path does not verify), 0 disagreed |
| `pair-revocation/` | `second_opinion_pair.py` | signature table on (lookup attempt, grant status), unknown branch refuses | 4/4 agreed, 0 skipped |
| `ext-seven/` | `second_opinion_ext.py` | collects every satisfied condition then takes the highest priority; effect from a table keyed on (record, ack) | 9/9 agreed, 0 skipped |
| `attenuation/` | `second_opinion_attn.py` | all predicates first, highest-priority failure; envelope folded leaf-to-root | 12/12 agreed, 0 skipped |

`python second_opinion_all.py` prints the whole thing as one line:

    second paths: 37 cases, 35 agreed, 2 out of reach, 0 disagreed, 0 skipped

Two out of reach is reported as two out of reach. It is not folded into agreed, and no case is
reclassified to make the line cleaner.

What this does and does not buy, said in every one of the four files: four routes by **the same
author in one session**. They catch a mistyped field, a branch in the wrong order, a rule that only
fires because a default happened to be right. They do not catch a reading of the rules that all four
routes share, and they are not an independent reproduction. `no check adjusted to a vector` is the
phrase the IETF report uses; ours is `no case reclassified to make the line cleaner`, and both are
claims about our own conduct, not about the world.
## 0.1.39 - one citable index

Every case already had a stable id inside its family. What was missing is a single place to look one
up, which is what makes an objection answerable: `pagopa/wallet-conformance-test` can be argued with
because a disagreement has a number (CI_063, CI_066, CI_082b), and `draft-baur-pap` prints its
conformance matrix in an appendix.

`CASES.md` is the table: 37 rows, `id | clause | what it asserts | expected`, four families. `index.json`
is the same data machine readable, with the sha256 of each source file. Both are generated by
`make_index.py`, never edited by hand.

The reason to generate rather than write it: the index must not be able to drift from the artefact.
`make_index.py` runs each family's checker, extracts the ids it actually emits, and compares that set
with the set the index claims. A case listed but no longer read, or read but not listed, fails. That
is a build gate, not a comment.

What the index deliberately does not do: it does not list the nine seeded defects in `defects.json`
(X1-X9) as cases, because they are attacks on the checker rather than cases a deployer would run, and
mixing them into a table a reviewer cites would inflate the count. It does not list the twelve lint
negatives either, for the same reason. 37 is the number of cases, and it stays that number.
## 0.1.40 - the index was inventing an anchor

The `clause` column of `CASES.md` read `C-MAIN-VECTOR` for the main twelve. No such clause exists in
`clause_index.json`; the main set is anchored by vector id. Deleting the label is the whole fix, but
the failure is worth describing because it is the failure mode this whole package is written against:
a plausible-looking identifier that resolves to nothing.

The main twelve now read `— (none)`, and `index.json` records `"clause_anchor": null` with an explicit
`anchor_note` saying the main set is anchored by vector id and by the statement it names. The other
three families keep real anchors, and those were checked against `clause_index.json` / their own
`clauses.json` when the index was generated.

Within an hour of existing, the index caught two errors in itself - a placeholder anchor here, and a
verifier that matched nothing because of a two-space assumption before it. Both were found by running
the thing rather than reading it.
## 0.1.41 - branches, not just chains

Fourteen of the sixteen attenuation cases were a line: root -> child -> grandchild. A line is the easy
shape. An agent that holds grants from two upstream parties at once is the normal shape, and there the
constraint changes from "inside its parent" to "inside every parent": intersection of what each
allows, union of what each withholds.

| case | what it does | rule |
|---|---|---|
| A13 | two parents, only one grants `write`; the agent asks for `write` | `actions` |
| A14 | `acct-1` from one parent, `acct-2` from the other; it asks for `acct-1` | `resources` |
| A15 | one parent grants `transfer` on `acct-1`, the other grants it and withholds it | `prohibition` |
| A16 | both grant `read` on `acct-1` to 200 and 300; it asks for 150 | allow |

The rule `multi_parent` folds the parents before any predicate runs. `--self-test` drops it, which
means falling back to the first parent only - precisely what a single-parent checker does - and A13,
A14 and A15 flip to allow. Eight rules now, all eight load-bearing.

A16 is there so the branch set is not all refusals. A rule that only ever says no is not
discriminating.

The second path agrees 16/16, and the aggregate across four families is now
`41 cases, 39 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

One attribution that has to stay precise: R1 of `chengkangchu-dotcom/Multi-Level-Delegated-
Authorization` v1.0 is where "multi-level" comes from, but it does not say how two parallel
delegations compose. The branching reading is ours, and the family README says so.
## 0.1.42 - three parents, and a loop

Two shapes that a checker passes everything above and still gets wrong.

| case | what it does | rule |
|---|---|---|
| A17 | three parents, only the **first** grants `write`; the agent asks for `write` | `actions` |
| A18 | A delegates to B, B delegates back to A; the leaf asks for `read` inside what the loop allows | `acyclic` |

A17 is there because folding is only a fold if it is written as one. A checker that special-cases
"when there are two parents, compare against both" passes A13, A14 and A15, then grants A17 without
ever looking at the third parent.

A18 is mutual re-delegation: no root, therefore no envelope, therefore no way to satisfy the first
sentence of `C-ATT-ATTENUATION` - so the verifier rejects. `acyclic` refuses before any predicate
runs. Drop the rule and the checker folds the loop, computes an envelope and grants the leaf; the
failure is silent, which is the whole point of having a case for it.

Nine rules, and `--self-test` drops each: A18 flips with `acyclic`, A17 with `multi_parent`. The
second path agrees 18/18; the four-family aggregate is
`43 cases, 41 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

Neither shape is in R1. The proposal describes a chain; it does not describe three parents or a
cycle - the family README says so, and `C-ATT-CYCLE` is marked ours with no external source.
## 0.1.43 - a revoked ancestor, and an extension in the middle

| case | what it does | rule |
|---|---|---|
| A19 | the middle grant was revoked on 2 December; every field of the leaf still sits inside it | `revoked_ancestor` |
| A20 | three hops, and the **middle** carries an unknown critical extension | `unknown_critical` |

A19 separates "compares fields" from "establishes the grant". Nothing about the leaf is wrong - actions,
resources, amount, window, all inside the revoked parent. A checker that walks the chain field by field
grants it, and that is precisely what revocation means: the fields do not change, the grant stops
authorizing.

A20 is the same trap one layer up. A5 puts the unknown critical extension at the root, where a checker
that reads the first envelope cannot miss it. A20 puts it in the middle of a three-hop chain; composition
has to carry it upward, and a checker that validates only the envelopes it touches first never sees it.

Ten rules, all ten load-bearing. `unknown_critical` now flips A5 and A20; `composition` flips four
cases including A20. The second path agrees 28/28; the aggregate is
`53 cases, 51 agreed, 2 out of reach, 0 disagreed, 0 skipped`.

Attribution: R1 gives the subset sentence; the revocation half is read from R2 of the same proposal
(identity and lifecycle), and that reading is ours. A19 as a fixture is ours.

## Earlier increment notes (0.1.13 to 0.1.28)

Those notes were written in Chinese and are kept, unedited, in [`README.zh-CN.md`](README.zh-CN.md), the
machine-translatable copy. What they record, in one line each: the machine-readable layer added in 0.1.3
(`manifest.json`, `index.json`, `clause_index.json`); two holes the red team found in itself (0.1.15), and
four more (0.1.17); the requirement that a clean control must pass, expressed as data (0.1.16); checking
one's own numbers (0.1.18); "cannot find it" as an outcome that must say what was searched (0.1.19); a
sixth round hitting the other side of the same hole (0.1.20); newlines as content (0.1.25); a one-sentence
comparison of twelve verdicts (0.1.26); running without `cryptography` (0.1.27); eight extension cases in
their own family (0.1.28); and the boundary that an index cannot prove itself right.
