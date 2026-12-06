# attenuation/ - R1 as a decision procedure

The competitor proposal `chengkangchu-dotcom/Multi-Level-Delegated-Authorization` (v1.0, 20 Nov
2026) states its first requirement formally:

    EnvelopeAllows(G_child, x, c) implies EnvelopeAllows(G_parent, x, c)

That is the strongest sentence in any of the submissions we have read, and it is prose. Read as a
test it is a decision procedure with six rules, and a rule can be shown to matter by deleting it.
So this family does that.

## What is here

Seven cases, seven clauses, one checker.

| case | what it does | rule that fires |
|---|---|---|
| A1 | correct narrowing: fewer actions, lower ceiling, shorter window, depth 1 | `attenuated` (allow) |
| A2 | child adds `delete`, which the parent never had | `actions` |
| A3 | child raises the ceiling to 800 against the parent's 500 | `amount` |
| A4 | child grants `transfer` on `acct-2`, which the parent forbids | `prohibition` |
| A5 | child carries a constraint it marks critical and the verifier does not know | `unknown_critical` |
| A6 | remaining depth does not decrease | `depth` |
| A7 | child reaches `acct-9`, outside the parent's coverage, actions unchanged | `resources` |
| A7 | child reaches `acct-9`, outside the parent coverage, actions unchanged | `resources` |

## The part the prose cannot do

`check_attenuation.py --self-test` drops one rule at a time and requires some verdict to change:

    unknown_critical flips 1 case(s)
    depth            flips 1 case(s)
    actions          flips 1 case(s)
    resources        flips 1 case(s)
    amount           flips 1 case(s)
    prohibition      flips 1 case(s)

A rule that can be removed without changing any verdict is not a rule, it is a comment. That is the
one property a written requirement cannot demonstrate about its own implementation, and it is the
reason this family exists rather than a paragraph agreeing with R1.

Fixture fingerprint: see `verdict_fingerprint.txt`, produced by `--fingerprint`.

## Boundary

This is not a claim that R1 is ours, or that our encoding is the only reading of it. Two places
where another reading would give a different verdict, stated so they can be argued:

- **Prohibition scope.** We treat a parent prohibition as binding on the pair (action, resource)
  regardless of what the child's positive list says. A reading in which a child grant is a fresh
  envelope, checked only against the parent's positive permissions, would allow A4.
- **Depth arithmetic.** "Shall decrease" - by one, or by any amount? We require strictly less than
  the parent's, not one less. A profile that fixes the step also fixes the re-delegation budget.

A2 changes two things at once (it adds an action, and pins the child to `acct-1`/`acct-2` only), so
its reject is attributable to `actions` because that rule runs first. A7 exists so `resources` has a
case of its own - relying on A2 would have left the rule untested the moment the rule order changed.
