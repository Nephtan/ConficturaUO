"""Offline Town controls and historical pressure replays. No server or lab imports."""
from collections import Counter
from copy import deepcopy
from pathlib import Path

from check_scale import read
from reservation_watch import Watch, TERM, PULSE, TICKS, HISTORY, NO_STEP, growing


class Four:
    """Synthetic native-shaped evidence only. No game execution or fabricated historical rows."""

    def __init__(self):
        self.log, self.q, self.ms = [], [], 0
        self.position = {i: (1, 20, i*10, 0) for i in range(1, 5)}
        self.epoch, self.steps, self.goals, self.until = Counter(), Counter(), {}, {}
        self.travel = set()
        self.roster("opening")

    def row(self, *values):
        self.log.append("\t".join(map(str, (self.ms, *values))))

    def now(self):
        return 638000000000000000 + TICKS*self.ms

    def roster(self, tag):
        self.row("stamp", tag, self.now())
        for i, at in self.position.items():
            self.row("state", i, tag, "lw-%d" % (i-1), "Miner", "-", 0, *at,
                     True, 100, 100, 20, 1000, 0, 0, 0, 0, 0, False, False, i in self.travel,
                     0, 0, 0, 0, 0, 0, 0)

    def spot(self, i, tag):
        self.row("spot", i, tag, self.epoch[i], *self.goals[i], self.until[i], self.now(), *self.position[i])

    def poll(self, end=False, waiting=4, pending=0):
        self.ms = (len(self.q)+1)*PULSE
        self.roster("end" if end else "pulse")
        for i in self.goals:
            self.spot(i, "held")
            self.row("owner", i, "lw-%d" % (i-1), self.epoch[i], True)
        self.q.append([self.ms, waiting, pending, len(self.goals)])
        self.row("queues", waiting, pending, len(self.goals), 4, False, 0, True, False)
        self.row("flush", 0, 10000000, 1, end)

    def leg(self, i, what):
        start = what == "start"
        self.row("leg", i, what, self.epoch[i], 0, 0, self.steps[i], *self.position[i],
                 *((0, 0, 0) if start else self.goals[i][1:]), False, False, False)
        self.row("route", i, what, 1 if start else self.steps[i])
        if not start:
            self.travel.remove(i)

    def claim(self, i, dest=35):
        self.ms += 100
        self.travel.add(i)
        self.steps[i] = 0
        self.epoch[i] += 1
        self.goals[i] = (1, dest, i*10, 0)
        self.leg(i, "start")
        self.until[i] = self.now() + TERM*TICKS
        self.row("lease", i, "claim", len(self.goals))
        self.spot(i, "claim")

    def renew(self, i):
        self.ms += 100
        self.until[i] = self.now() + TERM*TICKS
        self.row("lease", i, "renew", len(self.goals))
        self.spot(i, "renew")

    def redirect(self, i, x):
        self.renew(i)
        self.goals[i] = (1, x, i*10, 0)
        self.spot(i, "redirect")

    def step(self, i, dx=1, path=1, left=None, dy=0):
        self.renew(i)
        source = self.position[i]
        target = (source[0], source[1]+dx, source[2]+dy, source[3])
        self.row("walk", i, self.epoch[i], 0, 0, self.steps[i], path, left or 15-self.steps[i],
                 True, *source, *target[1:], *self.goals[i][1:], True, *target, True)
        self.position[i] = target
        self.steps[i] += 1
        self.row("route", i, "unobserved", self.steps[i])

    def arrive(self, i, signal=None):
        assert self.goals[i] == self.position[i]
        self.leg(i, "arrived")
        for phase in ("enter", "outcome"):
            self.row("spot", i, "visit", self.epoch[i], *self.position[i],
                     "Forge" if signal == "product" else "Shop", "None", phase)
            if phase != "enter":
                continue
            if signal == "product":
                self.row("made", i, 10000+self.epoch[i], "IronIngot", 2, 7154, "Smelt", 0, True, *self.position[i])
            if signal in ("paid", "missing"):
                for side, held in (("before", False), ("after", True)):
                    if signal == "missing" and not held:
                        continue
                    self.row("cash", i, side, "Training", 100, 10000+self.epoch[i], "UncutCloth", 1,
                             3, 0, 1000-3*(self.epoch[i]-1+held), 0, 1, held, 0, "Weaver")
                    self.row("shelf", i, side, 100, 10000+self.epoch[i], 5, "UncutCloth", 5989, 781,
                             591-self.epoch[i]-held, 591, 3, 637999999999999999)

    def close(self, i, how="release"):
        if i in self.travel:
            self.leg(i, "interrupted")
        del self.goals[i]
        self.row("lease", i, how, len(self.goals))

    def yield_spot(self, i):
        self.step(i, dx=0, dy=1)
        self.edit("walk", 9, False, actor=i)
        self.row("leg", i, "retry", self.epoch[i], 0, 0, self.steps[i],
                 *self.position[i], *self.goals[i][1:], False, False, False)
        self.row("route", i, "yielded", 0)
        del self.goals[i]
        self.row("lease", i, "release", len(self.goals))

    def read(self):
        return Watch(self.q).replay(self.log)

    def edit(self, tag, column, value, actor=4, stage=None):
        i = next(i for i in reversed(range(len(self.log))) if
                 self.log[i].split("\t")[1:3] == [tag, str(actor)] and
                 (not stage or self.log[i].split("\t")[3] == stage))
        values = self.log[i].split("\t")
        values[column] = str(value)
        self.log[i] = "\t".join(values)


def ramp(stride=1, fresh=False):
    t = Four()
    for poll in range(4*stride+1):
        if poll and not poll % stride:
            t.claim(poll//stride)
        for i in t.goals:
            if not fresh or i != 4:
                t.step(i)
        t.poll()
    return t


def controls(observe=None):
    tested = {}

    def check(label, trace, verdict="STOP", reason=None):
        w = trace.read()
        assert label not in tested
        assert w.verdict == verdict, (label, w.stop, w.invalid, w.pulses[-1:])
        if reason:
            assert w.stop[2] == reason, (label, w.stop, w.invalid)
        if observe is not None:
            observe(trace, w)
        tested[label] = verdict
        return w

    for stride in (1, 3):
        t = ramp(stride)
        alarm = check(f"moving {stride}", t, "WATCH")
        assert alarm.pulses[-1]["alarms"] == (stride,) and len(alarm.watched) == 4
        for i in list(t.goals):
            while t.position[i] != t.goals[i]:
                t.step(i)
            t.arrive(i)
        t.poll()
        assert set(check(f"arrived {stride}", t, "WATCH").pulses[-1]["status"].values()) == {"arrived"}
        for i in (2, 4):
            t.close(i)
        t.poll()
        assert set(check(f"falling {stride}", t, "WATCH").watched) == {1, 3}
        t.poll()
        t.ms += PULSE
        for i in (1, 3):
            assert t.now() >= t.until[i]
            t.close(i, "expire")
        t.poll(end=True)
        finished = check(f"retired {stride}", t, "CLEAR")
        assert alarm.pulses == finished.pulses[:len(alarm.pulses)]

    # A confirmed detour may temporarily increase the remaining distance.
    t = Four()
    t.claim(1, dest=22)
    t.step(1, -1, left=4)
    t.poll()
    t.step(1, dy=1, left=3)
    t.step(1, left=2)
    t.step(1, left=1, dy=-1)
    t.arrive(1)
    t.poll()
    check("detour", t, "CLEAR")
    u = deepcopy(t)
    u.renew(1)
    u.poll()
    check("post-arrival renew", u, reason="renewed after arrival")
    t.close(1)
    t.poll(end=True)
    check("noncash release", t, "CLEAR")

    t = Four()
    t.ms = PULSE-101
    t.claim(1)
    t.poll()
    new = check("new outside ramp", t, "WATCH")
    assert new.pulses[-1]["status"][1] == "new"
    u = deepcopy(t)
    u.close(1)
    u.poll()
    assert check("fresh interruption", u, "CLEAR").pulses[:1] == new.pulses
    t.step(1)
    t.poll()
    assert check("fresh first step", t, "CLEAR").pulses[:1] == new.pulses

    t = ramp(fresh=True)
    stop = check("new on alarm", t, reason=NO_STEP)
    for i in t.goals:
        t.step(i)
    t.poll()
    for i in list(t.goals):
        t.close(i)
    t.poll(end=True)
    later = check("no future rescue", t, reason=NO_STEP)
    assert later.pulses[:5] == stop.pulses and all(p["blocked"] for p in later.pulses[4:])

    t = ramp()
    t.renew(1)
    for i in (2, 3, 4):
        t.step(i)
    t.poll()
    check("one idle of four", t, reason="no verified traversal")
    t = ramp()
    for i in (2, 3, 4):
        t.close(i)
    t.step(1)
    t.poll()
    assert set(check("one remaining", t, "WATCH").watched) == {1}
    t.renew(1)
    t.poll()
    check("hidden by fall", t, reason="no verified traversal")
    t = ramp()
    for i in t.goals:
        t.step(i)
    t.poll(end=True)
    check("cut under watch", t, reason="unclosed pressure episode")
    t = Four()
    t.claim(1)
    t.step(1)
    t.poll()
    t.renew(1)
    t.poll()
    check("renew only", t, reason="no verified traversal")

    for signal, verdict in ((None, "CLEAR"), ("missing", "STOP"), ("paid", "CLEAR"), ("product", "CLEAR")):
        t = Four()
        for j in range(6):
            t.claim(1, 21-j%2)
            t.step(1, 1 if j%2 == 0 else -1, left=1)
            t.arrive(1, signal)
            t.close(1)
        t.poll()
        w = check(f"repeat visit {signal}", t, verdict)
        assert ((1, "recurring itinerary") in w.behavior) == (signal is None)

    for signal in (None, "paid", "product"):
        t = Four()
        for trip in range(8):
            end = 21+trip%4
            t.claim(1, dest=end)
            while t.position[1][1] != end:
                left = end-t.position[1][1]
                t.step(1, dx=1 if left > 0 else -1, left=abs(left))
            t.arrive(1, signal if trip % 4 == 2 else None)
            t.close(1)
            if trip == 5:
                t.poll()
                check(f"unfinished circuit {signal}", t, "CLEAR")
        t.poll()
        w = check(f"two four-stop circuits {signal}", t, "CLEAR")
        assert bool(w.behavior) == (signal is None)
        if signal is None:
            t.claim(1, dest=39)
            t.step(1)
            t.poll()
            t.renew(1)
            t.poll()
            later = check("real stall after closed circuit", t, reason="no verified traversal")
            assert w.behavior == later.behavior
    t = Four()
    for trip in range(HISTORY):
        t.claim(1, dest=21+trip)
        t.step(1, left=1)
        t.arrive(1)
        t.close(1)
        if trip % 4 == 3:
            t.poll()
    w = check("bounded nonrepeating history", t, "CLEAR")
    assert len(w.debt[1]) == HISTORY and set(w.behavior) == {(1, "closed history full")}

    t = Four()
    for i in range(6):
        t.claim(1, dest=25+i)
        t.close(1)
        t.claim(2)
        t.step(2)
        t.poll()
        t.close(2)
    check("hidden by reclaim", t, reason="repeated claims without arrival")
    t = ramp()
    t.redirect(1, 36)
    u = deepcopy(t)
    for i in (2, 3, 4):
        u.close(i)
    u.poll()
    stopped = check("stationary redirect under falling pressure", u, reason="redirect without traversal")
    u.close(1)
    u.poll(end=True)
    assert check("late release after redirect", u).stop == stopped.stop
    for i in t.goals:
        t.step(i, path=2 if i == 1 else 1, left=12 if i == 1 else None)
    t.poll()
    assert check("follow redirect", t, "WATCH").watched[1] == 4
    t.redirect(1, 35)
    for i in t.goals:
        t.step(i, path=3 if i == 1 else 1)
    t.poll()
    check("redirect loop", t, reason="redirect loop")
    t = Four()
    t.claim(1)
    t.step(1, left=17)
    t.step(1, dx=-1, left=16)
    t.poll()
    check("revisit origin", t, reason="revisited square")
    t = Four()
    t.claim(1)
    t.step(1)
    t.poll()
    t.step(1, path=2)
    u = deepcopy(t)
    u.poll()
    check("repair alone", u, reason="unconfirmed repair")
    t.step(1, path=2)
    t.poll()
    check("repair and traversal", t, "CLEAR")
    t.step(1, path=3)
    t.poll()
    check("repair loop", t, reason="repeated replan")

    # Each fault is independent. A count can still look exactly right.
    t = ramp()
    u = deepcopy(t)
    u.edit("route", 2, 1, stage="start")
    check("wrong actor leg echo", u, reason="leg echo")
    u = deepcopy(t)
    u.q[-1][0] += 1
    check("counter after publish", u, reason="missing or unordered sample")
    u = deepcopy(t)
    u.edit("spot", 12, 222, actor=4, stage="renew")
    check("displaced renew", u, reason="claim position")
    u = deepcopy(t)
    first = next(i for i, line in enumerate(u.log) if line.split("\t")[1:4] == ["spot", "1", "held"])
    old = u.log[first].split("\t")
    old[10] = str(int(old[10])+1000*TICKS)
    u.log[first] = "\t".join(old)
    check("backward UTC across polls", u, reason="claim clock")
    u = deepcopy(t)
    u.redirect(1, 36)
    u.edit("spot", 12, 222, actor=1, stage="redirect")
    u.poll()
    check("displaced redirect", u, reason="claim position")
    u = deepcopy(t)
    u.yield_spot(1)
    for i in (2, 3, 4):
        u.step(i)
    u.poll()
    assert set(check("verified yield then release", u, "WATCH").watched) == {2, 3, 4}
    u.edit("route", 3, "other", actor=1, stage="yielded")
    check("unproved yield then release", u, reason="unproved path")
    for reason in ("revisited square", "discontinuity", "unplanned"):
        u = deepcopy(t)
        if reason == "revisited square":
            u.step(1, dx=-1, path=2, left=13)
        elif reason == "discontinuity":
            u.step(1, left=13)
        else:
            u.step(1)
            u.edit("walk", 9, False, actor=1)
        u.close(1)
        for i in (2, 3, 4):
            u.step(i)
        u.poll()
        check(f"{reason} before retirement", u, reason=reason if reason == "revisited square" else "unproved path")
    u = deepcopy(t)
    u.step(1, left=13)
    while u.position[1] != u.goals[1]:
        u.step(1)
    u.arrive(1, "paid")
    for i in list(u.goals):
        u.close(i)
    u.poll(end=True)
    check("payment never excuses a broken path", u, reason="unproved path")
    for row, column, bad, reason in (
            ("owner", 4, 2, "wrong owner or current intent"),
            ("owner", 3, "lw-0", "wrong owner or current intent"),
            ("owner", 5, False, "wrong owner or current intent"),
            ("state", 12, False, "inactive claimant"),
            ("state", 13, 0, "inactive claimant"),
            ("state", 24, False, "no matching trip"),
            ("state", 4, "lw-1", "roster"),
            ("walk", 9, False, "unproved path"),
            ("walk", 25, False, "unproved path"),
            ("walk", 17, 111, "impossible path length"),
            ("walk", 22, 111, None),
            ("walk", 8, 1, "impossible path length"),
            ("walk", 4, 10, "walk sequence"),
            ("walk", 5, 1, "walk sequence"),
            ("spot", 4, 11, None),
            ("spot", 11, 2, None),
            ("spot", 12, 222, None),
            ("route", 4, 2, None)):
        u = deepcopy(t)
        u.edit(row, column, bad)
        check(f"corrupt {row} {column}", u, reason=reason)
    for tag, stage in (("owner", None), ("state", "pulse"), ("spot", "held"), ("walk", None),
                       ("route", "start"), ("route", "unobserved"), ("leg", "start"), ("lease", "claim")):
        u = deepcopy(t)
        i = next(i for i, line in enumerate(u.log) if line.split("\t")[1:3] == [tag, "4"] and
                 (stage is None or line.split("\t")[3] == stage))
        u.log.pop(i)
        check(f"omit {tag} {stage}", u)
    u = deepcopy(t)
    u.log.insert(-2, u.log[-3])
    check("duplicate identity", u, reason="owner rows")
    u = deepcopy(t)
    u.log[-1] = u.log[-1].replace("flush\t0", "flush\t1")
    check("dropped event", u, reason="drop or unsealed block")
    u = deepcopy(t)
    u.log.pop()
    assert len(check("unpublished census", u).pulses) == 4
    u = deepcopy(t)
    u.q = u.q[:-1]
    check("no counter", u, reason="counter mismatch")
    u = deepcopy(t)
    u.q.append([30000, 4, 0, 1])
    assert len(check("queue ahead of people", u, reason="missing peer block").pulses) == 5
    u = deepcopy(t)
    u.q[-1][3] -= 1
    check("count drift", u, reason="counter mismatch")
    t = Four()
    t.claim(1)
    t.claim(2)
    t.goals[2] = t.goals[1]
    t.edit("spot", 7, 10, actor=2)
    t.step(1)
    t.step(2)
    t.poll()
    check("competing for same square", t, reason="conflicting destination")
    t = Four()
    t.claim(1, dest=21)
    t.ms = PULSE-100
    t.step(1, left=1)
    t.arrive(1)
    for _ in range(4):
        t.poll()
    assert t.now() == t.until[1]
    w = check("expiry equality", t, reason="expired or invalid term")
    assert w.stop[0] == 3
    t.ms += 14
    t.close(1, "expire")
    t.poll()
    assert check("late removal", t).stop == w.stop

    t = Four()
    t.claim(1)
    t.step(1)
    t.ms += 10
    t.redirect(1, 37)
    t.until[1] -= 1
    t.edit("spot", 9, t.until[1], actor=1, stage="redirect")
    t.poll()
    check("redirect altered deadline", t, reason="redirect changed term")
    t = Four()
    t.claim(1, dest=21)
    t.step(1, left=1)
    t.arrive(1)
    t.poll()
    t.position[1] = (1, 22, 10, 0)
    t.poll()
    check("vacated on arrival", t, reason="disconnected movement")

    for column in ("pending", "waiting"):
        t = Four()
        t.poll(**{column: 5})
        check(f"{column} overflow", t, reason="queue pressure")
        t = Four()
        for n in (0, 1, 2, 3, 4, 0):
            t.poll(**{column: n})
        assert check(f"missed {column} ramp", t, reason="queue pressure").stop[0] == 4
        t = Four()
        for i in range(13):
            t.poll(**{column: i//3 if not i % 3 else 0})
        assert check(f"slow {column} ramp", t, reason="queue pressure").stop[0] == 12
    t = Four()
    for _ in range(4):
        t.poll(pending=1)
    check("standing backlog", t, reason="pending searches")
    t = Four()
    t.poll(pending=2)
    t.poll(pending=0)
    check("drained", t, "CLEAR")
    t = ramp()
    t.q[-1][2] = 1
    t.log[-2] = t.log[-2].replace("queues\t4\t0", "queues\t4\t1")
    check("pending at alarm", t, reason="pending searches")
    return tested


def omissions():
    t = ramp()
    for i, line in enumerate(t.log):
        for replacement in ([], [line, line]):
            damaged = t.log[:i] + replacement + t.log[i+1:]
            assert Watch(t.q).replay(damaged).verdict == "STOP", (i, replacement)
    return len(t.log)


OLD = (44, 45, 46, 71, 121, 159, 186)
CUT = (181, 192, 212, 218, 294)
SAVED = (187, 190, 191, 205, 206, 219, 220, 221, 225, 235, 236, 241, 242, 243, 267, 268)


def at_alarm(boot, pulse):
    """Reverse join from each held row. Do not use the forward segment reconstruction."""
    log = [line.split("\t") for line in boot["town"]]
    last = max(i for i, r in enumerate(log) if r[1] == "queues")
    assert abs(int(log[last][0])-pulse["ms"]) <= 1
    start = max(i for i in range(last) if log[i][1] == "queues")
    active = [i for i in range(start, last) if log[i][1] == "spot" and log[i][3] == "held"]
    counts = Counter()
    for i in active:
        held = log[i]
        actor = held[2]
        since = next(j for j in range(i-1, -1, -1) if log[j][2] == actor and (
            log[j][1] == "spot" and log[j][3] in ("claim", "redirect") or
            log[j][1] == "lease" and log[j][3] in ("release", "expire")))
        opening = log[since]
        assert opening[1] == "spot" and opening[4:9] == held[4:9]
        here = opening[11:15]
        steps = arrived = 0
        for j in range(since+1, i):
            r = log[j]
            if r[2] != actor:
                continue
            if r[1] == "leg" and r[3] == "arrived":
                assert r[4] == held[4] and r[8:12] == here == held[5:9] and r[12:15] == here[1:]
                arrived += 1
            if r[1] != "walk":
                continue
            assert r[3] == held[4] and r[10:14] == here and r[17:20] == held[6:9]
            assert r[9] == r[20] == r[25] == "True" and r[14:17] == r[22:25]
            assert max(abs(int(a)-int(b)) for a, b in zip(here[1:3], r[22:24])) == 1
            assert log[j+1][1:3] == ["route", actor] and int(log[j+1][4]) == int(r[6])+1
            steps += 1
            here = r[21:25]
        assert here == held[11:15] and arrived <= 1 and int(held[9]) > int(held[10])
        expected = "arrived" if arrived else "walking" if steps else NO_STEP
        assert pulse["status"][int(actor)] == expected
        if expected == NO_STEP:
            assert actor == "530" and pulse["ms"]-int(opening[0]) == 341
        counts[expected] += 1
    assert sum(counts.values()) == 4
    return counts


def tailor(log, counters):
    # Independent of Watch. These are 24 actual releases, not 24 stale claims.
    rows = [r for r in log if r[2] == "542"]
    assert [int(r[9]) for r in rows if r[1] == "bill" and r[4:6] == ["Training", "Settled"]
            and int(r[0]) < 84824] == [30, 30]
    case = [r for r in rows if 84824 <= int(r[0]) <= 302180]
    assert [r[3] for r in case if r[1] == "lease" and r[3] != "renew"] == ["claim", "release"]*24
    edges = [int(r[0]) for r in case if r[1] == "lease" and r[3] != "renew"]
    assert sum(end-start for start, end in zip(edges[::2], edges[1::2])) == 212672
    gaps = [new-end for new, end in zip(edges[2::2], edges[1::2])]
    assert (min(gaps), max(gaps)) == (200, 216)
    polls = [q for q in counters if 84824 <= q[0] <= 305245]
    assert len(polls) == 43 and all(q[2] == 0 and 1 <= q[3] <= 3 for q in polls)
    assert polls[-1][3] == 2 and sum(r[1] == "walk" and r[9] == r[20] == r[25] == "True"
                                   for r in rows if 302180 < int(r[0]) <= 305245) == 8
    visits = [r[8:12] for r in case if r[1] == "leg" and r[3] == "arrived"]
    assert len(visits) == 24 and visits[:12] == visits[12:] and len(set(map(tuple, visits))) == 8
    assert sum(r[1] == "walk" and r[9] == r[20] == r[25] == "True" for r in case) == 319
    assert not any(r[1] in ("made", "bill") for r in case)
    assert Counter(r[10] for r in case if r[1] == "spot" and r[3] == "visit" and r[-1] == "outcome") == {
        "WorkshopSupply": 20, "None": 4}
    money = [r for r in case if r[1] == "cash"]
    assert len(money) == 40
    for before, after in zip(money[::2], money[1::2]):
        assert (before[3:5] == ["before", "Training"] and after[3] == "refused" and
                before[4:] == after[4:] and int(before[9]) > 0)
    assert Counter(r[5] for r in money[1::2]) == {str(k): 4 for k in (65613, 65620, 65625, 65626, 65634)}


def archive_order(reports, seals):
    # Necessary corroboration, never a claim about what a live reader saw.
    # The archived rows have no common boot token or producer-assigned ordinal.
    return (len(reports) == len(seals) > 0 and
            all(a["ms"] < b["ms"] for a, b in zip(reports, reports[1:])) and
            all(r["loops"] == int(s[4]) and r["kind"] == ("end" if s[-1] == "True" else "pulse")
                for r, s in zip(reports, seals)))


def history():
    from check_mining_stop import rising
    root = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"
    outcomes = Counter()
    surveys, events, banks = Counter(), Counter(), set()
    landing_checked = False
    timing = {"True": Counter(), "False": Counter()}
    slices = repeated = 0
    skipped = []
    for number in OLD + CUT + SAVED + (213,):
        d = read(root / f"lw{number}.json.gz")
        b = d["boots"][1 if number in SAVED else -1]
        q = b["queues"]
        alarms = [(i, stride) for i in range(len(q)) for stride in growing(q[:i+1], 3)]
        assert sorted(alarms) == sorted((j+4*s, s) for s, j, _, _ in rising(q, [3]))
        if number in OLD + CUT:
            assert d["stop"] == "Growth of reserved" and alarms == [(len(q)-1, 1)] and not b.get("pair")
        else:
            assert not alarms
        lines = b.get("town", [])
        w = Watch(q).replay(lines)
        assert w.verdict == "STOP"
        if number in OLD:
            assert not d.get("journey", {}).get("walks") and w.invalid
            outcomes["unsupported"] += 1
            print(number, "STOP unsupported", q[-1][0])
            continue
        assert len(w.pulses) == len(q) and w.stop[2] == "missing current identity witness"
        assert all(len(r["missing"]) == r["count"] for r in w.pulses)
        assert alarms == [(i, s) for i, p in enumerate(w.pulses) for s in p["alarms"]]
        # Session.Report appends the process sample after Town.Census returns.
        # These clocks have different origins. Compare ordered publications,
        # not equal timestamps or an inferred filesystem visibility delay.
        log = [line.split("\t") for line in lines]
        seals = [r for r in log if r[1] == "flush"]
        reports = [r for r in b["rows"] if r["kind"] in ("pulse", "end")]
        assert b["rows"][0]["kind"] == "started" and len(reports) == len(seals)
        assert all(r["healthy"] == "True" and not r["clients"] and r["residents"] == 4 for r in reports)
        assert archive_order(reports, seals)
        if number == 213:
            assert d["stop"] == "Growth of queue" and w.invalid == "counter mismatch"
            assert (len(q), len(seals), len(reports)) == (93, 95, 95)
            assert b["watchMs"][-1][-1] == reports[len(q)-1]["ms"] == 479075
            assert rising(b["rows"], ("queue", "handles")) == [(3, 83, "queue", [832, 834, 850, 860, 1110])]
            outcomes["incomplete"] += 1
            print(number, "STOP mismatched streams", len(q))
            continue
        assert w.invalid is None
        assert len(seals) == len(q)
        slices += sum(r["loops"] for r in reports)
        repeated += sum(reports[i]["loops"] == reports[i-1]["loops"] and q[i][1:] == q[i-1][1:]
                        for i in range(1, len(q)))
        if number == 187:
            assert [r["queue"] for r in reports[70:73]] == [851, 833, 843]
            assert all(reports[i]["loops"] == 71 and q[i][1:] == [4, 0, 3] for i in range(70, 73))
            assert not archive_order(reports[:71]+reports[72:73]+reports[72:], seals)
            assert not archive_order(reports[:71]+reports[71:73][::-1]+reports[73:], seals)
        if number in SAVED:
            # If all three drop the same pulse, order and nominal spacing
            # alone cannot show its absence.
            assert archive_order(reports[:-2]+reports[-1:], seals[:-2]+seals[-1:])
            skipped.append(q[-1][0]-q[-3][0])
        for seal, counter in zip(seals, q):
            timing[seal[-1]][int(seal[0])-counter[0]] += 1
        events.update(r[3] for r in log if r[1] == "spot" and r[3] != "visit")
        for i, r in enumerate(log):
            if r[1] == "route" and r[3] == "passage":
                events["passage"] += 1
                if number == 191 and not landing_checked:
                    j = next(j for j in range(i+1, len(log)) if log[j][1:3] == ["act", r[2]])
                    assert Watch(q).replay(lines[:j]+lines[j+1:]).invalid == "missing landing"
                    landing_checked = True
        if number in CUT:
            assert not w.done
            counts = at_alarm(b, w.pulses[-1])
            assert (w.first is None) == (number != 294)
            outcomes.update({"cut/"+why: n for why, n in counts.items()})
            print(number, "STOP missing owner at alarm", q[-1][0], dict(counts))
        else:
            assert w.done and b["pair"]["sequence"] == 2 and b["save"] and b["publication"]
            outcomes["saved pulses"] += len(w.pulses)
            outcomes["saved holds"] += sum(p["count"] for p in w.pulses)
            reason = w.first[2] if w.first else "no further fault"
            if number == 219:
                assert reason == "no further fault"
                assert w.behavior == {(542, "recurring itinerary"): dict(first=305245, last=356550, matches=6)}
                tailor(log, q)
            else:
                assert not w.behavior
            for pulse in w.pulses:
                for who, why in pulse["faults"]:
                    if why == "disconnected movement":
                        banks.add(number)
                        relevant = [r for r in log if r[2] == str(who) and (r[1] == "lease" or
                                    r[1] == "notice" and r[3] == "entrance")]
                        before = [r for r in relevant if int(r[0]) <= pulse["ms"]][-1]
                        after = next(r for r in relevant if int(r[0]) > pulse["ms"])
                        assert before[3] == "entrance" and after[3] == "expire"
                    if why != "unbound lease":
                        surveys[why] += 1
            outcomes["saved/"+reason] += 1
            print(number, "STOP missing owner in saved period", reason)
        # Rerun exact sealed prefixes. Later evidence cannot resolve prior uncertainty.
        if number in (191, 205, 294):
            who, ms = {191: (530, 460846), 205: (542, 20672), 294: (530, 41709)}[number]
            count = next(i+1 for i, p in enumerate(w.pulses) if p["ms"] == ms)
            flushes = [i for i, v in enumerate(lines) if v.split("\t")[1] == "flush"]
            early = Watch(q[:count]).replay(lines[:flushes[count-1]+1])
            assert early.pulses == w.pulses[:count] and early.invalid is None
            assert early.pulses[-1]["status"][who] == (NO_STEP if number == 294 else "new")
    assert landing_checked and banks == {187, 221, 235, 241}
    assert surveys == {"disconnected movement": 5, "expired or invalid term": 3, NO_STEP: 1}
    assert (outcomes["cut/walking"], outcomes["cut/arrived"], outcomes["cut/"+NO_STEP]) == (14, 5, 1)
    assert (outcomes["saved pulses"], outcomes["saved holds"], outcomes["saved/no further fault"]) == (1507, 3251, 9)
    assert (sum(timing["False"].values()), sum(timing["True"].values())) == (1587, 16)
    assert (slices, repeated, len(skipped), min(skipped), max(skipped)) == (153123, 69, 16, 5383, 9992)
    print("Matched loops, adjacent aliases, hidden final pulse gaps in ms", slices, repeated, min(skipped), max(skipped))
    print("Additional diagnostics across all saved surveys", dict(surveys), "bank periods", sorted(banks))
    print("Recorded flush minus counter in ms, terminal and regular", timing)
    print("Matched streams excluding incomplete lw213", dict(events))
    return outcomes


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Checks require Python assertions")
    print("Offline deterministic checks", dict(Counter(controls().values())))
    print("Individual omissions and duplicates rejected, each", omissions())
    print("Historical diagnostic breakdown", dict(history()))
