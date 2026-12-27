"""Reconstruct leases and route steps in a small Town run. This is never an alarm override."""
from collections import Counter
from dataclasses import dataclass, field
import json
import sys

from check_scale import read
from check_cycle import leases
from check_work_pair import rows


def boolean(s):
    assert s in ("True", "False")
    return s == "True"


def ints(v):
    return tuple(map(int, v))


def distance(point, spot):
    assert point[0] == spot[0]
    return max(abs(a-b) for a, b in zip(point[1:3], spot[1:3]))


@dataclass
class Segment:
    n: int
    actor: int
    opened: int
    epoch: int
    dest: tuple
    until: int
    events: list = field(default_factory=list)
    counts: Counter = field(default_factory=Counter)
    samples: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    outward: list = field(default_factory=list)
    edges: list = field(default_factory=list)
    visits: list = field(default_factory=list)
    close: str = "open"
    end: int = None
    arrival: int = None
    previous: tuple = None
    seen: set = field(default_factory=set)

    def finish(self, reason, ms):
        assert self.close == "open" and ms >= self.opened
        self.close = reason
        self.end = ms

    def mark(self, ms, what):
        self.events.append((ms, what))
        self.counts[what] += 1

    def step(self, ms, key, source, target, number, remaining, verified):
        if not verified:
            self.mark(ms, "unverified")
            self.previous = None
            return
        if self.previous:
            old, at, seq, length = self.previous
            if key != old:
                self.mark(ms, "replan")
            elif source != at or number != seq+1 or remaining != length-1:
                self.mark(ms, "discontinuity")
        self.previous = (key, target, number, remaining)
        self.seen.add(source)
        if target in self.seen:
            self.mark(ms, "revisit")
        self.seen.add(target)
        self.edges.append((ms, key, source, target, number, remaining))
        self.mark(ms, "traversed")
        if distance(target, self.dest) > distance(source, self.dest):
            self.counts["farther"] += 1

    def poll(self, survey, ms, at, overdue):
        # No inference from distance, renewal, position, queue depth or elapsed time alone.
        if self.samples:
            old, _, point, n, m, expired = self.samples[-1]
            assert survey == old+1
            verdict = window(self.events[n:], self.edges[m:], point, at, self.dest, overdue or expired)
            self.evidence.append((old, survey, verdict, len(self.edges)-m))
            self.counts["interval/"+verdict] += 1
            if verdict == "samePath" and distance(at, self.dest) > distance(point, self.dest):
                self.counts["fartherIntervals"] += 1
                if len(self.outward) < 2:
                    self.outward.append((old, survey, len(self.edges)-m, distance(point, self.dest), distance(at, self.dest)))
        self.samples.append((survey, ms, at, len(self.events), len(self.edges), overdue))

    def report(self):
        return dict(actor=self.actor, serial=self.n, epoch=self.epoch, goal=self.dest,
                    first=self.opened, last=self.end, close=self.close, arrived=self.arrival,
                    counts=self.counts, samples=len(self.samples), intervals=self.evidence,
                    outward=self.outward, visits=self.visits)


def window(events, edges, point, at, destination, expired):
    kinds = {k for ms, k in events}
    if expired or "late" in kinds:
        return "expired"
    if "entrance" in kinds:
        return "bankEntrance" if at != destination else "unknown"
    if kinds & {"retry", "replan", "revisit", "discontinuity", "unverified", "newTrip", "unmatchedEpoch"}:
        return "review"
    if "arrived" in kinds:
        return "arrived" if at == destination else "unknown"
    if not edges:
        if at != point:
            return "unknown"
        return "stillAtGoal" if at == destination == point else "noTraversal"
    if edges[0][2] != point or edges[-1][3] != at or len({e[1] for e in edges}) != 1:
        return "unknown"
    for prev, curr in zip(edges, edges[1:]):
        if prev[3] != curr[2] or prev[4]+1 != curr[4] or prev[5]-1 != curr[5]:
            return "unknown"
    return "samePath"


@dataclass
class Cursor:
    """Only live legs and claims cross a publication boundary. IDs never recycle within a boot."""
    roster: set = field(default_factory=set)
    current: dict = field(default_factory=dict)
    trips: dict = field(default_factory=dict)
    cut: int = 0
    issued: int = 0


def period(log, complete, on_flush=None, cursor=None):
    """Rebuild each lifetime from the edges. Census and public travel events are independent checks."""
    # A prospective observer may see only the already published prefix.
    start = visits = 0
    if cursor is not None:
        assert on_flush and log[-1][1] == "flush" and not any(r[1] == "flush" for r in log[:-1])
    opening = log if on_flush is None else log[:next(i for i, r in enumerate(log) if r[1] == "flush")]
    initial = cursor.roster if cursor and cursor.cut else {
        int(v[2]) for v in opening if v[1] == "state" and v[3] == "opening"}
    assert len(initial) == 4
    current, trips, calls, held, clocks = {}, {}, {}, {}, {}
    active, totals, echoes = [], Counter(), Counter()
    service, route = [], []
    cut = 0
    if cursor is not None:
        current, trips, cut = cursor.current, cursor.trips, cursor.cut
        active = list(current.values())
    carried = len(active)
    for pos, v in enumerate(log):
        ms, kind = int(v[0]), v[1]
        if kind == "flush" and on_flush is not None:
            assert not calls and not held
            assert all(echoes[k] == totals["leg/"+k] for k in ("start", "arrived", "no-route", "interrupted"))
            assert echoes["walk"] == totals["passed"]
            on_flush(log[start:pos+1], current, active, trips, service[visits:])
            visits = len(service)
            start = pos+1
        if kind == "state":
            clocks[int(v[2])] = ints(v[8:12])
        if kind == "queues":
            assert held.keys() == current.keys() and len(held) == int(v[4])
            for actor, (point, due) in held.items():
                assert point == clocks[actor]
                current[actor].poll(cut, ms, point, due)
            held.clear()
            cut += 1
            continue
        if kind not in ("route", "spot", "lease", "walk", "leg", "cash", "notice"):
            continue
        who = int(v[2])
        assert who in initial
        segment = current.get(who)
        trip = trips.get(who)
        stage = v[3]
        if kind == "notice":
            # DailyLife.UseBankDoor signals this only after BankVisit.Enter succeeds.
            if stage == "entrance":
                totals["bankEntrance"] += 1
                if segment and segment.arrival is not None:
                    segment.mark(ms, stage)
            continue
        if kind == "lease":
            totals["lease/"+stage] += 1
            if stage in ("release", "expire"):
                assert segment
                segment.finish(stage, ms)
                current.pop(who)
                assert int(v[4]) == len(current)
            else:
                assert stage in ("claim", "renew")
                assert log[pos+1][1:4] == ["spot", str(who), stage]
            continue
        if kind == "spot" and stage != "visit":
            assert len(v) == 15
            epoch = int(v[4])
            dest, (until, now), point = ints(v[5:9]), ints(v[9:11]), ints(v[11:])
            if stage in ("claim", "redirect"):
                if stage == "redirect":
                    assert segment and segment.epoch == epoch and segment.dest[0] == dest[0]
                    segment.finish("redirect", ms)
                elif segment:
                    segment.finish("replaced", ms)
                number = len(active) if cursor is None else cursor.issued + len(active) - carried
                segment = Segment(number, who, ms, epoch, dest, until)
                current[who] = segment
                active.append(segment)
                if trip:
                    if epoch == trip["epoch"]:
                        segment.seen.update(trip["seen"])
                    else:
                        segment.mark(ms, "unmatchedEpoch")
            assert segment and segment.epoch == epoch and segment.dest == dest
            if stage in ("claim", "renew"):
                prev = log[pos-1]
                assert prev[1:4] == ["lease", str(who), stage] and int(prev[4]) == len(current)
                if on_flush is not None:
                    assert segment.arrival is None, "renewed after arrival"
                segment.until = until
                segment.counts[stage] += 1
            elif stage == "held":
                assert who not in held and segment.until == until
                held[who] = (point, now >= until)
            else:
                assert stage == "redirect"
            if until <= now:
                segment.mark(ms, "late")
            continue
        if kind == "spot":
            assert stage == "visit" and len(v) == 12
            if v[-1] == "enter":
                assert who not in calls
                linked = (segment and segment.arrival is not None and segment.epoch == int(v[4]) and
                          segment.dest == ints(v[5:9]))
                calls[who] = dict(actor=who, ms=ms, epoch=int(v[4]), at=ints(v[5:9]), site=v[9], need=v[10],
                                  link=segment.n if linked else None, payments=[])
                if on_flush is not None:
                    calls[who]["begin"] = pos-start+1
            else:
                call = calls.pop(who)
                assert (call["site"], call["need"]) == tuple(v[9:11]) and v[-1] in ("none", "outcome")
                call.update(end=ms, outcome=v[-1], samePersonAndPlace=call["epoch"] == int(v[4]) and
                            call["at"] == ints(v[5:9]))
                if call["link"] is not None and cursor is None:
                    active[call["link"]].visits.append(len(service))
                if on_flush is not None:
                    call["finish"] = pos-start
                service.append(call)
            continue
        if kind == "cash":
            if who in calls and stage == "after":
                calls[who]["payments"].append((v[4], int(v[9])))
            continue
        if kind == "leg":
            assert len(v) == 18
            epoch, leg, tries, steps = ints(v[4:8])
            where, dest = ints(v[8:12]), ints(v[12:15])
            special = any(map(boolean, v[15:]))
            if stage == "start":
                assert trip is None and not steps and not tries
                if segment:
                    segment.mark(ms, "newTrip")
                trips[who] = trip = dict(who=who, epoch=epoch, start=ms, end=None, result="pending",
                                         seen={where}, steps=0, attempts=0, origin=where)
                route.append(trip)
            assert trip and epoch == trip["epoch"] and steps == trip["steps"]
            if stage == "retry":
                trip["attempts"] += 1
                if segment:
                    segment.mark(ms, stage)
            elif stage != "start":
                assert stage in ("no-route", "interrupted", "arrived")
                trip.update(end=ms, result=stage, at=where)
                trips.pop(who)
                if stage == "arrived":
                    if segment and not special and segment.epoch == epoch and where == segment.dest == (where[0], *dest):
                        assert segment.arrival is None
                        segment.arrival = ms
                        segment.mark(ms, "arrived")
                    else:
                        totals["otherArrival"] += 1
            totals["leg/"+stage] += 1
            continue
        if kind == "route":
            if stage in ("unobserved", "visible"):
                echoes["walk"] += 1
                assert trip and trip["steps"] == int(v[4])
                assert log[pos-1][1:3] == ["walk", str(who)] and log[pos-1][20] == "True"
            elif stage in ("start", "arrived", "no-route", "interrupted"):
                echoes[stage] += 1
            continue
        assert kind == "walk" and len(v) == 26
        epoch, leg, tries, steps, path, length = ints(v[3:9])
        assert trip and epoch == trip["epoch"] and steps == trip["steps"]
        source, goal, spot = ints(v[10:14]), (int(v[10]), *ints(v[14:17])), (int(v[10]), *ints(v[17:20]))
        actual = ints(v[21:25])
        passed, planned, stable = map(boolean, (v[20], v[9], v[25]))
        if not passed:
            totals["failed"] += 1
            if segment:
                segment.mark(ms, "unverified")
            continue
        # Success here is the actual Move and both postconditions. The progress callback
        # independently records the new incremented step count, even for an unplanned step.
        assert goal == actual and distance(source, actual) == 1
        totals["passed"] += 1
        trip["steps"] += 1
        trip["seen"].add(actual)
        if not segment:
            totals["outsideLease"] += 1
            continue
        verified = (epoch == segment.epoch and spot == segment.dest and planned and stable and path > 0 and length > 0)
        key = (epoch, leg, tries, path)
        segment.step(ms, key, source, goal, steps, length, verified)
        totals["verified" if verified else "otherMovement"] += 1
    assert not calls and not held
    assert all(echoes[k] == totals["leg/"+k] for k in ("start", "arrived", "no-route", "interrupted"))
    if cursor is not None:
        assert cut == cursor.cut+1 and echoes["walk"] == totals["passed"]
        cursor.roster, cursor.cut = initial, cut
        cursor.issued += len(active)-carried
        return
    assert echoes["walk"] == totals["passed"] == sum(t["steps"] for t in route)
    assert totals["verified"] == sum(len(s.edges) for s in active)
    assert totals["passed"] == totals["verified"]+totals["otherMovement"]+totals["outsideLease"]
    for t in route:
        t.pop("seen")
    segments = Counter(s.close for s in active)
    summary = sum((s.counts for s in active), Counter())
    assert summary["arrived"]+totals["otherArrival"] == totals["leg/arrived"]
    assert segments["release"] == totals["lease/release"] and segments["expire"] == totals["lease/expire"]
    assert len(active) == totals["lease/claim"]+segments["redirect"]
    assert segments["open"] == len(current)
    comparisons = sum(max(0, len(s.samples)-1) for s in active)
    assert comparisons == sum(n for k, n in summary.items() if k.startswith("interval/"))
    also = leases(log)
    assert also["openAtLast"] == len(current)
    return dict(complete=complete, polls=cut, totals=totals, exits=segments, counts=summary,
                segments=[s.report() for s in active], trips=route, service=service)


def analyze(data):
    args = data["args"]
    assert (args["careers"] or (args.get("ore_pair") and data["outlet"]) or
            (args.get("iron_ask") and data["ironAsk"] and args["ore_banks"] and args["pair_work"]))
    assert args["people"] == 4 and data["journey"].get("walks")
    answer = []
    for b in data["boots"]:
        log = rows(b)
        if not log:
            assert not data["success"]
            answer.append({"complete": False, "unknown": "no rows"})
            continue
        flushes = [v for v in log if v[1] == "flush"]
        assert flushes and log[-1] == flushes[-1] and not any(int(v[2]) for v in flushes)
        complete = boolean(flushes[-1][-1])
        assert complete or not data["success"]
        answer.append(period(log, complete))
    return answer


if __name__ == "__main__":
    assert __debug__
    for path in sys.argv[1:]:
        d = read(path)
        print(json.dumps(analyze(d)))
        assert d["success"]
