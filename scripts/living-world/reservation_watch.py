"""Offline only. No path from this module to lab.samples, a stage, or a server.

The existing P14 count alarm is always reported. Decode every sealed Town
census once in publication order. No result here authorizes a continuation.
"""
from collections import deque

from check_chain import goods, made, moves
from check_town import state
from check_walks import period, boolean, ints


TERM = 15000                # StandingSpots.Renew, ms
PULSE = 5000                # Session.Report, ms
TICKS = 10000               # DateTime ticks/ms
RETRIES = 6                 # ResidentTravel.Retry
HISTORY = 64                # bounded history of closed claims only
PEOPLE = 4                  # Only the bounded Town observer
NO_STEP = "first step unproved"


class Invalid(Exception):
    pass


def need(condition, reason):
    if not condition:
        raise Invalid(reason)


def growing(window, column):
    return tuple(step for step in (1, 3) if len(window) >= 4*step+1 and
                 all(window[-1-i*step][column] > window[-1-(i+1)*step][column] for i in range(4)))


def census(block, mark):
    entries = [r for r in block if r[1] == "state" and r[3] == mark]
    people = {int(r[2]): r for r in entries}
    need(len(people) == len(entries) == PEOPLE and all(len(r) == len(state) for r in entries)
         and {r[4] for r in entries} == {"lw-%d" % i for i in range(PEOPLE)}, "roster")
    return people


class Watch:
    """One fresh instance per boot. Keep the first failure even after turnover."""

    def __init__(self, counters):
        self.counters = iter(counters)
        self.window = deque(maxlen=13)
        self.goals = {}       # actor -> latest claim or redirect square of departure
        self.fresh = set()    # still waiting for a first step last census
        self.redirects = {}   # changing the selected square never creates a new term
        self.original = {}    # a redirect isn't a break between two claims
        self.trail = {}       # visited points across redirects within one lease
        self.until = {}
        self.spot_time = {}   # UTC can repeat, never regress across flushes
        self.here = {}        # last physical point of the current trip
        self.attempt = {}     # local leg and attempts, independent of path IDs
        self.debt = {}        # actor -> bounded unproductive closures
        self.behavior = {}    # one summary per actor and warning type
        self.served = set()   # actual in-place transfer or product
        self.watched = {}     # actor -> exact segment at an alarm
        self.live = {}
        self.last_segment = 0
        self.time = 0
        self.utc = 0
        self.last_flush = 0
        self.pending = None
        self.crew = None
        self.done = False
        self.pulses = []
        self.first = None
        self.stop = None
        self.invalid = None

    @property
    def verdict(self):
        if self.stop is not None or not self.pulses:
            return "STOP"
        return "WATCH" if self.watched or self.fresh else "CLEAR"

    def issue(self, reason, person=0):
        item = (len(self.pulses), person, reason)
        if self.first is None:
            self.first = item
        self.problems.append((person, reason))

    def warn(self, who, reason):
        note = self.behavior.setdefault((who, reason), dict(first=self.time, matches=0))
        note.update(last=self.time, matches=note["matches"]+1)

    def seal(self, block):
        need(not self.done and 1 <= len(block) <= 200001, "bad boundary")
        flush = block[-1]
        need(len(flush) == 6 and flush[1:3] == ["flush", "0"] and int(flush[3]) > 0 and
             int(flush[4]) >= 0, "drop or unsealed block")
        self.done = boolean(flush[5])
        samples = [i for i, r in enumerate(block) if r[1] == "queues"]
        need(len(samples) == 1, "census count")
        pos = samples[0]
        need(all(self.done and r[1] in ("shop", "retail", "ironorder") for r in block[pos+1:-1]),
             "events after census")
        q = block[pos]
        need(len(q) == 10 and q[5:] == ["4", "False", "0", "True", "False"], "registry or presence")
        observed = next(self.counters, None)
        need(observed is not None and len(observed) == 4 and all(type(n) is int and n >= 0 for n in observed)
             and tuple(observed[1:]) == ints(q[2:5]), "counter mismatch")
        ms, waiting, pending, reserved = observed
        need(int(q[0]) <= ms <= int(flush[0]) and 0 <= ms-self.time < 2*PULSE and
             (self.done or ms > self.time), "missing or unordered sample")
        times = [self.last_flush] + [int(r[0]) for r in block]
        need(all(x <= y for x, y in zip(times, times[1:])), "event clock")
        self.last_flush = times[-1]
        self.time = ms
        self.window.append(tuple(observed))
        alarm = growing(self.window, 3)
        # An occupied scheduler entry is expected. Bound pending searches too.
        if max(waiting, pending, reserved) > PEOPLE or growing(self.window, 1) or growing(self.window, 2):
            self.issue("queue pressure")
        if pending:
            if self.pending is None:
                self.pending = ms
            if alarm or ms - self.pending >= TERM:
                self.issue("pending searches")
        else:
            self.pending = None
        return ms, reserved, alarm

    def roster(self, block):
        phase = "end" if self.done else "pulse"
        marks = [r for r in block if r[1] == "stamp"]
        expected = (["opening"] if self.crew is None else []) + [phase]
        need([r[2] for r in marks] == expected and sum(r[1] == "state" for r in block) ==
             PEOPLE * len(marks), "incomplete census")
        def roles(entries):
            return {actor: r[4] for actor, r in entries.items()}
        if self.crew is None:
            self.crew = roles(census(block, "opening"))
        states = census(block, phase)
        need(roles(states) == self.crew, "changed roster")
        utc = int(marks[-1][3])
        need(utc > self.utc or self.done and utc == self.utc, "census clock")
        self.utc = utc
        return states

    def trajectory(self, row):
        who, tag = int(row[2]), row[3]
        if row[1] == "leg":
            point = ints(row[8:12])
            if tag == "start":
                self.attempt[who] = (0, 0)
                self.here[who] = point
            need(point == self.here[who] and ints(row[5:7]) == self.attempt[who], "leg sequence")
            if tag == "retry":
                self.attempt[who] = (int(row[5]), int(row[6])+1)
        elif row[1] == "route":
            if tag == "continued":
                leg, attempts = self.attempt[who]
                need(int(row[4]) == attempts+1 < RETRIES, "continuation sequence")
                self.attempt[who] = (leg, attempts+1)
        else:
            source = ints(row[10:14])
            need(source == self.here[who] and ints(row[4:6]) == self.attempt[who]
                 and int(row[5]) < RETRIES, "walk sequence")
            # Track a successful sidestep for cleanup, never as planned progress.
            if row[20] == "True":
                self.here[who] = ints(row[21:25])
                if row[9] == row[25] == "True":
                    n = int(row[8])
                    need(n >= max(abs(int(row[i])-int(row[i+6])) for i in (11, 12))
                         and n-1 >= max(abs(int(row[i])-int(row[i+5])) for i in (17, 18)),
                         "impossible path length")

    def positions(self, block, current, states):
        # Optional *independent* observation at the census, tied to this
        # opening instance, not a copy of StandingSpots.Lease.Epoch.
        owners, held = {}, {}
        landings = {}
        results, echoes = [], []
        for no, row in enumerate(block):
            if row[1] in ("leg", "route", "walk", "spot", "lease", "act"):
                actor = int(row[2])
                if actor in landings:
                    need(row[1] == "act" and row[3] == "Travel" and len(row) == 8 and
                         int(row[4]) == landings.pop(actor), "missing landing")
                    self.here[actor] = ints(row[4:8])
            if row[1] == "route" and row[3] == "passage":
                # ExitReached releases the old square before reporting the
                # crossing. Re-anchor the next leg, never count a portal step.
                need(no and block[no-1][1:4] == ["lease", row[2], "release"] and
                     actor not in self.until, "missing passage release")
                self.attempt[actor] = (self.attempt[actor][0]+1, 0)
                landings[actor] = int(row[4])
            if row[1] in ("leg", "route", "walk"):
                self.trajectory(row)
            if row[1] == "leg" and row[3] != "retry":
                results.append((row[2], row[3], None if row[3] == "start" else int(row[7])))
            if row[1] == "route" and row[3] in ("start", "arrived", "interrupted", "no-route"):
                need(len(row) == 5, "leg echo")
                echoes.append((row[2], row[3], None if row[3] == "start" else int(row[4])))
            if row[1] == "lease" and row[3] in ("release", "expire"):
                who = int(row[2])
                del self.until[who], self.redirects[who], self.goals[who], self.trail[who]
            if row[1] == "walk" and row[20] == "True":
                echo = block[no+1]
                need(echo[1:3] == ["route", row[2]] and echo[3] in ("unobserved", "visible")
                     and int(echo[4]) == int(row[6])+1, "movement echo")
                if actor in self.trail and row[9] == row[25] == "True":
                    point = self.here[actor]
                    if point in self.trail[actor]:
                        self.issue("revisited square", actor)
                    self.trail[actor].add(point)
            if row[1] == "owner":
                actor = int(row[2])
                need(len(row) == 6 and actor in held and actor not in owners, "owner rows")
                owners[actor] = row
            if row[1] != "spot" or row[3] == "visit":
                continue
            who, tag = int(row[2]), row[3]
            until, now = ints(row[9:11])
            need(now >= self.spot_time.get(who, 0), "claim clock")
            self.spot_time[who] = now
            if tag != "held":
                need(ints(row[11:15]) == self.here[who], "claim position")
            if not 0 < until-now <= TERM*TICKS:
                self.issue("expired or invalid term", who)
            if row[5] != row[11]:
                self.issue("wrong facet", who)
            if tag == "claim":
                need(who not in self.until, "unreleased replacement")
                self.until[who] = until
                self.redirects[who] = {ints(row[5:9])}
                self.trail[who] = {self.here[who]}
            elif tag == "renew":
                if not self.until[who] <= until < self.until[who] + TERM*TICKS:
                    self.issue("invalid renewal", who)
                self.until[who] = until
            elif tag == "redirect":
                dest = ints(row[5:9])
                need(self.until[who] == until, "redirect changed term")
                if dest in self.redirects[who] or len(self.redirects[who]) >= RETRIES:
                    self.issue("redirect loop", who)
                self.redirects[who].add(dest)
            if tag in ("claim", "redirect"):
                self.goals[who] = ints(row[11:15])
            if tag == "held":
                need(who in current and who not in held and now >= self.utc, "held clock or identity")
                held[who] = row
        need(not landings, "missing landing")
        need(results == echoes, "leg echo")
        need(held.keys() == current.keys() == self.until.keys(), "incomplete ownership table")
        missing = []
        for who, seg in current.items():
            r = states[who]
            if r[12] != "True" or int(r[13]) <= 0:
                self.issue("inactive claimant", who)
            if who not in owners:
                missing.append(who)
            else:
                stamp, _, _, request, epoch, same = owners[who]
                if (request != self.crew[who] or not boolean(same) or int(epoch) != seg.epoch
                        or not int(held[who][0]) <= int(stamp) <= self.time):
                    self.issue("wrong owner or current intent", who)
            for other in current.values():
                if (other.actor != who and seg.dest[:3] == other.dest[:3] and
                        abs(seg.dest[3]-other.dest[3]) < 16):
                    self.issue("conflicting destination", who)
        return sorted(missing)

    def services(self, block, visits):
        # This is only a positive signal for productive repeat visits. No
        # payment is needed to prove normal travel, arrival or release.
        for visit in visits:
            if visit["link"] is None or not visit["samePersonAndPlace"]:
                continue
            events = block[visit["begin"]:visit["finish"]]
            for r in events:
                if (r[1] == "made" and len(r) == len(made) and int(r[2]) == visit["actor"] and
                        int(r[3]) > 0 and int(r[5]) > 0 and r[7] in ("Smelt", "Craft", "Gather") and
                        boolean(r[9]) and ints(r[10:14]) == visit["at"]):
                    self.served.add(visit["link"])
            if visit["site"] != "Shop" or not visit["payments"]:
                continue
            issues = []
            exchanges = list(moves(events, issues, True))
            need(not issues, "unreconciled exchange")
            for item, paid, _, _, _ in exchanges:
                sale = item["kind"] in ("Sale", "Recovery") and item["held"] == "True"
                buy = item["kind"] in goods and item["held"] == "False"
                if (paid and item["id"] == visit["actor"] and (sale or buy) and
                        item["shop"] not in ("-", "IronCounter") and item["units"] > 0 and item["gold"] > 0):
                    self.served.add(visit["link"])

    @staticmethod
    def yielded(x, block):
        # ResidentTravel yields a tile off the planned route and retries.
        # Only the exact adjacent event chain establishes that cleanup.
        for i in range(4, len(block)):
            if block[i][1:4] != ["lease", str(x.actor), "release"] or int(block[i][0]) != x.end:
                continue
            move, echo, retry, reason = block[i-4:i]
            if (all(r[2] == str(x.actor) for r in block[i-4:i]) and move[1] == "walk" and
                    move[9] == "False" and move[20] == move[25] == "True" and
                    x.epoch == int(move[3]) and ints(move[17:20]) == x.dest[1:] and
                    echo[1] == "route" and retry[1] == "leg" and retry[3] == "retry" and
                    reason[1] == "route" and reason[3] == "yielded"):
                return True
        return False

    def retire(self, segments, current, block):
        # Transfer the outstanding obligation through a redirect. A generic
        # Errands message (including browsing) does not clear a failed cycle.
        closed = [x for x in self.live.values() if current.get(x.actor) is not x]
        closed.extend(x for x in segments[self.last_segment:] if x.end is not None)
        self.last_segment = len(segments)
        for x in closed:
            who = x.actor
            productive = x.n in self.served
            self.served.discard(x.n)
            if who in self.watched:
                cleanup = (x.close == "release" and x.counts["retry"] == 1 and
                           (not x.counts["unverified"] or
                            x.counts["unverified"] == 1 and self.yielded(x, block)))
                fault = self.path_fault(x, cleanup)
                if fault:
                    self.issue(fault, who)
            if x.close == "redirect":
                self.original.setdefault(who, x.opened)
                continue
            need(x.close in ("release", "expire"), "unreleased replacement")
            self.watched.pop(who, None)
            opened = self.original.pop(who, x.opened)
            if x.arrival is not None:
                self.fresh.discard(who)
            if productive:
                self.debt.pop(who, None)
                continue
            recent = self.debt.setdefault(who, deque(maxlen=HISTORY))
            if recent and opened - recent[-1][0] >= TERM:
                recent.clear()
            recent.append((x.end, x.dest, x.arrival is not None))
            if len(recent) < RETRIES:
                continue
            goals = [d for _, d, _ in recent]
            if not any(a for _, _, a in list(recent)[-RETRIES:]):
                self.issue("repeated claims without arrival", who)
            # A completed circuit can waste an actor's time without leaving
            # any unresolved reservation. Never drop a live watch here.
            if (len(set(goals[-RETRIES:])) <= 2 or
                    any(goals[-2*k:-k] == goals[-k:] for k in range(3, len(goals)//2+1))):
                self.warn(who, "recurring itinerary")
            if len(recent) == HISTORY:
                self.warn(who, "closed history full")

    @staticmethod
    def path_fault(x, cleanup=False):
        stats = x.counts
        if x.epoch < 0 or stats["late"] or stats["unmatchedEpoch"] or stats["newTrip"]:
            return "unbound lease"
        if stats["discontinuity"] or (not cleanup and (stats["retry"] or stats["unverified"])):
            return "unproved path"
        if stats["replan"] > 1:
            return "repeated replan"
        for before, after in zip(x.edges, x.edges[1:]):
            if before[1] != after[1] and (before[1][:3] != after[1][:3] or
                    before[1][3]+1 != after[1][3] or before[3] != after[2] or
                    before[4]+1 != after[4]):
                return "disconnected repair"

    def holder(self, x, trip, row, alarm):
        who = x.actor
        at = ints(row[8:12])
        fault = self.path_fault(x)
        if fault:
            return fault
        if x.edges:
            if x.edges[0][2] != self.goals[who] or x.edges[-1][3] != at:
                return "disconnected movement"
        elif at != self.goals[who]:
            return "untraced displacement"
        if x.arrival is not None:
            if (trip or at != x.dest or row[24] != "False" or x.arrival < x.opened or
                    self.time-x.arrival >= TERM or
                    (x.edges and x.edges[-1][0] > x.arrival)):
                return "abandoned arrival"
            return "arrived"
        if trip is None or trip["epoch"] != x.epoch or row[24] != "True":
            return "no matching trip"
        if len(x.samples) > 1:
            _, _, point, _, before, _ = x.samples[-2]
            if len(x.edges) == before or x.edges[before][2] != point:
                return "no verified traversal"
            if len(x.edges) == before+1 and before and x.edges[-1][1] != x.edges[before-1][1]:
                return "unconfirmed repair"
        elif not x.edges:
            if len(self.redirects[who]) > 1:
                return "redirect without traversal"
            if alarm or who in self.fresh or self.time-x.opened >= PULSE:
                return NO_STEP
            return "new"
        return "walking"

    def frame(self, block, current, segments, trips, visits):
        self.problems = []
        ms, count, alarm = self.seal(block)
        states = self.roster(block)
        need(count == len(current), "unmatched count")
        missing = self.positions(block, current, states)
        self.services(block, visits)
        self.retire(segments, current, block)
        for actor, seg in current.items():
            if alarm or actor in self.watched:
                self.watched[actor] = seg.n
        kinds = {}
        for who, x in current.items():
            status = self.holder(x, trips.get(who), states[who], alarm)
            if status not in ("new", "walking", "arrived"):
                self.issue(status, who)
            kinds[who] = status
        if self.first is not None and self.stop is None:
            self.stop = self.first
        if missing and self.stop is None:
            self.stop = (len(self.pulses), missing[0], "missing current identity witness")
        self.live = dict(current)
        self.fresh = {who for who, label in kinds.items() if label == "new"}
        if self.done and (self.watched or self.fresh):
            self.issue("unclosed pressure episode")
            if self.stop is None:
                self.stop = self.first
        self.pulses.append(dict(ms=ms, count=count, alarms=alarm, status=kinds, missing=missing,
                                faults=self.problems, blocked=self.stop is not None, watched=dict(self.watched)))

    def replay(self, records):
        """Latch the first stop. Continue parsing only for retrospective diagnostics."""
        try:
            need(__debug__, "assertions disabled")
            log = [line.split("\t") for line in records]
            period(log, False, self.frame)
            need(log and log[-1][1] == "flush", "truncated block")
            need(self.pulses and next(self.counters, None) is None, "missing peer block")
        except (Invalid, ValueError, TypeError, AttributeError, KeyError, IndexError, StopIteration, AssertionError) as ex:
            if self.stop is None:
                self.stop = (len(self.pulses), 0, str(ex) or "malformed or incomplete evidence")
            self.invalid = str(ex) or "malformed or incomplete evidence"
        return self
