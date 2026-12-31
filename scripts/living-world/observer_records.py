"""Bounded, sequence-checked observer records. Contains no launcher or secret input."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zlib

import observer_policy as policy


class Fault(RuntimeError):
    def __init__(self, code, verified=False):
        super().__init__(code)
        self.code, self.verified = code, verified


def need(ok, code, verified=False):
    if not ok:
        raise Fault(code, verified)


def encode(value):
    return json.dumps(value, allow_nan=False, separators=(",", ":"), sort_keys=True).encode("ascii")


def digest(data):
    return hashlib.sha256(data).digest()


def fingerprint(file):
    with Path(file).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class Journal:
    SIZE = sum(n*w for n, w in policy.SLOTS.values())

    def __init__(self, path, tag):
        self.path, self.tag = Path(path), tag
        self.stream = self.path.open("x+b", buffering=0)
        self.stream.truncate(self.SIZE)
        self.next, self.last = Counter(), {}
        self.sealed = False

    def add(self, name, entry):
        n = self.next[name]
        raw = zlib.compress(encode(entry), 1)
        start = policy.slot(name, n, 44+len(raw))
        need(start is not None and not self.sealed, "journal-bound")
        header = struct.pack("<QI", n, len(raw))
        check = digest((self.tag+name).encode()+header+raw)
        size = policy.SLOTS[name][1]
        self.stream.seek(start)
        need(self.stream.write((header+check+raw).ljust(size, b"\0")) == size, "journal-write")
        self.last[start] = check
        self.next[name] = n+1
        need(self.read(name, n) == entry, "journal-readback")

    def read(self, name, serial):
        pos = policy.slot(name, serial, 1)
        self.stream.seek(pos)
        block = self.stream.read(policy.SLOTS[name][1])
        n, length = struct.unpack_from("<QI", block)
        raw = block[44:44+length]
        need(n == serial and len(raw) == length and
             digest((self.tag+name).encode()+block[:12]+raw) == block[12:44] == self.last[pos]
             and not any(block[44+length:]), "journal-modified")
        return json.loads(zlib.decompress(raw))

    def verify(self):
        for name, total in self.next.items():
            for n in range(max(0, total-policy.SLOTS[name][0]), total):
                self.read(name, n)
        need(self.path.stat().st_size == self.SIZE, "journal-size")

    def seal(self, terminal):
        self.verify()
        self.add("terminal", terminal)
        self.stream.flush()
        self.stream.close()
        self.sealed = True
        return dict(session=self.tag, digest=fingerprint(self.path), sizes=dict(self.next), size=self.SIZE)


def read_record(path, tag, name, serial):
    """Reopen a retained slot with no dependency on supervisor memory."""
    pos = policy.slot(name, serial, 1)
    need(pos is not None, "slot")
    with Path(path).open("rb") as f:
        f.seek(pos)
        block = f.read(policy.SLOTS[name][1])
    n, length = struct.unpack_from("<QI", block)
    raw = block[44:44+length]
    need(n == serial and len(raw) == length and
         digest((tag+name).encode()+block[:12]+raw) == block[12:44] and not any(block[44+length:]), "slot-digest")
    return json.loads(zlib.decompress(raw))


class Inbox:
    """Fixed ring of 8192-byte frames. Publish the high-water mark last."""
    capacity = 32

    def __init__(self, path, tag, key):
        self.path, self.tag, self.key = path, tag, key
        self.next = self.last = 0
        self.stream = None

    def poll(self, now):
        if not self.stream:
            if not self.path.is_file():
                return
            self.stream = self.path.open("rb", buffering=0)
        f = self.stream
        f.seek(0)
        high, = struct.unpack("<q", f.read(8))
        need(0 <= high-self.next <= self.capacity, "communication-loss")
        while self.next < high:
            f.seek(8+8192*(self.next % self.capacity))
            length, = struct.unpack("<i", f.read(4))
            need(0 < length <= 8192-36, "frame-size")
            wanted, raw = f.read(32), f.read(length)
            need(len(raw) == length and digest(raw) == wanted, "frame-digest")
            tag, pid, birth, n, stamp, kind, data = raw.decode("ascii").split("|", 6)
            need(tag == self.tag and (int(pid), int(birth)) == self.key and int(n) == self.next and
                 self.last <= int(stamp) <= now(), "frame-source")
            self.next += 1
            self.last = int(stamp)
            yield kind, self.last, data

    def close(self):
        if self.stream:
            self.stream.close()
            self.stream = None


def numbers(text, length, *, signed=False):
    result = list(map(int, text.split()))
    need(len(result) == length and (signed or all(v >= 0 for v in result)), "schema")
    return result


def sparse(text, limit):
    row = {}
    for part in text.rstrip(",").split(",") if text else []:
        index, value = map(int, part.split(":"))
        need(0 <= index < limit and value > 0 and str(index) not in row, "metric")
        row[str(index)] = value
    return row


class Census:
    @property
    def live(self):
        return self.prior[18]

    def __init__(self):
        self.prior = None
        self.outstanding, self.when = {}, 0
        self.workers = set()
        self.ports = ()
        self.finished = False
        self.max_pending = 0

    def accept(self, row, final=False, *, interval=None):
        parts = row.split(" ")
        need(len(parts) == 33 and not self.finished, "ownership-fields")
        values = list(map(int, parts[:29]))
        need(min(values) >= 0, "ownership-counts")
        (issues, posted, callbacks, ended, exits, canceled, accepts, incoming, outgoing, wanted, delivered, eof,
         bound, closed, retired, accepted, pump, disposed, instances, grams, view, timer, draining, queued, released,
         opened, drained, discarded, dropped) = values
        if self.prior:
            for i in (*range(15), *range(23, 29)):
                need(values[i] >= self.prior[i], "operation-regression")
        at = int(parts[29])
        need(at >= self.when and (interval is None or interval[0] <= at <= interval[1]), "ownership-time")
        ports = tuple(map(int, parts[30].split(","))) if parts[30] else ()
        need(len(ports) == accepts <= 2 and ports[:len(self.ports)] == self.ports and
             all(0 < p < 65536 for p in ports), "socket-generations")
        self.ports = ports
        operations = [numbers(s.replace(":", " "), 9) for s in parts[31].split(",") if s]
        seen = {}
        for op in operations:
            i, k, phase, owner, began, called, size, returned, left = op
            need(1 <= i <= issues and i not in seen and k < 3 and phase < 3 and
                 (0 < owner <= accepts if k else owner == 0) and (size > 0 if k else size == 0) and
                 0 < began <= at and (began <= called <= at if phase else called == 0) and
                 returned <= 1 and left <= 1 and (not left or phase == 2 and not returned), "operation-order")
            if self.prior and i <= self.prior[0]:
                prev = self.outstanding.get(i)
                need(prev and (prev[1], prev[3], prev[4], prev[6]) == (k, owner, began, size) and
                     prev[2] <= phase and (not prev[5] or prev[5] == called) and
                     returned >= prev[7] and left >= prev[8], "operation-rebound")
            need((k != 2 and returned or at-began < 20000) and (not called or at-called < 20000),
                 "operation-deadline", True)
            seen[i] = op
        self.outstanding, self.when = seen, at
        pending = sum(op[2] != 2 for op in operations)
        need(issues == ended + pending and issues-posted == sum(not op[7] for op in operations) and
             exits <= ended <= callbacks <= issues and
             callbacks-exits == sum(bool(op[5]) and not op[8] for op in operations) and
             ended-exits == sum(op[2] == 2 and not op[8] for op in operations) and
             wanted-delivered == sum(op[6] for op in operations if op[1] == 2 and op[2] < 2) and
             ended == canceled+accepts+incoming+outgoing and delivered <= wanted and
             accepted <= accepts and retired <= closed <= accepts and instances == bound-retired and
             queued == released+discarded+grams and opened == drained+dropped+view, "io-reconciliation", True)
        self.max_pending = max(self.max_pending, pending)
        for part in parts[32].split(","):
            if part:
                ident = tuple(numbers(part.replace(":", " "), 3))
                need(min(ident) > 0, "thread-id")
                self.workers.add(ident)
        need(len(self.workers) <= 512, "worker-bound")
        if final:
            need(accepts > 0 and accepts == bound == closed == retired == eof and
                 issues == posted == callbacks == ended == exits and canceled == 1 and wanted == delivered and
                 not (operations or accepted or pump or disposed or instances or grams or view or timer or
                      draining or discarded or dropped), "unretired-operations", True)
            self.finished = True
        self.prior = values
        return [values, at, operations]


def types(cut, birth):
    """PSS supplies no file object class. Leave unsupported kinds in unknown, never infer closure."""
    seen = {}
    for tid, created, flags in cut["threads"]:
        need(tid not in seen and created >= birth and flags in (0, 1), "thread-generation")
        seen[tid] = (created, flags)
    held = Counter()
    buckets = [0]*6  # event, thread, positively identified file, semaphore, other, unknown
    ids = set()
    for slot, kind, flags, link in cut["handles"]:
        need(slot not in ids and not flags & 2, "typed-handle")
        ids.add(slot)
        if kind == 2:
            need(flags & 8 and link in seen, "thread-link")
            held[link] += 1
        buckets[{4: 0, 2: 1, 6: 3, 1: 4, 3: 4, 5: 4}.get(kind, 5)] += 1
    threads = [[tid, info[0], info[1], held[tid]] for tid, info in sorted(seen.items())]
    return tuple(buckets), threads


class Pilot:
    """A compact independent ledger from login. A pilot can never retry a missing cut."""
    def __init__(self, journal, take):
        self.journal, self.take = journal, take
        self.login = self.end = self.disconnect = self.pending = None
        self.rows, self.cuts, self.retired = [], [], []
        self.baseline = None
        self.threads = {}
        self.notes = set()

    def open(self, ms, gc):
        need(self.login is None and ms > 0 and gc >= 0, "second-login", True)
        self.login = ms
        self.rows.append((0, 0, gc))
        self.journal.add("pilot", dict(ledger=[0, 0, gc]))

    def report(self, meter, clock, observed):
        if not self.login or self.end or self.disconnect:
            return
        when = meter.ms - self.login
        number = len(self.rows)
        need(0 < when-self.rows[-1][1] < 20000, "ledger-clock")
        delta = meter.gc2-self.rows[-1][2]
        need(delta >= 0, "counter-backwards")
        current = (number, when, meter.gc2)
        self.rows.append(current)
        record = dict(ledger=list(current), h=meter.handles, raw=observed)
        if delta > 1:
            self.notes.add("collection-gap")
        if delta and when >= 120000:
            if self.pending is not None:
                self.notes.add("overlapping-collection")
            self.pending = when
        if self.pending is not None and when >= self.pending+30000:
            before, capture, after, counts, workers = self.take(number)
            elapsed = capture-self.login
            marker = (self.pending, when, elapsed, before, counts, after)
            self.cuts.append(marker)
            if before != after or sum(counts) != before:
                self.notes.add("unbracketed")
            if not when <= elapsed < self.pending+40000:
                self.notes.add("capture-time")
            if len(self.cuts) > 1 and self.pending <= self.cuts[-2][2]:
                self.notes.add("collection-during-capture")
            at = []
            for tid, born, terminated, references in workers:
                identity = (tid, born)
                if identity not in self.threads:
                    self.threads[identity] = len(self.threads)
                n = self.threads[identity]
                at.append([n, terminated, references])
            need(len(self.threads) <= 512, "thread-ledger")
            self.retired.append(sum(w[2] for w in at if w[1]))
            # Each cut can exceed a single ledger slot. Keep the full worker generations
            # in the terminal dictionary, with the compact membership list on this pulse.
            record.update(cut=list(marker[:4])+[list(counts), after], threads=at,
                          readCost=clock()-capture)
            self.pending = None
        self.journal.add("pilot", record)

    def eligible(self, opening):
        if not self.disconnect or not self.end or not self.login:
            return False
        # No increase in references to terminated threads over the first aligned census.
        return (not self.notes and self.pending is None and len(self.retired) >= 2 and
                max(self.retired) == self.retired[0] and
                policy.comparable(opening, self.end-self.login, self.rows, self.cuts))


class Stream:
    resident_count = 4
    activity_size = 48
    model_type = policy.Observer
    census_type = Census
    login_transports = 1
    expected_accounts = 1

    def __init__(self, journal, pilot, server):
        self.book, self.pilot = journal, pilot
        self.model, self.census = self.model_type(server), self.census_type()
        self.started = self.configured = self.setup = self.settled = False
        self.opening = self.last = self.first_exit = self.zero = self.settle_time = None
        self.reason = None
        self.roles = []
        self.service = [0, 0, 0]
        self.minutes = None
        self.events = []
        self.totals, self.activity, self.actions = Counter(), Counter(), Counter()
        self.warnings = []
        self.faults = []

    def begin_close(self, reason, stamp):
        need(reason in ("owner-close", "disconnect", "validation-limit") and not self.first_exit and
             self.pilot.login and stamp >= self.pilot.login, "close-signal")
        self.first_exit, self.reason = stamp, reason
        self.pilot.end = stamp

    def feed(self, kind, stamp, raw, facts, now, extra):
        need(not self.settled and (self.configured or kind == "configured"), "stream-order")
        if kind == "configured":
            need(not self.configured and raw == "1", "script-initialization")
            self.configured = True
        elif kind == "setup":
            ids = numbers(raw.replace(",", " "), self.resident_count)
            need(not self.setup and len(set(ids)) == self.resident_count and min(ids) > 0, "residents")
            self.roles, self.setup = ids, True
        elif kind == "login":
            ms, gc = numbers(raw, 2)
            need(self.started and self.last <= ms <= stamp and not self.first_exit, "login-order")
            self.pilot.open(ms, gc)
        elif kind == "freeze":
            when, reason = raw.split()
            need(int(when) <= stamp, "close-clock")
            self.begin_close(reason, int(when))
        elif kind == "disconnect":
            need(self.first_exit and not self.pilot.disconnect and self.first_exit <= int(raw) <= stamp,
                 "disconnect-clock")
            self.pilot.disconnect = int(raw)
        elif kind == "empty":
            need(self.pilot.disconnect and not self.zero and self.pilot.disconnect <= int(raw) <= stamp, "zero-clock")
            self.zero = int(raw)
        elif kind == "settled":
            status, io = raw.split("|")
            end, login, start, lost, zero, through = status.split()
            need(self.zero and end == self.reason and list(map(int, [login, start, lost, zero])) ==
                 [self.pilot.login, self.first_exit, self.pilot.disconnect, self.zero] and
                 self.zero+6000 <= int(through) <= stamp and stamp-self.first_exit <= 20000, "settle-clock")
            self.census.accept(io, final=True, interval=(int(through), stamp))
            self.settled, self.settle_time = True, int(through)
        elif kind == "decision":
            actor, label, *point = raw.split()
            need(self.started and actor in {str(i) for i in range(self.resident_count)}
                 and len(point) == 4 and len(label) < 24 and
                 label.replace("-", "").isalpha(), "decision-label")
            self.actions[label] += 1
            self.book.add("actor"+actor, [stamp, label, *map(int, point)])
            return
        elif kind == "minute":
            minute, tail, stats, act = raw.split("|")
            need(tail in ("0", "1") and (self.minutes is None or self.minutes+1 == int(minute)), "minute")
            self.minutes = int(minute)
            metrics = sparse(stats, 192)
            staff = sparse(act, self.activity_size)
            self.totals.update(metrics)
            self.activity.update(staff)
            self.book.add("minutes", [stamp, int(minute), int(tail), metrics, staff])
            return
        elif kind == "pulse":
            self.process(stamp, raw, facts, now, extra)
            return
        else:
            raise Fault("event-schema")
        self.events.append([kind, stamp])
        need(len(self.events) <= 8, "event-overflow")

    @classmethod
    def town(cls, n, w, r, s, mobiles):
        allowed = set("0123456789A"[:cls.resident_count])
        need(all(len(v) <= cls.resident_count and not set(v)-allowed for v in (w, r, s)) and
             len(w) == len(set(w)) and len(s) == len(set(s)) and (n or not w+r+s), "queue-source")
        return (len(w), len(r), len(s)) if n else None

    def expected_pause(self, login, closing):
        return int(not login or bool(closing))

    def process(self, stamp, raw, facts, now, extra):
        numbers_, w, r, s, io, cause = raw.split("|")
        data = numbers(numbers_, 31, signed=True)
        n, *values = data
        need(self.setup and self.last is None or self.started, "premature-pulse")
        need(all(0 <= i or k == 21 and i == -1 for k, i in enumerate(data)), "negative-counter")
        meter = policy.Meter(*values[:9])
        need(stamp >= meter.ms, "pulse-clock")
        late = now()-meter.ms >= 20000 or facts.get("supervisor") is None
        town = self.town(n, w, r, s, data[30])
        census = self.census.accept(io, interval=(meter.ms, stamp))
        login, closing, lost, cap, accounts, bodies, pause = data[22:29]
        live = self.census.live
        expected = (self.pilot.login or 0, self.first_exit or 0, self.pilot.disconnect or 0)
        checks = dict(facts)
        if late:
            checks["supervisor"] = None
        checks.update(ownership=True, queue_census=True, service=True, log_integrity=True,
                      roster=((login, closing, lost) == expected and cap > 0 and
                              accounts == self.expected_accounts and bodies == self.resident_count and
                              pause == self.expected_pause(login, closing) and live <= self.login_transports and
                              (not login or live == int(not lost)) and (n != 0 or live == 0)))
        verdict = self.model.pulse(self.model.server, n, meter, town, checks)
        if not self.started:
            self.opening, self.started = meter.handles, True
        flags = sum(1 if k == 1 else 2 for k in self.model.counts.flags)
        floor = self.model.counts.floors[-1] if self.model.counts.floors else -1
        self.last = meter.ms
        self.service[0] += meter.loops
        self.service[1] += data[10]
        self.service[2] = max(self.service[2], data[11])
        if flags:
            self.warnings = (self.warnings + [[n, flags]])[-120:]
        self.book.add("health", [data, w, r, s, census, extra, cause])
        if verdict.state != policy.State.NORMAL or cause:
            self.faults = list(dict.fromkeys(list(verdict.why) + (cause.split(",") if cause else []) +
                                             (["late-pulse"] if late else [])))
            raise Fault("pulse-stop", verdict.state == policy.State.UNHEALTHY)
        need(flags == data[20] and floor == data[21], "policy-disagreement")
        self.pilot.report(meter, now, flags)

    def terminal(self):
        return dict(events=self.events, roles=self.roles, counts=self.model.ordinal,
                    service=self.service, floors=list(self.model.counts.floors),
                    originalHandleWarnings=self.model.counts.crossings, windows=self.model.counts.windows,
                    lastWarnings=self.warnings, stopped=self.faults, last=self.last,
                    totals=dict(self.totals), activity=dict(self.activity), decisions=dict(self.actions),
                    lastOwnership=self.census.prior, maxPending=self.census.max_pending,
                    callbackGenerations=[list(w) for w in sorted(self.census.workers)],
                    threadGenerations=[list(pair) for pair in self.pilot.threads],
                    collectionNotes=sorted(self.pilot.notes), retiredRefs=self.pilot.retired,
                    login=self.pilot.login, firstExit=self.first_exit, lost=self.pilot.disconnect,
                    empty=self.zero, settled=self.settle_time, observedClose=self.reason)
