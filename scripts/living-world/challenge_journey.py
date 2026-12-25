"""Challenge journey evidence with deletions and contradictions offline, never replay a boot."""
from collections import Counter
import sys
from check_journey import analyze, classify, observed, read, reach, screenings
from lots import deliveries


def challenge_reuse(data):
    """Require fresh physical creation after a proved retirement. Leave the original record unchanged."""
    initial = deliveries(data)
    assert not initial["gaps"]
    checks = 0
    for (who, serial), start, old, index, ms, new in initial["reuse"]:
        assert index > start
        trace = next(x for x in initial["outputs"] if x["boot"] == start and
                     x["creation"]["id"] == who and x["creation"]["item"] == serial)
        sale = trace["sale"]["boot"]
        for damage in ("buyer", "paid", "funds", "receipt", "cut", "sequence", "opening", "created"):
            boots = [dict(b, town=list(b["town"])) for b in data["boots"]]
            if damage == "cut":
                del boots[sale]["pair"]
            elif damage == "sequence":
                b = boots[sale]
                b["pair"] = dict(b["pair"], sequence=b["pair"]["sequence"]+1)
            elif damage == "opening":
                t = boots[index]["town"]
                pos = next(i for i, s in enumerate(t) if f"\tstate\t{who}\topening\t" in s)
                c = trace["creation"]
                t.insert(pos+1, f"1\tasset\t{who}\tpack\t{serial}\t{old}\t{c['units']}\t{c['art']}\t0\t0")
            else:
                t = boots[index if damage == "created" else sale]["town"]
                for pos, line in enumerate(t):
                    v = line.split("\t")
                    if damage == "created" and v[1:4] == ["made", str(who), str(serial)]:
                        v[1] = "dropped"
                    elif damage == "receipt" and v[1] == "bill" and v[7] == str(serial):
                        v[5] = "Pending"
                    elif v[1] == "cash" and v[3] == "after" and v[6] == str(serial):
                        if damage == "buyer":
                            v[5] = "0"
                        elif damage == "paid":
                            v[14] = "True"
                        elif damage == "funds":
                            v[11] = str(int(v[11])+1)
                    t[pos] = "\t".join(v)
            assert deliveries(dict(data, boots=boots))["gaps"], damage
            checks += 1
    return checks


def reject(check):
    try:
        result = check()
    except (AssertionError, ValueError):
        return
    assert isinstance(result, dict) and result.get("unanswered"), "damaged evidence went unreported"


def challenge_sight():
    """Keep repeated views, missed gates and ambiguous searches distinguishable."""
    view = "5\tsight\t547\t0\t5\t6\t0\tTrue\t2\tFalse\trange hidden.hunterLOS\tround"
    empty = "6\tgate\t547\tempty\tTrue"
    selected = view.replace("False", "True").replace("range", "best")
    scout = view.replace("round", "scout")
    found = empty.replace("True", "False")

    def check(*events):
        return screenings(dict(town=events, index=1), 547, True, 2)

    report, missed = check(scout, view, empty, selected, found)
    assert not missed and [r["stage"] for r in report] == ["scout", "round", "round"]
    assert sum(r["seen"] for r in report) == 6
    assert sum(r["reasons"]["hidden.hunterLOS"] for r in report) == 3
    cases = [(view,), (empty,), (scout, empty), (view, found), (selected, empty),
             (view, view, empty), (view.replace("range", "best"), empty), (view.replace("2", "1"), empty),
             (view.replace("range", "otherPhase"), empty), (view.replace("round", "unknown"), empty),
             (view.replace("547", "546"), empty), (view, empty.replace("True", "1"))]
    for events in cases:
        reject(lambda: check(*events))
    assert screenings(dict(town=[view], index=1), 547, False, 2)[1]
    trip = "7\troute\t542\tsearch\t50"
    exhausted = "7\treason\t542\tsearch\t50\tFalse\tTrue"
    path = exhausted.replace("False\tTrue", "True\tFalse")
    other = exhausted.replace("True", "False")
    checks = [(exhausted,), (trip,), (trip, trip, exhausted), (trip, exhausted.replace("50", "99")),
              (trip, exhausted.replace("542", "547")), (trip, exhausted.replace("False", "True"))]
    for events in checks:
        reject(lambda: reach(dict(town=events, index=1), True))
    counts, gaps = reach(dict(town=[trip, exhausted, trip, path, trip, other], index=1), True)
    assert not gaps and counts == {"542/path": 1, "542/exhausted": 1, "542/other": 1}
    assert reach(dict(town=[trip], index=1), False)[1]
    return len(cases) + len(checks)


def challenge(data):
    valid = analyze(data)
    assert valid["ended"] and not valid["gaps"]
    actor = valid["admissions"]["lw-3"]
    counts = Counter()
    counts["serial reuse"] = challenge_reuse(data)
    counts["screening and route controls"] = challenge_sight()
    for record, boot in zip(valid["observed"], data["boots"]):
        for attempt in record["opportunities"]:
            events = attempt["events"]
            for i, (label, value) in enumerate(events):
                reject(lambda: classify(events[:i]+events[i+1:]))
                counts["deleted gate"] += 1
                reject(lambda: classify(events[:i+1]+events[i:]))
                counts["duplicate gate"] += 1
            if attempt["outcome"] == "outbound":
                for i, (label, value) in enumerate(events):
                    altered = events[:i] + [(label, str(value != "True"))] + events[i+1:]
                    if label == "routed":
                        assert classify(altered) == "routeFailed"
                    else:
                        reject(lambda: classify(altered))
                    counts["flip launch"] += 1
        for label in ("act", "turntime", "window", "consider", "gate", "flush", "journey"):
            for index, text in enumerate(boot["town"]):
                v = text.split("\t")
                if v[1] != label or (label != "flush" and int(v[2]) != actor):
                    continue
                if (label == "window" and v[3] != "begin" or label == "gate" and v[3] != "unladen" or
                        label == "journey" and v[3] != "outbound" or label == "consider" and
                        boot["town"][index+1].split("\t")[1:4] != ["gate", str(actor), "unladen"]):
                    continue
                events = list(boot["town"])
                if label == "flush":
                    v[2] = "1"
                    events[index] = "\t".join(v)
                else:
                    del events[index]
                reject(lambda: observed(dict(boot, town=events), actor))
                counts[label] += 1
                break
    assert counts["flush"] == len(data["boots"])
    return counts


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(name, challenge(read(name)))
