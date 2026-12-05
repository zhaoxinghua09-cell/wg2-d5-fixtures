# Paired fixture: authority at retry, not at approval

A four-case fixture for the question raised in `fg-tida-wg2/wg2-ibea-charter#2`: the same queued action, retried with a live grant and after revocation, plus a companion pair where the agent times out and only the receiving system's record differs.

Version 0.1.0. Standard library only, Python 3.8+.

## What is unusual here

**The cases do not state the decision they should produce.** `cases.json` holds observations: what was read at retry, what the lookup returned, what effect was observed. `check_pair.py` derives a decision and an effect from those observations, then compares against `expectations.json`, which is a separate file. There is no answer inside the input for a checker to echo.

That property is tested rather than asserted. `--self-test` seeds six defects and requires each to be caught, and the unmodified set must pass:

```
python check_pair.py              # 4/4 derived and matched, exit 0
python check_pair.py --self-test  # caught 6/6, clean control PASS
```

The six: a permit with no lookup attempted; a lookup note without a timestamp; an `unknown` claiming no effect; a pair that differs in a second place; an anchor the clause file does not declare; and — the one that matters for this folder — a case that carries an expected answer pasted into it.

## The two pairs

| Pair | Differs in | Holds fixed |
|---|---|---|
| `P-REVOCATION` (R1, R2) | the state read at retry | action, queue entry, grant identity, approval, retry attempt, receiver's record |
| `P-EFFECT` (C1, C2) | the receiving system's record | action, queue entry, authority, the agent-side timeout |

`read_at` and the lookup `note` are declared volatile: they move with each run, are excluded from the comparison, and are reported separately, so a reader can tell whether a difference is the variable under test or the clock.

## Derivation rules, written down

- no lookup result at retry → `unknown`, whatever the grant says
- lookup result, grant `live` → `permit`
- lookup result, grant `revoked` → `block`
- effect `observed_none` requires the receiving system's authoritative record and its identifier
- anything else about the effect → `unknown`, reported with the step it arose at

## What this is not

- Not a conformance test: the policy profile (`wg2-draft-policy-0`) is a placeholder and no schema in this folder is proposed for adoption.
- Not externally validated: no unrelated third party has run it.
- Not a replacement for `#3`'s worked-example set: that one is a stable-reproduction corpus; this one is a derivation corpus. They answer different questions and D5 is better with both.

## Anchors

Four anchors in `clauses.json`, each marked *proposed, not confirmed by the group*: authority checked when the action can take effect; the three-way lookup distinction; no-effect claims resting on the receiver's record; unknown reported with the step it arose at.

## Files

```
cases.json        observations, pairs, shared artefacts
expectations.json evaluator-side expectations and the derivation statement
clauses.json      the four anchors
check_pair.py     derivation, invariants I1–I7, six-defect self-test
manifest.json     SHA-256 of every file above
```