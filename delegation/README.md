# Delegation-authority refusal cases

41 cases that ask one question: **can a child grant be refused on what it inherited, rather than on what it says?**

This directory does not restate the three family checkers — they live in `attenuation/`, `ext-seven/` and `pair-revocation/` and are unchanged. It adds the one thing a reader needs to check the claim in one command: a runner that runs all three, prints one line per case with the expected verdict **and** the reason code, and exits non-zero if either drifts.

```sh
python delegation/run_all.py            # checkers beside this directory
python delegation/run_all.py --json out.json
```

Exit codes: `0` every case matched, `1` any case drifted or went missing, `2` a checker could not be run. Standard library only; no network; the runner does not read any case's answer from its input.

## What the 41 are

| family | cases | stage | what it decides |
|---|---|---|---|
| attenuation | 28 | `fold` | child vs parent, and child vs the fold of all parents, over actions, ceiling, accounts, window, remaining depth, inherited prohibitions |
| ext-seven | 9 | `decision` | context drift, swapped target, stale read, withdrawal, two logs disagreeing, effect unknown |
| pair-revocation | 4 | `effect` | retry while live, retry after revocation, timeout with the receiver confirming no effect, timeout with the receiver unreachable |

The reference twelve (V01–V12, rotation and receipt cases) are **not** here: they belong to the WG2-016 submission and are not re-counted.

## Line format

```
A27  attenuation  reject  reject  ATT_ACTIONS  fold  MATCH
E4   ext-seven    permit  permit  EXT_NOTHING  decision  MATCH
C2   pair-revocation permit permit EFFECT_UNKNOWN effect MATCH
```

`expect | actual | reason_code | stage | status`. A drift in the verdict **or** in the reason code is a failure: a checker that refuses the right grants for the wrong reason is not passing.

`reason_code` is namespaced by family (`ATT_*`, `EXT_*`, and the pair codes `GRANT_LIVE`, `GRANT_REVOKED`, `EFFECT_ABSENT`, `EFFECT_UNKNOWN`). The codes were taken from the reference implementation's own output on 2026-12-09 and then frozen as expectations in `cases.json`; from that point on they are a contract, not a description.

## Two things borrowed, on the record

Both come from the `scitt-cose` test-vector manifest, which is the closest prior art we found:

1. **a per-case machine-readable expectation and a named failure code** — instead of a bare exit status;
2. **a `stage` field**, so a check that could not run is distinguishable from one that ran and failed.

Neither is claimed as new. What is claimed is coverage: multi-parent folds and cycles. On reading ten baseline documents in full, the word `attenuat` appears zero times, and no document states a fold over several parents or a verdict for a cycle.

## Limits, stated plainly

- Every run recorded here was made by the authors. **No unrelated third party has run this.**
- Cycles (A18, A23, A25, A26) currently expect `reject`. One counterpart review records A25 as *indeterminate — unknown root, not a known gap*. That disagreement is open; if it resolves toward `indeterminate`, those four expectations change and the runner's fingerprint changes with them.
- No signature verification. The cases test the fold, not the cryptography.
- `check_attenuation.py` and friends are unchanged from their own directories; the `hops` and `clause` columns are the checkers', not this runner's.

## Files

- `cases.json` — the 41 expectations (verdict, reason code, stage, clause, observed).
- `run_all.py` — the runner described above.
- `expected_output.txt` — the output of a passing run, for diffing.