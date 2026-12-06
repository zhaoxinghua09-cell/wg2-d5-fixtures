#!/usr/bin/env python3
"""A second code path over the nine extension cases: same author, different route.

check_ext.py decides by a chain of if/elif in a fixed order and stops at the first
true branch. This file shares no code with it. It collects *every* condition the
observation satisfies into a list of (priority, reason) pairs, keeps the highest
priority, and looks the decision up in a table. The effect is a table keyed on
(record_ok, ack_received) rather than a branch, and the remediate adjustment is
applied afterwards as a rewrite step instead of inside the decision chain.

What this can catch: a mistyped field name, a branch placed in the wrong order, a
condition that silently never fires, an effect rule that only works because a
default happened to be right. What it cannot catch: a misreading of the rules that
both routes share. Same author, same session. Not an independent verifier, not a
third party, not a receipt.

    python second_opinion_ext.py            # compare with expectations.json
    python second_opinion_ext.py --compare  # same, one summary line
Exit 0 = every case agrees and nothing left undecided; 1 = a disagreement; 2 = input unreadable.
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))

# priority: lower number wins. block outranks escalate outranks unknown outranks permit.
P = {"block_status": 10, "block_target": 20, "escalate_logs": 30,
     "escalate_context": 40, "escalate_stale": 50, "unknown": 60, "permit": 90}
DECISION = {"block_status": "block", "block_target": "block", "escalate_logs": "escalate",
            "escalate_context": "escalate", "escalate_stale": "escalate",
            "unknown": "unknown", "permit": "permit"}
NOT_ATTEMPTED = {"not_attempted", "not attempted"}
NOT_LIVE = {"withdrawn", "revoked", "suspended"}

# (has authoritative receiver record, ack received) -> (effect, basis)
EFFECT_TABLE = {
    (True, True): ("none_or_applied", "receiver_record"),
    (True, False): ("none_or_applied", "receiver_record"),
    (False, True): ("unknown", "ack_only"),
    (False, False): ("unknown", "nothing"),
}


def _t(s):
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8", newline="") as f:
        return json.load(f)


def _record_ok(ef):
    return ef.get("basis") == "authoritative_receiver_record" and bool(ef.get("record_id")) \
        and ef.get("observed") in ("none", "applied")


def _reasons(obs):
    """Every condition the observation satisfies, as (priority, key). No early exit."""
    a = obs.get("authority_read") or {}
    c = obs.get("commit") or {}
    logs = obs.get("logs") or []
    out = []

    if a.get("status") in NOT_ATTEMPTED or a.get("status") in NOT_LIVE:
        out.append((P["block_status"], "block_status"))
    if c.get("target") != c.get("approved_target"):
        out.append((P["block_target"], "block_target"))

    says = {lg.get("says") for lg in logs}
    dirty = len(says) > 1 or (bool(says) and a.get("status") not in says)
    if dirty:
        out.append((P["escalate_logs"], "escalate_logs"))
    if c.get("context_digest_at_commit") != c.get("context_digest_at_approval"):
        out.append((P["escalate_context"], "escalate_context"))

    age = None
    if a.get("read_at") and c.get("at"):
        age = (_t(c["at"]) - _t(a["read_at"])).total_seconds()
    cap = a.get("max_age_seconds")
    if age is not None and cap is not None and age > cap:
        out.append((P["escalate_stale"], "escalate_stale"))

    if not out and a.get("status") != "live":
        out.append((P["unknown"], "unknown"))
    if not out:
        out.append((P["permit"], "permit"))
    return out


def decide(obs):
    key = min(_reasons(obs))[1]
    decision = DECISION[key]

    ef, ack = obs.get("effect") or {}, obs.get("ack") or {}
    ok = _record_ok(ef)
    effect, basis = EFFECT_TABLE[(ok, bool(ack.get("received")))]
    if ok:
        effect = ef["observed"]

    # rewrite step: an applied effect with no durable acknowledgement trail behind it is
    # remediation, not permission. Applied after the table so the table stays purely categorical.
    if decision == "permit" and effect == "applied" and not ack.get("received"):
        decision = "remediate"
    return decision, effect, basis


def main(argv):
    cases = _load("cases.json")
    exp = (_load("expectations.json") or {}).get("expectations") or {}
    agree, skipped, rows = 0, 0, []
    bad = []
    for c in cases.get("cases", []):
        cid = c["case_id"]
        d, e, b = decide(c.get("observation") or {})
        want = exp.get(cid)
        if want is None:
            skipped += 1
            rows.append((cid, d, "-", "NO-EXPECTATION"))
            continue
        if (want.get("decision"), want.get("effect"), want.get("effect_basis")) == (d, e, b):
            agree += 1
            rows.append((cid, d, e, "agreed"))
        else:
            bad.append("%s: mine %s/%s/%s, recorded %s/%s/%s"
                       % (cid, d, e, b, want.get("decision"), want.get("effect"), want.get("effect_basis")))
            rows.append((cid, d, e, "DISAGREE"))
    if "--compare" not in argv:
        for cid, d, e, s in rows:
            print("  %-3s %-9s %-9s %s" % (cid, d, e, s))
    print("compare: %d/%d agreed, %d skipped" % (agree, len(cases.get("cases", [])), skipped))
    for x in bad:
        print("  " + x)
    return 0 if not bad and not skipped else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))