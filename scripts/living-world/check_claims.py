"""Reconstruct service and travel alongside the raw reservation alarm. Never suppress the stop."""
from collections import Counter
import sys

from check_cycle import read, leases
from check_town import row, state, times


def audit(boot):
    records = [l.split("\t") for l in boot.get("town", ())]
    cross = leases(records)
    open_by_actor, people = {}, {}
    counts = Counter()
    samples, removed, journey = [], [], []
    for v in records:
        ms = int(v[0])
        tag = v[1]
        if tag == "state":
            p = row(state, v)
            people[p["id"]] = p
        if tag == "lease":
            actor = int(v[2])
            op = v[3]
            if op == "claim":
                if actor in open_by_actor:
                    counts["reassigned"] += 1
                open_by_actor[actor] = dict(start=ms, touched=ms, arrived=None, renewals=0)
            elif op == "renew":
                item = open_by_actor[actor]
                item["renewals"] += 1
                item["touched"] = ms
            else:
                assert op in ("release", "expire")
                item = open_by_actor.pop(actor)
                if op == "expire":
                    # Expire is also called on map, intent or owner invalidation.
                    removed.append((actor, ms-item["touched"], item["arrived"] is not None))
            counts[op] += 1
            assert len(open_by_actor) == int(v[4]) and open_by_actor.keys() <= people.keys()
        if tag == "route" and v[3] == "arrived":
            actor = int(v[2])
            if actor in open_by_actor:
                open_by_actor[actor]["arrived"] = ms
        if tag != "queues":
            continue
        assert len(open_by_actor) == int(v[4])
        custody = {}
        for actor, claim in open_by_actor.items():
            modes = [k for k in ("traveling", "harvesting", "crafting") if people[actor][k] == "True"]
            if claim["arrived"] is not None:
                modes.append("arrived")
            custody[actor] = dict(mode=modes, msSinceTouch=ms-claim["touched"], since=claim["start"],
                                  renewed=claim["renewals"])
            assert custody[actor]["msSinceTouch"] >= 0
        samples.append((ms, custody))
    assert counts == cross["events"] and len(open_by_actor) == cross["openAtLast"]
    for stride in (1, 3):
        for n in range(4*stride, len(samples)):
            seq = samples[n-4*stride:n+1:stride]
            if all(len(p[1]) < len(q[1]) for p, q in zip(seq, seq[1:])):
                journey.append((stride, [(p[0], len(p[1])) for p in seq], seq[-1][1]))
    return dict(samples=len(samples), counts=counts, matches=journey, removals=removed,
                last=samples[-1] if samples else None,
                noCurrentTask=[(ms, a) for ms, owners in samples for a, z in owners.items() if not z["mode"]],
                ages=[z["msSinceTouch"] for _, owners in samples for z in owners.values()])


def inspect(data):
    complete = data["success"]
    print(data["args"]["label"], data.get("stop", "completed" if complete else "incomplete"))
    for boot in data["boots"]:
        if not boot.get("town") or not any("\tlease\t" in s for s in boot["town"]):
            print(boot["index"], "no lease events retained")
            continue
        r = audit(boot)
        ages = r["ages"]
        print(boot["index"], r["samples"], dict(r["counts"]), "touch age", times(ages),
              "no observed task or arrival", len(r["noCurrentTask"]), "removed after arrival",
              sum(t[2] for t in r["removals"]), "removal delays", times(t[1] for t in r["removals"]))
        for match in r["matches"]:
            print("raw growth", *match)
        if r["matches"] or any(a >= 15000 for a in ages) or r["noCurrentTask"]:
            complete = False
    return complete


if __name__ == "__main__":
    sys.exit(0 if all([inspect(read(p)) for p in sys.argv[1:]]) else 1)
