# Changelog

The charter (`wg2-ibea-charter` section 9) requires: **Fixtures will be versioned, and changes to expected
outcomes will be listed in a changelog.** This file is that sentence made executable. Before 0.1.45 no
release listed which case's expected outcome had ever changed - version history lived in the README's
narrative and readers had to infer it from the story.

## Two rules

1. **Adding a case is not a change of verdict.** A new case leaves every existing expectation untouched and
   is recorded as `+case`.
2. **Changing an existing expected outcome gets its own line**: old value, new value, ground, version in
   force. The "expected-outcome changes" section below is empty right now, not unfilled.

## How it was measured

Not from memory: every retained archive was unpacked, each family's `cases.json` read, each case's `expect`
taken and compared. The twelve main cases are read from `vectors/rollover_vector_set.json`. The measuring
script stays on the maintainer's side (it needs the old packages, which readers do not have); the result
lands here and in `history.json`.

Two things came out:

- **First-appearance version per case** (third column below), from 0.1.2 to 0.1.49, checkable case by case.
- **Expected-outcome changes: zero.** In every family that can be compared mechanically (pair-revocation,
  ext-seven, attenuation, plus the main set) no case's `expect` was edited after publication. Only coverage
  grew.

That is worth more to a reviewer than a version number: a fixture set that keeps editing its expectations
after release is really testing its own taste. Ours has not moved once.

## First appearance, case by case

| case | family | first appeared | expectation changed |
|---|---|---|---|
| V01 | main (rollover/separation) | 0.1.2 | none |
| V02 | main (rollover/separation) | 0.1.2 | none |
| V03 | main (rollover/separation) | 0.1.2 | none |
| V04 | main (rollover/separation) | 0.1.2 | none |
| V05 | main (rollover/separation) | 0.1.2 | none |
| V06 | main (rollover/separation) | 0.1.2 | none |
| V07 | main (rollover/separation) | 0.1.2 | none |
| V08 | main (rollover/separation) | 0.1.2 | none |
| V09 | main (rollover/separation) | 0.1.2 | none |
| V10 | main (rollover/separation) | 0.1.2 | none |
| V11 | main (rollover/separation) | 0.1.2 | none |
| V12 | main (rollover/separation) | 0.1.2 | none |
| C1 | pair-revocation | 0.1.28 | none |
| C2 | pair-revocation | 0.1.28 | none |
| R1 | pair-revocation | 0.1.28 | none |
| R2 | pair-revocation | 0.1.28 | none |
| E1 | ext-seven | 0.1.28 | none |
| E2 | ext-seven | 0.1.28 | none |
| E3 | ext-seven | 0.1.28 | none |
| E4 | ext-seven | 0.1.28 | none |
| E5 | ext-seven | 0.1.28 | none |
| E6 | ext-seven | 0.1.28 | none |
| E7 | ext-seven | 0.1.28 | none |
| E8 | ext-seven | 0.1.28 | none |
| E9 | ext-seven | 0.1.33 | none |
| A1 | attenuation | 0.1.34 | none |
| A10 | attenuation | 0.1.35 | none |
| A11 | attenuation | 0.1.36 | none |
| A12 | attenuation | 0.1.36 | none |
| A13 | attenuation | 0.1.41 | none |
| A14 | attenuation | 0.1.41 | none |
| A15 | attenuation | 0.1.41 | none |
| A16 | attenuation | 0.1.41 | none |
| A17 | attenuation | 0.1.42 | none |
| A18 | attenuation | 0.1.42 | none |
| A19 | attenuation | 0.1.43 | none |
| A2 | attenuation | 0.1.34 | none |
| A20 | attenuation | 0.1.43 | none |
| A21 | attenuation | 0.1.46 | none |
| A23 | attenuation | 0.1.47 | none |
| A26 | attenuation | 0.1.48 | none |
| A28 | attenuation | 0.1.49 | none |
| A27 | attenuation | 0.1.49 | none |
| A25 | attenuation | 0.1.48 | none |
| A24 | attenuation | 0.1.48 | none |
| A22 | attenuation | 0.1.47 | none |
| A3 | attenuation | 0.1.34 | none |
| A4 | attenuation | 0.1.34 | none |
| A5 | attenuation | 0.1.34 | none |
| A6 | attenuation | 0.1.34 | none |
| A7 | attenuation | 0.1.34 | none |
| A8 | attenuation | 0.1.35 | none |
| A9 | attenuation | 0.1.35 | none |

## Version table

`members` = files inside the archive (including each family's own manifest and index; the root
`manifest.json` lists its own member count separately); `cases` = cases in the index, `-` means that version
had no index yet.

| version | members | cases |
|---|---|---|
| 0.1.2 | 6 | — |
| 0.1.3 | 11 | — |
| 0.1.4 | 13 | — |
| 0.1.5 | 13 | — |
| 0.1.6 | 13 | — |
| 0.1.7 | 14 | — |
| 0.1.8 | 14 | — |
| 0.1.9 | 14 | — |
| 0.1.10 | 14 | — |
| 0.1.11 | 15 | — |
| 0.1.12 | 16 | — |
| 0.1.13 | 16 | — |
| 0.1.14 | 16 | — |
| 0.1.15 | 17 | — |
| 0.1.16 | 17 | — |
| 0.1.17 | 17 | — |
| 0.1.18 | 19 | — |
| 0.1.19 | 20 | — |
| 0.1.20 | 20 | — |
| 0.1.21 | 20 | — |
| 0.1.22 | 20 | — |
| 0.1.23 | 21 | — |
| 0.1.24 | 21 | — |
| 0.1.25 | 21 | — |
| 0.1.26 | 21 | — |
| 0.1.27 | 23 | — |
| 0.1.28 | 40 | — |
| 0.1.29 | 41 | — |
| 0.1.30 | 41 | — |
| 0.1.31 | 42 | — |
| 0.1.32 | 42 | — |
| 0.1.33 | 42 | — |
| 0.1.34 | 50 | — |
| 0.1.35 | 50 | — |
| 0.1.36 | 50 | — |
| 0.1.37 | 51 | — |
| 0.1.38 | 54 | — |
| 0.1.39 | 57 | 37 |
| 0.1.40 | 57 | 37 |
| 0.1.41 | 57 | 41 |
| 0.1.42 | 57 | 43 |
| 0.1.43 | 57 | 45 |
| 0.1.44 | 57 | 45 |
| 0.1.45 | 60 | 45 |
| 0.1.46 | 60 | 46 |
| 0.1.47 | 60 | 48 |
| 0.1.48 | 60 | 51 |
| 0.1.49 | 60 | 53 |
| 0.1.50 | 64 | 53 |

## Expected-outcome changes

**Empty.** From 0.1.2 to 0.1.50 no case's expected outcome was edited after publication. If that ever
changes, the format is fixed:

```
0.1.NN  A21  old verdict=allow -> new verdict=reject(rule=xxx). Why: ... Ground: ... (cite the clause or minute)
```

## Submitted versions

`FG-TIDA-WG2-016` v0.1 = **0.1.42** (43 cases), tag `v0.1.42-submitted`, commit `ba197cf7`. From 0.1.43 on these
are post-submission increments and are not part of the submission claim.

## How to check this file

`python check_changelog.py` verifies four things: the newest row here equals `manifest.json`'s version; every
case id in `index.json` appears in this file; this file names no id the index lacks; every version in
`history.json` is named here.

It checks **internal consistency**, not the truth of history - the old packages are not inside the package, so
history can only be checked against retained artefacts. What it guards against is the real failure mode of a
changelog: drifting away from the package it describes.
