"""Offline decision boundary. No runner, server callback, file writer or authority over P14.

The caller must offer only the newly appended bytes, while it still holds the
identified publication. The clock is producer-relative monotonic milliseconds.
A missing hold, a late reply or an unchanged past-due prefix stops the model.
"""
from collections import deque
from hashlib import sha256
import re
import time

from check_walks import Cursor, period
from lab import fields, sustained_growth
from reservation_watch import PEOPLE, PULSE, Invalid, Watch, need, growing


# Single four-person work boot, through 480 seconds plus the terminal report.
LIMIT = 480000 // PULSE + 1
BYTES = (2048, 256, 65536, 65536)
LINES = (1, 1, 1024, 4096)
COLUMNS = ("waiting", "routes")


def binding(boot, ordinal, chunks):
    """Exact four appends in file order, including line endings. Never derive the expected digest at the reader."""
    need(len(chunks) == 4 and all(type(b) is bytes and len(b) <= n for b, n in zip(chunks, BYTES)),
         "invalid channel extent")
    checksum = sha256(f"{boot}\t{ordinal}\n".encode("ascii"))
    for data in chunks:
        checksum.update(len(data).to_bytes(4, "little"))
        checksum.update(data)
    return checksum.hexdigest()


class Pending:
    """Reference producer rule. No action, including normal end/save, is available on an invalid reply."""
    def __init__(self, boot, ordinal, digest, elapsed, utc, expiry, terminal):
        self.identity = (boot, ordinal, digest)
        self.elapsed, self.utc, self.expiry = elapsed, utc, expiry
        self.allowed = ("CLOSED",) if terminal else (("OPEN",) if ordinal == 0 else ("CLEAR", "WATCH"))
        self.used = False

    def take(self, reply, now):
        if self.used:
            return "STOP"
        self.used = True
        try:
            need(type(reply) is tuple and len(reply) == 5 and reply[:3] == self.identity and
                 type(reply[1]) is int and reply[3] in self.allowed and type(reply[4]) is int and
                 reply[4] == self.expiry, "mismatched reply")
            # This read belongs at release on the sender, after all reply transport.
            elapsed, utc = now()
            need(type(elapsed) is int and type(utc) is int and self.elapsed <= elapsed < self.elapsed+PULSE and
                 0 < self.utc <= utc and (not self.expiry or utc < self.expiry), "stale receipt")
            return reply[3]
        except Exception:
            return "STOP"


class Stream:
    """Same route decoder and Watch as the archive. No log prefix or retired trip is kept."""
    def __init__(self):
        self.cursor = Cursor()
        self.watch = Watch(())

    def frame(self, counter, block):
        w, at = self.watch, self.cursor
        need(__debug__ and at.cut < LIMIT and not w.done, "outside verified horizon")
        need(len(block) <= LINES[2], "large event block")
        w.last_segment = len(w.live)
        w.counters = iter([counter])
        period(block, False, w.frame, at)
        need(len(w.pulses) == at.cut and next(w.counters, None) is None, "missing decision")
        need(len(at.current) <= PEOPLE and len(at.trips) <= PEOPLE and
             all(len(t["seen"]) <= 4096 for t in at.trips.values()) and
             all(len(x.events) <= 4096 and len(x.edges) <= 4096 for x in at.current.values()),
             "route history bound")
        return w.pulses[-1]


def split(chunk, i):
    need(type(chunk) is bytes and len(chunk) <= BYTES[i] and chunk.endswith(b"\n"), "partial or large append")
    lines = chunk.decode("utf-8-sig").replace("\r\n", "\n").split("\n")[:-1]
    need(0 < len(lines) <= LINES[i] and all(re.fullmatch(r"[\t -~]+", line) for line in lines),
         "invalid publication lines")
    return [line.split("\t") for line in lines]


class Decision:
    """The consumer can issue one decision for a complete held pulse. Never grant on silence."""
    def __init__(self, token, status, locked, monotonic=time.monotonic_ns):
        need(__debug__ and re.fullmatch("[0-9a-f]{24}", token), "expected synthetic boot")
        # Independently supplied anonymous slot count. Never trust the first report to choose it.
        need(type(locked) is int and 0 <= locked <= 1500, "expected locked slots")
        self.locked = locked
        self.token = token
        self.status = status
        self.monotonic = monotonic
        self.accepted = self.checked = monotonic()
        self.stream = Stream()
        self.reports = deque(maxlen=13)
        self.sequence = -1
        self.when = self.last_check = self.utc = 0
        self.failed = None
        self.closed = False
        self.alarms = []
        self.digest = self.reply = None

    def check(self, ordinal):
        # No matching pending decision if the controller has already exited,
        # moved on, changed boot or failed to supply an independent clock.
        pending = self.status()
        need(pending is not None, "producer absent")
        token, number, now, utc, digest = pending
        need(token == self.token and type(number) is int and ordinal == number, "publication no longer held")
        need(digest == self.digest, "publication content changed")
        need(type(now) is int and now >= self.last_check, "invalid deadline clock")
        need(type(utc) is int and 0 < utc and utc >= self.utc, "invalid owner clock")
        self.last_check, self.utc = now, utc
        return now

    def watchdog(self):
        # No data from a frozen producer may reset the independent consumer clock.
        current = self.monotonic()
        need(type(current) is int and self.checked <= current < self.accepted+2*PULSE*1000000,
             "reader stalled")
        self.checked = current
        return current

    def poll(self, chunks):
        """One append per channel in process, counter, Town, slice order. No catch-up authorizations."""
        self.reply = None
        if self.failed is not None:
            return "STOP"
        try:
            entered = self.watchdog()
            need(not self.closed and len(chunks) == 4 and all(type(b) is bytes for b in chunks), "invalid handoff")
            if not any(chunks):
                now = self.check(self.sequence)
                self.watchdog()
                need(now-self.when < 2*PULSE, "stale publication")
                return "IDLE"
            ordinal = self.sequence+1
            self.digest = binding(self.token, ordinal, chunks)
            seen = self.check(ordinal)
            need(seen-self.when < 2*PULSE, "missed publication deadline")
            outcome, stamp = self.consume(ordinal, chunks)
            need(stamp <= seen and self.check(ordinal)-stamp < PULSE, "decision expired")
            w = self.stream.watch
            need(self.utc >= max([w.utc, *w.spot_time.values()]), "decision predates census")
            need(all(self.utc < expiry for expiry in w.until.values()), "expired at decision")
            finished = self.watchdog()
            need(finished-entered < PULSE*1000000, "slow consumer")
            self.accepted = finished
            self.when, self.sequence = stamp, ordinal
            self.closed = outcome == "CLOSED"
            self.reply = (self.token, ordinal, self.digest, outcome, min(w.until.values(), default=0))
            return outcome
        except Exception as exc:
            # The first failed publication cannot become eligible on a later poll.
            self.failed = (self.sequence+1, str(exc) if isinstance(exc, (Invalid, RuntimeError))
                           else type(exc).__name__)
            return "STOP"

    def consume(self, ordinal, chunks):
        token = [self.token, str(ordinal)]
        report, = split(chunks[0], 0)
        need(len(report) == len(fields)+5 and report[-5:-3] == token and report[-1] == "1"
             and all(c.isdecimal() for c in report[-3:-1]) and int(report[-3]) >= int(report[-2]),
             "process identity")
        row = dict(zip(fields, report))
        need(row["healthy"] == "True" and all(v.isdecimal() for k, v in row.items()
             if k not in ("kind", "healthy")), "invalid health record")
        values = {k: int(v) for k, v in row.items() if k not in ("kind", "healthy")}
        stamp = values["ms"]
        need(not any(values[k] for k in ("carry", "clients", "saves")) and values["accounts"] == self.locked and
             values["bodies"] == values["residents"] == PEOPLE, "unsafe work report")
        self.reports.append(values)
        for key in ("queue", "handles"):
            sustained_growth(list(self.reports), key, key, True)
        if ordinal == 0:
            need(row["kind"] == "started" and not any(chunks[1:]), "missing opening")
            return "OPEN", stamp
        need(self.when < stamp < self.when+2*PULSE and row["kind"] in ("pulse", "end"), "process gap")
        q, = split(chunks[1], 1)
        need(len(q) == 6 and q[-2:] == token and all(v.isdecimal() for v in q[:-2]), "counter identity")
        counter = list(map(int, q[:-2]))
        w = self.stream.watch
        window = [*w.window, counter]
        for index, column in enumerate(COLUMNS, 1):
            sustained_growth(window, index, column, True)
        alarm = growing(window, 3)
        if alarm:
            self.alarms.append((ordinal, tuple(alarm)))
        block = split(chunks[2], 2)
        ticks = split(chunks[3], 3)
        seal = block[-1]
        need(len(seal) == 9 and seal[-2:] == token and seal[6] == str(len(block)-1)
             and seal[5] == str(row["kind"] == "end") and seal[4] == str(values["loops"])
             and len(ticks) == values["loops"] and all(len(t) == 1 and t[0].isdecimal() for t in ticks),
             "unsealed decision")
        block[-1] = seal[:6]
        pulse = self.stream.frame(counter, block)
        need(pulse["alarms"] == alarm, "missed pressure window")
        if w.stop:
            raise Invalid(w.stop[2])
        if w.done:
            need(w.verdict == "CLEAR" and not w.watched and not w.fresh, "unfinished final decision")
            return "CLOSED", stamp
        # The exposed cohort follows the original claims through release or expiry,
        # even after the raw total falls. Only the original runner owns enforcement.
        return w.verdict, stamp
