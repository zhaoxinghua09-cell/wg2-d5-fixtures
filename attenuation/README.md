# attenuation/ - R1 as a decision procedure, one hop and a chain

The competitor proposal `chengkangchu-dotcom/Multi-Level-Delegated-Authorization` (v1.0, 20 Nov
2026) states its first requirement formally:

    EnvelopeAllows(G_child, x, c) implies EnvelopeAllows(G_parent, x, c)

That is the strongest sentence in any of the submissions we have read, and it is prose. Read as a
test it is a decision procedure with six rules, and a rule can be shown to matter by deleting it.
Its title says *multi-level*, so the chain is tested too - a one-hop checker can be wrong precisely
where a grandchild satisfies every rule against the root while exceeding what its own parent granted.

## One hop

| case | what it does | rule that fires |
|---|---|---|
| A1 | correct narrowing: fewer actions, lower ceiling, shorter window, lower depth | `attenuated` (allow) |
| A2 | child adds `delete`, which the parent never had | `actions` |
| A3 | child raises the ceiling to 800 against the parent's 500 | `amount` |
| A4 | child grants `transfer` on `acct-2`, which the parent forbids | `prohibition` |
| A5 | child carries a constraint it marks critical and the verifier does not know | `unknown_critical` |
| A6 | remaining depth does not decrease | `depth` |
| A7 | child reaches `acct-9`, outside the parent's coverage | `resources` |

## Two hops

The parent of a grandchild is the **composed** envelope of its ancestors - intersection of what each
permits, union of what each forbids, tightest amount and window - not the root.

| case | what it does | rule that fires |
|---|---|---|
| A8 | a properly narrowed grandchild (100, `acct-1`, depth 1) is allowed | `attenuated` |
| A9 | grandchild asks for 300: above its parent's 200, below the root's 500 | `amount` |
| A10 | grandchild reaches `acct-2`, which its parent withheld but the root covers | `resources` |

A9 and A10 pass every check run against the root. That is the whole argument for composing: without
it, an intermediate grant's restriction is recoverable by delegating one more hop.

## The part the prose cannot do

`--self-test` drops one rule at a time and requires a verdict to change:

    unknown_critical flips 1 case(s)
    depth            flips 1 case(s)
    actions          flips 1 case(s)
    resources        flips 2 case(s)   (A7, A10)
    amount           flips 2 case(s)   (A3, A9)
    prohibition      flips 1 case(s)
    composition      flips 2 case(s)   (A9, A10)

A rule that can be removed without changing any verdict is not a rule, it is a comment. The last
line is the one that matters for a *multi-level* claim: if ignoring the chain changed nothing, the
chained cases would not be testing the chain.

Fixture fingerprint: `verdict_fingerprint.txt`, produced by `--fingerprint`. It moved from
`24fd5f30...` to a new value when the chain was added - the cases changed, so the fingerprint must.

## Boundary

Not a claim that R1 is ours, or that our encoding is the only reading. Three places where another
reading gives a different verdict, written down so they can be argued:

- **Prohibition scope.** We treat a parent prohibition as binding on the (action, resource) pair
  regardless of the child's positive list. A reading in which a child grant is a fresh envelope,
  checked only against the parent's positive permissions, would allow A4.
- **Depth arithmetic.** "Shall decrease" - by one, or by any amount? We require strictly less than
  the parent's. A profile that fixes the step also fixes the re-delegation budget.
- **Composition as intersection.** A9 and A10 assume the strictest ancestor wins. A reading that
  compares each hop only to its immediate parent gives the same answer for these cases but differs
  on other shapes, e.g. a middle grant that is wider than the root in one field and narrower in
  another.

## Three hops, and a bad middle

Two hops show the composition is consulted. Three show something the case list above cannot: an
**invalid intermediate grant** cannot launder authority by delegating again.

| case | what it does | rule that fires |
|---|---|---|
| A11 | the middle restores `transfer`, which its own parent dropped; the grandchild asks for exactly that | `actions` |
| A12 | three honest hops, each narrowing, depth 3 -> 0 | `attenuated` (allow) |

A11 is the case that separates composition from per-hop checking. Verified hop by hop against the
immediate parent, the middle grant is invalid but the leaf is fine - so a checker that trusts each
hop passes the leaf. Composed against all ancestors, the leaf is refused. If a reader wants one case
to demonstrate why the composition rule exists, it is this one, not A9.

## Branches: two delegations, one agent

Everything above is a line. Delegation in practice is not a line: an agent routinely holds grants
from two upstream parties at once, and then the question is no longer "is this within its parent" but
"is this within *every* parent". The answer is the intersection of what each allows and the union of
what each withholds. A checker that folds chains perfectly can still be wrong here, and wrong
silently, because it is the last delegation it was shown that it happens to compare against.

| case | what it does | rule that fires |
|---|---|---|
| A13 | two parents reach the agent, only one grants `write`; it asks for `write` | `actions` |
| A14 | `acct-1` from one parent, `acct-2` from the other; it asks for `acct-1` | `resources` |
| A15 | one parent grants `transfer` on `acct-1`, the other grants it while withholding it | `prohibition` |
| A16 | both parents grant `read` on `acct-1` up to 200 / 300; it asks for 150 | `attenuated` (allow) |

A16 exists so the branch set is not four refusals: a rule that only ever says no is not discriminating,
it is a default.

The self-test drops `multi_parent` - falling back to the first parent only, which is what a
single-parent checker does - and A13, A14, A15 flip to allow. That is the whole argument for the rule
in one line: without it, three cases that should be refused are granted.

Credit, again in the first paragraph and here: "multi-level" comes from R1 of
`chengkangchu-dotcom/Multi-Level-Delegated-Authorization` v1.0. The branching reading, the rule
ordering, and the encoding are ours; the proposal does not say how two parallel delegations compose,
and we should not pretend it does.

## Three parents, and a loop

Two more shapes, both of which a checker can pass the cases above and still get wrong.

| case | what it does | rule that fires |
|---|---|---|
| A17 | three parents, only the **first** one grants `write`; the agent asks for `write` | `actions` |
| A18 | A delegates to B, B delegates back to A; the leaf asks for `read` inside what the loop allows | `acyclic` |

A17 exists because folding is only a fold if it is written as one. A checker that special-cases "when
there are two parents, compare against both" passes A13, A14, A15 and grants A17 - the third parent
is simply never looked at.

A18 is the shape nobody writes a case for: mutual re-delegation. There is no root, so there is no
envelope, so `C-ATT-ATTENUATION`'s first sentence ("a verifier that cannot establish the subset
relationship rejects") applies and cannot be satisfied. The rule `acyclic` refuses before any
predicate runs. Drop it and the checker folds the loop, computes an envelope, and grants the leaf -
which is the failure, and it is silent.

Nine rules now. The self-test drops each one; A17 flips with `multi_parent`, A18 flips with `acyclic`.

## A revoked ancestor, and an extension in the middle

| case | what it does | rule that fires |
|---|---|---|
| A19 | the middle grant was revoked on 2 December; every field of the leaf still sits inside it | `revoked_ancestor` |
| A20 | a three-hop chain where the **middle** carries an unknown critical extension | `unknown_critical` |

A19 is the case that separates "compares fields" from "establishes the grant". Nothing about the leaf
is wrong: actions, resources, amount and window are all inside the revoked parent's. A checker that
walks the chain and compares field by field grants it - and that is what revocation means, the fields
do not change, the grant stops authorizing.

A20 is the same idea one layer up: A5 puts the unknown critical extension at the root, where a checker
that reads the first envelope cannot miss it. A20 puts it in the middle. Composition must carry it
upward; a checker that validates only the envelopes it happens to touch first never sees it.

Ten rules. `revoked_ancestor` is load-bearing on A19 alone; `unknown_critical` now flips A5 and A20.

Attribution: R1 gives the subset sentence, and the revocation half is read from R2 (identity and
lifecycle) of the same proposal - our reading, not a quoted requirement. A19 as a fixture is ours.

## A parent that is itself a branch

| case | what it does | rule that fires |
|---|---|---|
| A21 | the parent is a branch: it states `write` for itself, but its own two parents fold to read/transfer | `actions` |

A21 is the one shape the family did not have. The leaf asks for `write`; the branch node's stated action
list contains `write`; both of its parents do not. What the branch node holds is the intersection of the two
paths that reach it, so `write` is not in its authority, and the leaf's request is outside it.

The trap is measurable, not asserted: run the 0.1.45 checker on this case and it answers
`allow / attenuated`, because it stops at the first layer and reads the branch node's own claim as if it
were its authority. The 0.1.46 checker recurses and answers `reject / actions`. Same file, one case,
opposite answer.

Both code paths had to change, not just one. `envelope_of()` now resolves a parent recursively;
`second_opinion_attn.py` walks the whole ancestor set and its cycle detection is a repeated `grant_id`
along one path. If only one had been changed, the two paths would have disagreed, which is what the
`--compare` line is for. After the change: 21/21 agreed, 0 skipped.

The structure checker gained two things: nested nodes must be as well formed as top-level ones, and the
package now fails if no nested-branch case exists - the same assertion style already used for branching,
chained and cyclic cases.

What this still does not cover: more than one nested level, more than one cycle, and a cycle that runs
*through* a branch. Those remain listed as gaps rather than claimed.

## Four parents, and a loop through a branch

| case | what it does | rule that fires |
|---|---|---|
| A22 | four parents reach the leaf; the fold of all four is read-only, the **first** one alone says `write` | `actions` |
| A23 | P1's parent is P2 and P2's parent is P1: there is no root, and every field of the leaf fits inside both | `acyclic` |

A22 is the multi-parent bound the family admitted but never tested past three. It is aimed at the same
shortcut as A21 from the other side: A21 punishes stopping at the first layer, A22 punishes stopping at
the first parent. Drop `multi_parent` and the checker reads parent one alone and grants the leaf.

A23 is a loop that closes through a branch rather than through the flat `cycle` key. No root exists, so
the envelope is undefined - not narrow, undefined. A field-by-field checker sees every leaf field inside
every node it touches, and grants. The recursion added for A21 finds it because the same `grant_id`
reappears along one path; the flat `cycle` key never sees it.

Both code paths agree: 23/23. The self-test now shows `acyclic` flipping A18 and A23, `multi_parent`
flipping five cases including A22. Ten rules, all load-bearing.

What is still not covered: more than one nested level, a loop that passes through more than one branch,
and more than four parents.

## Deeper nesting, two loops, and a longer loop

| case | what it does | rule that fires |
|---|---|---|
| A24 | two levels: the leaf's parent is a branch whose own parent is a branch; every node on the way says `write` | `actions` |
| A25 | two disjoint loops reach the same leaf; resolving one is not enough | `acyclic` |
| A26 | the loop is three branches long: P1 → P2 → P3 → P1 | `acyclic` |

A24 is the depth question. One level of recursion answers "is the parent a branch"; two levels answer "is the
parent of the parent a branch". Both have to be resolved before the envelope means anything, and the leaf's
`write` sits in the stated list of every node on the path while being in neither root's intersection.

A25 is the breadth question. Two loops, separate from each other, both reach the leaf. A checker that walks
one path, resolves it and stops reports a clean envelope and grants; the second loop is still there.

A26 is the length question. With three branches, comparing adjacent nodes pairwise finds nothing wrong -
each pair looks consistent - and only carrying the set of grant ids along the path closes the loop.

All three were found by asking the same question of the previous version: what does the checker do when the
shape gets one step bigger than the case I already have? The structure checker now refuses the package if it
lacks a case at two levels, a case with two loops, and a loop longer than two branches.

What is still not covered: more than five parents, a loop that returns to a node that is not a branch, and
cross-links between two branches that are not loops.

## Five parents, and a diamond that must not be read as a loop

| case | what it does | rule that fires |
|---|---|---|
| A27 | five parents reach the leaf; the fold of all five is read-only, the **first** alone says `write` | `actions` |
| A28 | two branches share one ancestor; the leaf sits inside the fold and nothing loops | `allow` |

A27 settles a word we had used loosely: four was not a bound, it was the largest case we had. Five behaves
the same way, and dropping `multi_parent` grants the leaf by reading parent one alone.

A28 is the first case in this family whose expected answer is **allow** for a structural reason. Two paths
meet at one shared ancestor. No path returns to a node it already contains, so this is a diamond, not a
cycle; a checker that flags a repeated `grant_id` without asking whether the repeat sits on the *same path*
rejects a legal delegation here. That is a false positive, and the mirror image of A21's false negative: one
reads too little, the other reads too much.
