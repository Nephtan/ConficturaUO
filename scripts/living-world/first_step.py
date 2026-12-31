"""Host side of M4-67. Input is the unedited Town stream, never the native verdict."""
from collections import deque
from dataclasses import dataclass
from itertools import combinations


def require(test, why):
    if not test:
        raise ValueError(why)


def rises(history, key):
    return tuple(s for s in (1, 3) if len(history) > 4*s and
                 all(history[-1-i*s][key] > history[-1-(i+1)*s][key] for i in range(4)))


def point(row, i):
    return tuple(map(int, row[i:i+4]))


@dataclass
class Claim:
    number: int
    opened: int
    epoch: int
    goal: tuple
    here: tuple
    until: int
    stepped: int = -1
    arrival: int = -1
    redirected: bool = False
    uncertain: bool = False


class FirstStep:
    """One machine for a boot. The single exception can only occur during growth."""
    def __init__(self, work):
        self.work = work
        self.history = deque(maxlen=13)
        self.people = {}
        self.claims = {}
        self.wait = {}
        self.sequence = 0
        self.used = False
        self.previous = -1
        self.stopped = False
        self.finished = False
        self.error = ""

    def inventory(self, rows, q, end):
        cut, waiting, routes, count = q
        stamp = "end" if end else "pulse"
        states = [r for r in rows if r[1] == "state" and r[3] == stamp]
        actors = {int(r[2]):r for r in states}
        names = {k:r[4] for k,r in actors.items()}
        queues, = (r for r in rows if r[1] == "queues")
        require(len(actors) == len(states) == int(queues[5]) <= 25 and
                all(len(v) == 32 for v in states) and self.people.items() <= names.items() and
                sorted(names.values()) == sorted("lw-%d" % i for i in range(len(states))) and
                all(k > 0 for k in actors), "roster")
        require(self.previous < cut and min(waiting, routes, count) >= 0 and
                int(queues[0]) <= cut and list(map(int, queues[2:5])) == q[1:] and
                queues[6:] == [str(not self.work and not states), "0", "True", "False"], "census")
        self.people = names
        seen, retired = set(), set()
        pair = None
        opened = -1
        clock = self.previous
        for r in rows:
            at, kind = int(r[0]), r[1]
            require(clock <= at, "event order")
            clock = at
            if pair:
                require((kind, r[2], r[3]) == pair, "missing paired event")
                pair = None
            elif kind == "owner" or kind == "spot" and r[3] in ("claim", "renew"):
                raise ValueError("orphan witness")
            if kind not in ("lease", "spot", "owner", "walk", "leg"):
                continue
            who = int(r[2])
            tag = r[3]
            require(who in actors and at <= cut, "unregistered claimant")
            c = self.claims.get(who)
            if kind == "lease":
                require(len(r) == 5 and tag in ("claim","renew","release","expire") and
                        (c is None) == (tag == "claim"), "acquisition")
                if tag in ("release", "expire"):
                    retired.add(c.number)
                    del self.claims[who]
                else:
                    pair = ("spot", r[2], tag)
                    opened = at
                require(int(r[4]) == len(self.claims) + (tag == "claim"), "lease count")
            elif kind == "spot" and tag != "visit":
                require(len(r) == 15 and tag in ("claim","renew","held","redirect"), "spot")
                epoch, until, now = int(r[4]), int(r[9]), int(r[10])
                goal, here = point(r, 5), point(r, 11)
                require(epoch >= 0 and goal[0] == here[0] and 0 < now < until, "invalid spot")
                if tag == "claim":
                    self.sequence += 1
                    c = self.claims[who] = Claim(self.sequence, opened, epoch, goal, here, until)
                require(c.epoch == epoch and c.here == here, "unobserved movement")
                if tag == "redirect":
                    c.redirected = True
                    c.goal = goal
                    c.stepped = c.arrival = -1
                elif tag == "renew":
                    require(until >= c.until, "renewal clock")
                    c.until = until
                require(until == c.until and goal == c.goal, "unobserved change")
                if tag == "held":
                    require(who not in seen and actors[who][12] == "True" and
                            point(actors[who],8) == here, "unbound holder")
                    pair = ("owner", r[2], names[who])
                    seen.add(who)
            elif kind == "owner":
                require(len(r) == 6 and int(r[4]) == c.epoch and r[5] == "True", "identity")
            elif kind == "leg" and tag == "arrived" and c:
                require(len(r) == 18 and int(r[4]) == c.epoch and
                        point(r,8) == c.here == c.goal and tuple(map(int,r[12:15])) == c.goal[1:], "arrival")
                c.arrival = at
            elif kind == "walk" and c:
                require(len(r) == 26 and int(r[3]) == c.epoch and c.arrival < 0 and
                        c.here == point(r,10) and tuple(map(int,r[17:20])) == c.goal[1:], "wrong leg")
                after = point(r,21)
                adjacent = after[0] == c.here[0] and max(abs(a-b) for a,b in zip(after[1:3], c.here[1:3])) == 1
                if (r[9] == r[20] == r[25] == "True" and adjacent and min(int(r[7]),int(r[8])) > 0
                        and tuple(map(int,r[14:17])) == after[1:]):
                    c.stepped = at
                else:
                    c.uncertain = True
                c.here = after
        require(not pair and len(seen) == count and seen == self.claims.keys(), "incomplete ownership")
        for a,b in combinations(self.claims.values(),2):
            require(a.goal[:3] != b.goal[:3] or abs(a.goal[3] - b.goal[3]) >= 16, "collision")
        return actors, retired

    def report(self, rows, q, end=False, other=False):
        """Return a single verdict, including an actual veto on malformed evidence."""
        try:
            require(not self.stopped and not self.finished and not other, "other stop")
            actors, retired = self.inventory(rows, q, end)
            self.history.append(q)
            self.finished = end
            require(not rises(self.history, 1) and not rises(self.history, 2), "other growth")
            rising = rises(self.history, 3)
            result = "NORMAL"
            if rising or self.wait:
                require(self.work and not end and self.previous >= 0 and q[0]-self.previous < 10000,
                        "not an ordinary work pulse")
                require(not rising or not self.used and len(rising) == 1, "another rise")
                fresh = {}
                for who, c in self.claims.items():
                    require(not c.uncertain, "unverified path")
                    moving = actors[who][24]
                    if c.arrival >= 0:
                        require(c.goal == c.here and moving == "False" and q[0]-c.arrival < 15000, "stale arrival")
                        continue
                    require(moving == "True", "absent trip")
                    if c.stepped > self.previous:
                        continue
                    require(c.stepped < 0 and not c.redirected and c.opened > self.previous and
                            0 <= q[0]-c.opened < 5000, "stalled holder")
                    fresh[who] = c.number
                if rising:
                    require(fresh, "no eligible first step")
                    self.wait = fresh
                    self.used = True
                    result = "PENDING"
                else:
                    for who, number in self.wait.items():
                        if number not in retired:
                            require(self.claims[who].number == number and fresh.get(who) != number, "unresolved")
                    self.wait = {}
                    result = "RESOLVED"
            self.previous = q[0]
            return result
        except (ValueError, IndexError, TypeError, AttributeError, KeyError) as exc:
            self.error = str(exc)[:60]
            self.stopped = True
            return "STOP"

    @property
    def keys(self):
        return ",".join("%d/%d" % item for item in sorted(self.wait.items())) or "-"
