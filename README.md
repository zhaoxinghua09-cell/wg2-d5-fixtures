# D5 rollover fixture package v0.1.2

Status: **draft contribution material** to ITU-T FG-TIDA WG2 (Deliverable 5, shared evaluation fixtures).
Not adopted by the group. No independent re-run has been recorded yet. The numbers below are a self-run.

## Files

| file | sha256 |
|---|---|
| check_vectors.py | f2e19dcd138d63285a0775b336daa0df4bebadf6e08e2a5c60f54f9b2e4da8be |
| coverage_wg2.py | 05ce79c76ed19812b1c74994f62f9f8d0453112de5975a8fcd4ee2998bdda8d7 |
| build_vectors.py | 6e352f23d3b4659288f96636be5bf20d26b02021187ba58f4644c9185742763b |
| rollover_vector_set.json | 5bed2d2bc6479a7e8ede01ffff7fa3c193a3eb263dbcf8d91129235e8a8ca1d8 |
| wg2_d5_coverage_v0.1.json | db6026efdc7a3b186e391de4a9e2ed59ab6a48c0f337fb111753a55d6d32c6b9 |

Zip of the same six files: `d5-fixtures-0.1.2.zip`, sha256
`8092f478dd70dbcbd430d8edb4f51acfe9c08e552722c11049acbb00e2eeda6c`.

## How to run (no network, no credentials)

```
python check_vectors.py rollover_vector_set.json --json out.json --coverage
python coverage_wg2.py out.json wg2_d5_coverage_v0.1.json
python coverage_wg2.py out.json wg2_d5_coverage_v0.1.json --require remediate,escalate
```

Expected: first command `12/12 matched, 0 mismatched`; second prints all six WG2 buckets
(permit 5 / block 5 / indeterminate 1 / stated absence of a decision 1 / remediate 0 / escalate 0)
and exits 0; third exits 3 because `remediate` and `escalate` have no cases — that failure is
the declared gap, not a defect.

A default PASS does **not** mean all six states are covered. Read the bucket lines.

## Scope of the claim

These cases are a vocabulary-complete subset, not a benchmark. They do not establish that the
charter's six states are reachable in general; they establish that a checker which returns a
boolean loses at least two of them, and that a mapping asserted in prose can be machine-checked.
