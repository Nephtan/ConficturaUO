"""Read only sealed, anonymized street observations. Admission district is not a destination."""
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from typing import NamedTuple

import crowd
import launch_activity
import launch_routes
import sustained

ROOT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
PRIOR = dict(launch_activity.RAW)
PRIOR[430] = "b2fef5f9c95227de8b541a4102a687ef614d62e0df609aade315e6f630b34f42"
DISTRICT = "the Village of Ravendark"
STATUS = ("no-search", "not-exhausted", "other-exhausted", "point-in-reach", "none-in-reach")


class Miss(NamedTuple):
    actor: int
    epoch: int
    start: int
    stop: int
    trip: int
    steps: int
    local: int
    height: int
    ordinal: int
    work: str
    purpose: str
    vendor: str
    outcome: int
    explored: int
    memory: int
    reach: int
    retries: int
    check: int
    nearby: int
    same_spot: int
    spot_z: int
    distance: int


def summarize(group):
    row = launch_routes.summarize(group)
    row.update(affected=sum(a["fail"] > 0 for a in group),
               neverArrived=sum(a["fail"] > 0 and not a["arrive"] for a in group),
               streak3=sum(a["longest"] >= 3 for a in group),
               actorSeconds=round(sum(a["exposure"] for a in group), 3),
               failedSeconds=round(sum(a["failedSec"] for a in group), 3))
    if row["starts"]:
        row["missPercent"] = round(100*row["fail"]/row["starts"], 2)
    if row["actorSeconds"]:
        row["inFailedTripsPercent"] = round(100*row["failedSeconds"]/row["actorSeconds"], 2)
    return row


def previous():
    out = []
    for n in (427, 428, 430):
        raw = gzip.decompress((ROOT/("lw%d.json.gz" % n)).read_bytes())
        assert sha256(raw).hexdigest() == PRIOR[n]
        arm = json.loads(raw)
        assert arm["args"]["label"] == "lw%d" % n and arm["success"]
        timeline = crowd.verify(arm)[0]
        people = launch_routes.analyze(timeline)
        assert len(people) == len(set(p["actor"] for p in people)) == 400
        out.extend(dict(p, run=n) for p in people)
    return out


def timeline(starts, trace, end, hz):
    """Reconcile the terminal details against separate per-actor counters, preserving any truncated tail."""
    assert hz > 0 and len(starts) == len(trace["actors"]) and len(starts) > 0
    by_actor = defaultdict(list)
    n_people, captured, dropped = trace["counts"]
    assert n_people == len(starts) and len(trace["misses"]) == captured and dropped >= 0
    for row in trace["misses"]:
        m = Miss(*row)
        assert m.actor in trace["actors"] and m.local in (0, 1)
        assert 0 <= m.outcome < len(STATUS) and 0 <= m.memory <= 3 and m.ordinal > 0
        assert m.outcome < 3 or (m.local and m.explored <= 512 and m.purpose != "-")
        assert m.outcome or m.explored == m.same_spot == 0
        assert m.steps >= 0 and m.explored >= 0 and 0 < m.start <= m.stop <= end
        by_actor[m.actor].append(m)
    seen = set()
    totals = []
    for tag, stamp, raw, facet, district, x, y, z, role, trade in starts:
        actor = int(raw)
        assert tag == "start" and actor in trace["actors"] and actor not in seen and int(stamp) <= end
        seen.add(actor)
        first, last, active, elapsed, still, longest, errors, unused, decisions, trips, arrived, failed, \
            hidden, visible, canceled, quiet = trace["actors"][actor]
        assert errors == unused == 0 and trips == arrived + failed + canceled + int(active > 0)
        assert 0 <= elapsed <= end - int(stamp) and 0 <= first <= last <= end
        assert (decisions > 0) == bool(first) and (active == 0 or int(stamp) <= active <= end)
        group = by_actor[actor]
        prior = None
        next_key = run = largest = twice = 0
        for m in group:
            assert int(stamp) <= m.start and 1 <= m.trip <= trips - int(active != 0)
            assert m.ordinal <= next_key + 1
            next_key = max(next_key, m.ordinal)
            adjacent = False
            if prior:
                assert prior.trip < m.trip and prior.stop <= m.start
                adjacent = m.trip == prior.trip + 1
                twice += int(adjacent and not prior.steps and not m.steps)
            run = run + 1 if adjacent else 1
            largest = max(largest, run)
            prior = m
        # The terminal timestamp precedes the normal no-route notification by a short, unbounded interval.
        assert sum(m.stop-m.start for m in group) <= elapsed
        assert sum(m.steps for m in group) <= hidden + visible
        assert len(group) <= failed and largest <= longest <= failed
        assert sum(m.steps == 0 for m in group) <= still <= failed
        if not dropped:
            assert len(group) == failed and largest == longest and sum(m.steps == 0 for m in group) == still
        totals.append(dict(actor=actor, town=district, facet=int(facet), home=list(map(int, (x, y, z))),
                           role=role if trade == "-" else trade, exposure=(end-int(stamp))/hz,
                           steps=hidden + visible, starts=trips, fail=failed, still=still, twice=twice,
                           failedSec=elapsed/hz, arrive=arrived, longest=longest, quiet=quiet, decisions=decisions,
                           remainder=int(active > 0), cancel=canceled))
    assert sum(a["fail"] for a in totals) == captured + dropped
    return totals, by_actor


def targets(people, by_actor, hz):
    """Compare a goal only in one resident's history. A number alone does not identify a shop."""
    totals = Counter()
    hist = defaultdict(Counter)
    worst = []
    for a in people:
        records = by_actor[a["actor"]]
        last = {}
        repeats = Counter()
        for m in records:
            totals["records"] += 1
            known = m.purpose != "-"
            signature = (m.purpose, m.vendor, STATUS[m.outcome])
            hist["status"][STATUS[m.outcome]] += 1
            hist["work"][(m.work, m.purpose)] += 1
            hist["service"][signature] += 1
            hist["search"][(STATUS[m.outcome], m.explored)] += 1
            hist["memo"][(m.purpose, m.memory)] += 1
            if m.local:
                totals["local"] += 1
            if known:
                totals["identifiedPurpose"] += 1
            if m.height != 999 and abs(m.height) > 16:
                totals["over16Z"] += 1
            if m.outcome == 4:
                totals["noneNear"] += 1
                if m.purpose == "Shop":
                    totals["noShopPoint"] += 1
                    totals["dedicatedOnThatMiss"] += int(bool(m.memory & 2))
            if m.ordinal in last:
                before = last[m.ordinal]
                assert before.purpose == m.purpose
                totals["repeat"] += 1
                totals["repeatKnown"] += int(known)
                totals["consecutiveSame"] += int(before.trip+1 == m.trip)
                # Ignore shop eligibility across choices. We do not observe intervening tiles, actors or stock.
                if m.start - before.stop < hz*180:
                    totals["within180"] += 1
                    hist["recent"][(m.purpose, before.memory, m.memory)] += 1
                    if before.memory & 2 and m.purpose == "Shop":
                        totals["afterDedicated"] += 1
                        totals["sameHeightAfterDedicated"] += int(m.height != 999 and before.height == m.height)
                hist["repetition"][signature] += 1
            else:
                totals["actorGoals"] += 1
            repeats[m.ordinal] += 1
            last[m.ordinal] = m
        if repeats:
            key, n = repeats.most_common(1)[0]
            m = last[key]
            worst.append((n, a["town"], a["role"], a["actor"], key, m.purpose, m.vendor))
    assert totals["actorGoals"] + totals["repeat"] == totals["records"]
    return dict(**totals, ranks={k: v.most_common(12) for k,v in hist.items()}, most=sorted(worst, reverse=True)[:10])


def read(arm):
    series, active, (trace, *_) = sustained.verify(arm)
    b = arm["boots"][0]
    rows = sustained.rows(b, "events")
    starts = [r for r in rows if r[0] == "start"]
    end = int(trace["samples"][-1][1])
    hz = int(b["runtime"][-1])
    people, by_actor = timeline(starts, trace, end, hz)
    return people, by_actor, hz, trace["counts"][-1]


def split(people, by_actor=None, hz=None):
    for k, test in [("Ravendark", True), ("elsewhere", False)]:
        pop = [a for a in people if (a["town"] == DISTRICT) == test]
        print(k, summarize(pop))
        if by_actor is not None:
            print(json.dumps(targets(pop, by_actor, hz), separators=(",", ":")))
        if test:
            for role in sorted({p["role"] for p in pop}):
                part = [p for p in pop if p["role"] == role]
                r = summarize(part)
                print(role, r["members"], "starts/arrivals/misses/affected/never/streak3",
                      *[r[f] for f in ("starts","arrive","fail","affected","neverArrived","streak3")])
    districts = defaultdict(list)
    for p in people:
        districts[p["town"]].append(p)
    print("Other high miss counts", sorted([(v["fail"], v["starts"], name)
          for name, group in districts.items() if name != DISTRICT for v in [summarize(group)]], reverse=True)[:6])


def controls():
    starts = [["start","1",str(k),"0","Sample","1","2","3","Crafter","Tinkering"] for k in (1,2)]
    one = Miss(1, 1, 10, 19, 1, 0, 1, 20, 1, "Supply", "Shop", "Tinker", 4, 42, 3, 3, 1, 1, 0, 1, 0, 1)
    two = one._replace(epoch=2, trip=2, start=22, stop=30)
    three = two._replace(epoch=4, trip=4, start=2100, stop=2130, height=0, steps=1, outcome=3, memory=1)
    separate = one._replace(actor=2, purpose="Citizen", work="-", vendor="-", memory=1)
    trace = dict(counts=[2, 4, 0], misses=[one, separate, two, three], actors={
        1:[5,2150,2200,51,2,2,0,0,9,5,1,3,1,1,0,2],
        2:[3,40,0,10,1,1,0,0,8,2,0,1,0,0,1,0]})
    people, details = timeline(starts,trace,2210,10)
    r = targets(people,details,10)
    assert r["records"] == 4 and r["actorGoals"] == 2 and r["repeat"] == 2
    assert r["consecutiveSame"] == r["afterDedicated"] == r["within180"] == 1
    q = summarize(people)
    assert q["walked"] == 1 and q["fail"] == 4 and q["twice"] == 1 and q["remainder"] == 1
    assert q["neverArrived"] == 1 and q["stationaryTrier"] == 1
    limited = dict(trace,counts=[2,3,1],misses=trace["misses"][:-1])
    a,d = timeline(starts,limited,2210,10)
    assert targets(a,d,10)["records"] == 3 and summarize(a)["fail"] == 4
    cases = [dict(limited, counts=[2,3,0])]
    for field, n in ((6,1), (11,2), (4,1), (5,3), (2,0), (3,44), (14,1)):
        bad = deepcopy(trace)
        bad["actors"][1][field] = n
        cases.append(bad)
    for bad in (two._replace(trip=1), two._replace(start=12), two._replace(ordinal=3),
                two._replace(steps=7), two._replace(actor=3), two._replace(purpose="Citizen"),
                two._replace(explored=513), two._replace(stop=2300), two._replace(outcome=0)):
        cases.append(dict(trace, misses=[one, separate, bad, three]))
    for case in cases:
        try:
            a,d = timeline(starts,case,2210,10)
            targets(a,d,10)
        except AssertionError:
            continue
        raise ValueError(case)
    print("Per-actor history, truncated-tail reporting and",len(cases),"negative controls passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--earlier"]:
        collection = previous()
        for run in (427, 428, 430):
            print(run, summarize([p for p in collection if p["town"] == DISTRICT and p["run"] == run]))
        split(collection)
    elif sys.argv[1:] == ["--closed"]:
        raw = gzip.decompress((ROOT/"lw431.json.gz").read_bytes())
        arm = json.loads(raw)
        assert arm["success"] and arm["args"]["label"] == "lw431"
        people, records, hz, omitted = read(arm)
        print(sha256(raw).hexdigest(), "unrecorded terminal details", omitted)
        if omitted:
            print("All counts and longest streaks are complete. Paired misses and target details are a prefix only.")
        split(people, records, hz)
    else:
        raise SystemExit("--controls, --earlier or --closed")
