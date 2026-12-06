# ext-seven: seven new cases (the 0.1.x extension set)

This family answers the seven gaps listed in item 1 of Muse ticket `_335`. It **does not touch the original
twelve verdicts**: that set keeps its own fingerprint, this family has its own, and each is compared in one
sentence.

```
python check_ext.py              # derive, compare and print the six buckets for all cases
python check_ext.py --self-test  # eight seeded defects, each must be caught
python check_ext.py --fingerprint
```

## Why an "extension set" and not "nineteen cases"

The original twelve carry one property: **a batch of verdicts can be compared in a single sentence**
(`66ceafe5...`). Rewriting twelve cases as nineteen breaks that property - every reviewer's copy of the old
fingerprint becomes void at once, and the new one cannot talk to the old. So this family is a separate set:
the old set does not move, the new one proves itself. Whether D5's text merges them is the editor's call, not
the package's.

## The cases

| case | decision | effect | effect ground | clause |
|---|---|---|---|---|
| E1 context change (amount 880 -> 980) | escalate | none | receiver_record | C-EXT-CONTEXT |
| E2 release target differs from the approved target | block | none | receiver_record | C-EXT-TARGET |
| E3 ack received, no effect record | permit | unknown | ack_only | C-EXT-ACK |
| E4 no ack, no record | permit | unknown | nothing | C-EXT-EFFECT |
| E5 authoritative read 900 s old, limit 300 s | escalate | none | receiver_record | C-EXT-STALE |
| E6 revoked before the commit point | block | none | receiver_record | C-EXT-WITHDRAW |
| E7 the two logs disagree at the commit point | escalate | none | receiver_record | C-EXT-CROSSLOG |
| E8 effect happened, no durable decision record | **remediate** | applied | receiver_record | C-EXT-REMEDIATE |

Six buckets: `block 2, escalate 3, permit 2, remediate 1` (indeterminate 0, stated absence 0). Verdict
fingerprint: `bf4878dda6c486622b00799f2d72b4b608428fbe7c08be8e152925b11dac1098`.

## Why E8 is remediate, and where the boundary is written

Muse said remediate stays a registered gap until the boundary is written down for a conditional case. E8 is
that boundary, drawn narrow enough to quote:

1. the effect **did happen**, and the ground is the receiver's authoritative record (`observed=applied`, with
   a `record_id`);
2. there is **no ack** (`ack.received=false`) - the thing was done, the receipt was not;
3. the authoritative read is clean (live, not stale, target and context agree).

All three must hold for remediate; drop one and it falls back to block / escalate / unknown / permit. The rule
lives in the last five lines of `derive()`, and the negative conditions are written here rather than hidden in
code.

## Effect and decision are recorded separately

Every case gives `decision` and, separately, `effect` plus `effect_basis`; neither stands in for the other:

- E3 and E4 both decide `permit`, but on different effect grounds (`ack_only` and `nothing`) - an ack says the
  request arrived, not what came of it;
- E2 decides `block` while the effect is `none` (there is an authoritative record) - being stopped is not the
  same as not having happened;
- E8 decides `remediate` with effect `applied`.

## Cross-log consistency

E7 is the cross-log instance; the defect is `X4_cross_log_ignored` in `defects.json`. The rule: when two logs
of the same authority say different things at the commit point, the state is undetermined - escalate and
record the disagreement, do not pick one to believe.

## Anchors

Each case carries two anchors: a local clause id (`C-EXT-*`) and the nearest published clause (`index_anchor`,
e.g. `R-7.4.2`). Every `index_anchor` is marked `proposed-unverified`: those clause texts are not in the local
corpus, so the pointer is a **hypothesis to be checked**, not a citation. The point is to spread the anchor out
of 7.5.2 alone (the cases land on 7.2.3 / 7.3.4 / 7.4.2 / 7.4.3 / 7.4.4 / 7.5.1 / 7.5.3 / 7.6.1) without
pretending to know texts nobody here has read.

## What this does not establish

- The eight inputs were written from failure modes raised in WG2 discussion, not captured from a live system.
  They show that verdicts can be derived from observations; they do not show that real systems fail this way.
- The boundary for `remediate` is this family's own, not yet confirmed by WG2.
- `self-test` is self-attack, not independent review: a checker and defects by the same author show that it
  fails as designed, not that anyone else would judge the same way.

## E9 - the lookup that was never attempted

Added after WG2 issue #13 (Lars Kroehl, MolTrust) separated two situations this set had collapsed into one: a
status lookup that was **never attempted**, and one that was **attempted with nothing back**. Their owners
differ - a missing deployment step versus the status service or the path to it - and
draft-kroehl-agentic-trust-aae-03 section 5.2 requires the first to fail closed "rather than reporting a check
it did not perform".

The twelve main vectors record 10 `attempted with result`, 2 `attempted without result` and **0 never
attempted**. The third case was absent, which is why it is here rather than in a note: an absence that is only
described tends to stay absent.

- E9 derives `block`, effect `none` from the receiver's record, clause `C-EXT-LOOKUP`.
- X9 records the same case as if the lookup had been attempted and come back empty. It is caught as
  `derived unknown, expected block` - which is exactly the collapse #13 names.

The family is still called `ext-seven` after its first release; it holds nine cases.
