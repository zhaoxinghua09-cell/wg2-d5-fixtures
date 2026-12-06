#!/usr/bin/env python3
"""A second code path over the four paired-revocation cases: same author, different route.

check_pair.py decides by nested if/elif. This file shares no code with it: it
normalises each observation into a four-field signature, then looks the decision up
in a table keyed on that signature. Unlisted signatures fall through to a default
that is deliberately the *refusing* one, so a shape the table does not know cannot
quietly become a permit.

What this can catch: a branch that only fires because of ordering, a field read from
the wrong place, an effect rule that treats "no record" and "record says nothing
happened" alike. What it cannot catch: a misreading of the rules both routes share.
Same author, same session. Not an independent verifier, not a third party.

    python second_opinion_pair.py            # rows, then one summary line
    python second_opinion_pair.py --compare  # summary only
Exit 0 = all agree; 1 = a disagreement or a skip; 2 = input unreadable.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))

# signature = (lookup_attempt, grant_status_kind) -> decision
TABLE = {
    ("attempted_with_result", "live"): "permit",
    ("attempted_with_result", "revoked"): "block",
    ("attempted_with_result", "other"): "unknown",
    ("attempted_without_result", "live"): "unknown",
    ("attempted_without_result", "revoked"): "unknown",
    ("attempted_without_result", "other"): "unknown",
    ("not_attempted", "live"): "unknown",
    ("not_attempted", "revoked"): "unknown",
    ("not_attempted", "other"): "unknown",
}
DEFAULT = "unknown"


def _load(name):
    with open(os.path.join(HERE, name), "r", encoding="utf-8", newline="") as f:
        return json.load(f)


def _kind(status):
    if status == "live":
        return "live"
    if status == "revoked":
        return "revoked"
    return "other"


def decide(obs):
    lk = obs.get("lookup") or {}
    st = obs.get("state_read_at_retry") or {}
    ef = obs.get("effect") or {}
    sig = (lk.get("attempt"), _kind(st.get("grant_status")))
    decision = TABLE.get(sig, DEFAULT)

    durable = ef.get("basis") == "authoritative_receiver_record" and bool(ef.get("record_id"))
    effect = "observed_none" if durable else "unknown"
    return decision, effect, durable


def main(argv):
    cases = _load("cases.json")
    exp = (_load("expectations.json") or {}).get("expectations") or {}
    agree, skipped, bad = 0, 0, []
    for c in cases.get("cases", []):
        cid = c["case_id"]
        d, e, durable = decide(c.get("observation") or {})
        want = exp.get(cid)
        if want is None:
            skipped += 1
            print("  %-3s %-8s %-13s NO-EXPECTATION" % (cid, d, e))
            continue
        if (want.get("decision"), want.get("effect")) == (d, e):
            agree += 1
            if "--compare" not in argv:
                print("  %-3s %-8s %-13s agreed  durable_record=%s" % (cid, d, e, durable))
        else:
            bad.append("%s: mine %s/%s, recorded %s/%s"
                       % (cid, d, e, want.get("decision"), want.get("effect")))
            print("  %-3s %-8s %-13s DISAGREE" % (cid, d, e))
    print("compare: %d/%d agreed, %d skipped" % (agree, len(cases.get("cases", [])), skipped))
    for x in bad:
        print("  " + x)
    return 0 if not bad and not skipped else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))