"""Recover eligible episodes from complete pre-round snapshots, including actors with no recorded attempt."""
from collections import Counter, defaultdict
import json
import sys

from check_scale import people, read, row, times
from rung_summary import frame

ready = ("ready", "reply")


def reports(b, roster):
    stream = b["turns"]
    freq = int(b["scale"][0].split("\t")[1])
    assert b["observe"] and stream[-1].startswith("flush\t")
    finished = stream[-1].split("\t")[3] == "end"
    assert finished or b.get("forced")
    gates, open_wait = {}, {}
    records = []
    plan, offer, visit = Counter(), Counter(), Counter()
    outcomes, activity, causes, capacity = Counter(), Counter(), Counter(), Counter()
    notices, choices = Counter(), Counter()
    executed, observed = set(), set()
    execution_delays = []
    service, observation, intervals = [], [], []
    last, ordinal, total = 0, 0, 0
    offers = shares = 0
    admitted = {}
    waiting = {}
    attempted, denied = {}, {}
    seen = set()
    processed = set()
    current = None

    def close(i, end, why):
        if i in open_wait:
            start, gate, facet, region, epoch = open_wait.pop(i)
            assert end >= start
            records.append((i, start, end, why, gate, facet, region, epoch, denied.pop(i, None)))

    def start_ready(pulse_at):
        # Repeated frames with no gate transition still include every member.
        for i, (gate, facet, area, epoch) in gates.items():
            activity[gate] += 1
            if gate in ready and i not in open_wait:
                start = waiting.get(i, pulse_at)
                open_wait[i] = (start, gate, facet, area, epoch)

    for line in stream:
        vals = line.split("\t")
        tag = vals[0]
        p, ms = map(int, vals[1:3])
        if tag == "flush":
            assert int(vals[5]) == total and vals[6] == "0" and int(vals[7]) == freq
            assert vals[8] == str(b["share"])
            total = 0
            continue
        total += 1
        if tag in ("notice", "choice"):
            # These two callbacks can also arrive outside a planning pulse.
            assert int(vals[3]) in roster
            (notices if tag == "notice" else choices)[vals[4]] += 1
            if tag == "choice":
                observed.add(int(vals[3]))
            continue
        assert p == ordinal + 1
        if tag == "gate":
            assert current is None
            i, gate, facet, area, epoch = int(vals[3]), vals[4], *map(int, vals[5:])
            assert i in roster and i not in waiting
            old = gates.get(i)
            if old and old[1:] != (facet, area, epoch):
                close(i, ms, "changedTaskOrPlace")
            elif gate not in ready:
                close(i, ms, gate)
            gates[i] = (gate, facet, area, epoch)
            waiting[i] = ms
            continue
        if current is None:
            current = p
            start_ready(ms)
        if tag == "pulse":
            ordinal = p
            count, n, used, extra, slots, limit, claims, signals, sample, busy = map(int, vals[3:])
            assert len(gates) == count <= len(roster)
            assert sum(g[0] in ready for g in gates.values()) == n
            assert offers == used <= slots <= limit and shares == extra and (b["share"] or not extra)
            assert not admitted and not processed
            capacity.update(used=slots, ordinary=used, shared=extra, unused=limit-slots,
                            pulsesWithReady=n > 0, pulsesAtLimit=slots == limit)
            for key, value in (("peakSignals", signals), ("peakClaims", claims), ("peakReady", n)):
                capacity[key] = max(capacity[key], value)
            if last:
                intervals.append(ms - last)
            last = ms
            observation.append(sample * 1000 / freq)
            service.append(busy * 1000 / freq)
            shares = offers = 0
            waiting.clear()
            attempted.clear()
            current = None
            continue
        i = int(vals[3])
        assert i in gates
        if tag == "visit":
            visit[i] += 1
        elif tag == "plan":
            plan[i] += 1
            eligible = vals[5] == "True"
            shared = vals[6] == "True"
            reason = vals[7]
            causes[("ready" if eligible else "other") + "-" + reason] += 1
            attempted[i] = (eligible, shared, ms)
            if eligible:
                seen.add(i)
                if i not in open_wait:
                    # Native computed readiness is stronger than missing private information at pre-round.
                    open_wait[i] = (ms, *gates[i])
                    causes["nativeOnly"] += 1
                if reason in ("global", "facet", "region"):
                    denied.setdefault(i, reason)
            else:
                close(i, ms, "notReadyAtPlan")
        elif tag == "offer":
            assert i in attempted and i not in admitted
            eligible, shared, at = attempted.pop(i)
            assert shared == (vals[5] == "True")
            offer[i] += 1
            offers += 1
            shares += shared
            assert not eligible or i in open_wait
            admitted[i] = (ms, vals[6], open_wait[i][0] if i in open_wait else None)
            close(i, ms, "admitted")
        elif tag == "run":
            assert i in admitted
            result = int(vals[4])
            if result == -2:
                assert i not in processed
                executed.add(i)
                start = admitted[i][2]
                if start is not None:
                    execution_delays.append(ms - start)
                processed.add(i)
            else:
                assert result in (-1, 0, 1)
                assert (i in processed) == (result != -1)
                processed.discard(i)
                at, kind, _ = admitted.pop(i)
                outcomes[kind + {1: "-changed", 0: "-wait", -1: "-cancel"}[result]] += 1
        else:
            raise AssertionError(tag)

    assert total == 0 and not waiting and current is None and ordinal > 0
    for i in list(open_wait):
        close(i, last, "open")
    assert sum(outcomes.values()) == sum(offer.values()) == capacity["ordinary"]
    if finished:
        assert set(gates) == roster.keys()
    confirmed = set(r[0] for r in records)
    summary = dict(index=b["index"], share=b["share"], pulses=ordinal, roster=len(roster), finished=finished,
                   finalElapsedMs=last, seenAtGate=len(gates),
                   neverVisited=len(roster.keys()-visit.keys()), neverAdmitted=len(roster.keys()-offer.keys()),
                   noConfirmedOpportunity=len(roster.keys()-confirmed), eligibleNeverOffered=len(confirmed-offer.keys()),
                   eligibleNoNativePlan=len(confirmed-seen), noExecution=len(roster.keys()-executed),
                   noObservedChoice=len(roster.keys()-observed), choices=choices, notices=notices,
                   readyToExecutionMs=times(execution_delays),
                   pulseGapMs=times(intervals), observerMs=times(observation), serviceMs=times(service),
                   activity=activity, capacity=capacity, attempts=causes, results=outcomes)
    dimensions = {}
    groups = defaultdict(set)
    for i, r in roster.items():
        for k in ("all", "homeFacet/"+str(r["map"]), "town/"+str(r["map"])+"/"+r["town"],
                  "job/"+(r["job"] if r["trade"] == "-" else r["trade"])):
            groups[k].add(i)
    for k, group in groups.items():
        selection = [r for r in records if r[0] in group]
        dimensions[k] = dict(people=len(group), noOffer=len(group-offer.keys()),
                             noEligibility=len(group-confirmed), eligibleUnserved=len((group & confirmed)-offer.keys()),
                             admitted=times(r[2]-r[1] for r in selection if r[3] == "admitted"),
                             incomplete=times(r[2]-r[1] for r in selection if r[3] != "admitted"),
                             stop=Counter(r[3] for r in selection), firstDenial=Counter(r[8] or "none" for r in selection))
    summary["waitsMs"] = dimensions
    summary["over10s"] = [r for r in records if r[2]-r[1] > 10000]
    return summary


def run(data):
    for b in data["boots"]:
        if b.get("observe") and b.get("turns") and b.get("scale"):
            facts, roster, journal = frame(data, b)
            if b.get("forced"):
                roster = {r["id"]: r for line in b["scale"] if line.startswith("actor\t")
                          for r in [row(people, line.split("\t"))]}
            yield reports(b, roster)


if __name__ == "__main__":
    for file in sys.argv[1:]:
        for result in run(read(file)):
            print(json.dumps(result, sort_keys=True, indent=2))
