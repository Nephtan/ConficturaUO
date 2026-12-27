"""No server. Check the proposed decision boundary against sent prefixes, never repaired histories."""
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from check_passive import rebuild
from check_publications import report
from check_reservations import SAVED, CUT, controls, Four
from check_scale import read
from check_town import times
from lab import fields
from reservation_handoff import Decision, Stream, PULSE, Pending, binding
from reservation_watch import Watch, Invalid

ROOT = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"
TOKEN = "a5"*12
SILENT = (b"",)*4


def blocks(lines):
    rows = []
    for line in lines:
        row = line.split("\t")
        rows.append(row)
        if row[1] == "flush":
            yield rows
            rows = []
    if rows:
        raise Invalid("unterminated")


def compare(counters, log, reference):
    # Retrospective decoder comparison only. Stop verdicts stay latched through later diagnostics.
    s = Stream()
    try:
        for counter, block in zip(counters, blocks(log), strict=True):
            s.frame(counter, block)
    except (Invalid, ValueError, AssertionError, TypeError, IndexError, KeyError, StopIteration):
        assert reference.verdict == "STOP"
        return None
    assert (s.watch.stop, s.watch.pulses, s.watch.behavior, s.watch.verdict) == (
        reference.stop, reference.pulses, reference.behavior, reference.verdict)
    return s


def archive():
    checks = Counter()
    states, duration, remaining, widths = [], [], [], []
    equal_count = equal_bytes = 0
    def contrast(t, w):
        compare(t.q, t.log, w)
        checks[w.verdict] += 1
    assert len(controls(contrast)) == sum(checks.values()) == 99
    for number in SAVED + CUT + (296,):
        data = read(ROOT / f"lw{number}.json.gz")
        b = data["boots"][2 if number == 296 else 1 if number in SAVED else -1]
        w = Watch(b["queues"]).replay(b["town"])
        assert (number == 296) == (w.verdict == "CLEAR")
        last = None
        offset = 0
        for n, block in enumerate(blocks(b["town"]), 1):
            size = int(block[-1][4])
            chunk = encoded([[x] for x in b["ticks"][offset:offset+size]])
            offset += size
            if last and last[0] == size and chunk != last[1]:
                equal_count += 1
                equal_bytes += int(len(chunk) == len(last[1]))
                # These inputs are retained. Only the producer-side commitment is modeled.
                correct = (b"", b"", b"", chunk)
                expected = envelope(TOKEN, n, correct)
                assert binding(TOKEN, n, correct) == expected
                assert binding(TOKEN, n, (b"", b"", b"", last[1])) != expected
            last = size, chunk
        assert offset == len(b["ticks"])
        s = compare(b["queues"], b["town"], w)
        states.append((number, s.cursor.cut, s.cursor.issued))
        if number != 296:
            assert w.stop and w.stop[2] == "missing current identity witness"
            assert b["locked"] == 1486 and all(r["accounts"] == 1486 for r in b["rows"])
            # Independent sizing and cost pass. No owner rows, invented deadlines or live reads.
            decoder = Stream()
            for q, block in zip(b["queues"], blocks(b["town"]), strict=True):
                raw = encoded(block)
                remaining.extend(int(r[9])-int(r[10]) for r in block if r[1:2] == ["spot"] and r[3] == "held")
                widths.append((len(block), len(raw), int(block[-1][4])))
                start = perf_counter_ns()
                decoder.frame(q, [r.decode().split("\t") for r in raw.splitlines()])
                duration.append((perf_counter_ns()-start)/1e6)
            assert decoder.watch.pulses == w.pulses
        if number == 294:
            assert s.cursor.cut == 8 and w.pulses[-1]["alarms"] == (1,)
    assert sum(k for _, k, _ in states[:-1]) == 1603
    assert tuple(max(column) for column in zip(*widths)) == (580, 35785, 198)
    counts = [sum(0 < t <= ms*10000 for t in remaining) for ms in (50, 250, 1000)]
    assert len(remaining) == 3412 and sum(t <= 0 for t in remaining) == 3 and counts == [2, 6, 41]
    assert (equal_count, equal_bytes) == (103, 4)
    print("Distinguished prior slice blocks with equal counts / bytes", equal_count, equal_bytes)
    print("Positive remaining at most 50/250/1000 ms", counts, "offline decode ms", times(duration))
    print("Synthetic cross-check", dict(checks), "archived pulses and issued segments",
          sum(x[1] for x in states), sum(x[2] for x in states))


def encoded(rows):
    return ("\r\n".join("\t".join(map(str, row)) for row in rows)+"\r\n").encode()


def publications(t, slots=0):
    def process(j, kind):
        row = report(j, TOKEN, True, kind).split("\t")
        row[fields.index("accounts")] = str(slots)
        return encoded([row])
    yield (process(0, "started"), b"", b"", b"")
    for j, (block, q) in enumerate(zip(blocks(t.log), t.q, strict=True), 1):
        kind = "pulse" if block[-1][-1] == "False" else "end"
        block[-1].extend((len(block)-1, TOKEN, j))
        yield (process(j, kind), encoded([[*q, TOKEN, j]]),
               encoded(block), b"100\r\n")


class Model:
    """Simulate a pending producer, including the ability to withdraw before a decision returns."""
    def __init__(self, key=TOKEN, locked=0):
        self.key, self.now, self.age = key, 0, 0
        self.pending = -1
        self.digest = None
        self.origin = Four().now()
        self.gate = Decision(key, self.status, locked, lambda: self.age * 1000000)

    def status(self):
        return self.key, self.pending, self.now, self.origin + self.now*10000, self.digest

    def submit(self, publication, sent=None):
        self.pending += 1
        self.now = self.age = int(publication[0].split(b"\t")[1])
        self.digest = envelope(self.key, self.pending, publication if sent is None else sent)
        return self.gate.poll(publication)


def envelope(key, ordinal, parts):
    # Independent synthetic producer. No such commitment was written by lw296.
    import hashlib
    import struct
    payload = b"".join(struct.pack("<I", len(t))+t for t in parts)
    return hashlib.sha256(b"%s\t%d\n" % (key.encode("ascii"), ordinal)+payload).hexdigest()


def episode(stride=1, lead=0, fresh=False):
    t = Four()
    for _ in range(lead):
        t.poll()
    for n in range(4*stride+1):
        if n and n % stride == 0:
            t.claim(n//stride)
        for i in t.goals:
            if not fresh or i != 4:
                t.step(i)
        t.poll()
    return t


def crossing(stride, lead, slots=0):
    t = episode(stride, lead)
    for i in list(t.goals):
        while t.position[i] != t.goals[i]:
            t.step(i)
        t.arrive(i)
    t.poll()
    for i in (2, 4):
        t.close(i)
    t.poll()
    t.poll()
    t.ms += PULSE
    for i in (1, 3):
        assert t.now() >= t.until[i]
        t.close(i, "expire")
    t.poll(end=True)
    events = list(publications(t, slots))
    m = Model(locked=slots)
    first = lead+4*stride+1
    for i, frame in enumerate(events):
        actual = m.submit(frame)
        rows = [x.split(b"\t") for x in frame[2].splitlines()]
        deadline = min((int(r[9]) for r in rows if r[1:2] == [b"spot"] and r[3] == b"held"), default=0)
        issue = Pending(m.key, i, m.digest, m.now, m.status()[3], deadline, i == len(events)-1)
        assert actual != "STOP" and issue.take(m.gate.reply, lambda: (m.now, m.status()[3])) == actual
        assert issue.take(m.gate.reply, lambda: (m.now, m.status()[3])) == "STOP"
        if i < first:
            assert actual == ("OPEN" if not i else "CLEAR"), (i, actual, m.gate.failed)
        elif i < len(events)-1:
            assert actual == "WATCH" and m.gate.alarms[0] == (first, (stride,)), (i, actual, m.gate.failed)
            assert set(m.gate.stream.watch.watched) == ({1, 2, 3, 4} if i < first+2 else {1, 3})
            assert m.gate.poll(SILENT) == "IDLE" and m.gate.stream.watch.watched
        else:
            assert actual == "CLOSED" and not m.gate.stream.watch.watched, m.gate.failed
    # After the last acquisition, a second stride-three window can cross on the same four.
    assert m.gate.alarms == [(first, (stride,))] + ([(first+1, (3,))] if stride == 3 else [])
    return m.gate.alarms, len(events)-1


def reject_at_alarm():
    cases = Counter()
    frames = list(publications(episode(1, 3)))
    assert len(frames) == 9
    def ready():
        m = Model()
        for p in frames[:-1]:
            assert m.submit(p) in ("OPEN", "CLEAR")
        return m
    def rejected(m, result):
        assert result == "STOP", result
        why = m.gate.failed
        assert why[0] == 8 and m.submit(frames[-1]) == "STOP" and m.gate.failed == why
        cases[why[1]] += 1
    for channel in range(4):
        for bad in (b"", frames[-1][channel][:-1], frames[-2][channel], b"x"*65536+b"\n"):
            m = ready()
            if not channel and not bad:
                m.pending += 1
                m.now = m.age = 40010
                result = m.gate.poll((bad, *frames[-1][1:]))
            elif channel == 0 and bad.startswith(b"x"):
                m.pending += 1
                result = m.gate.poll((bad, *frames[-1][1:]))
            else:
                modified = list(frames[-1])
                modified[channel] = bad
                if channel == 3 and bad == frames[-1][channel]:
                    modified[channel] = b"200\r\n"
                result = m.submit(modified, sent=frames[-1])
            rejected(m, result)
    for bad in ("changed boot", "dead", "advanced", "slow", "late", "stale", "frozen", "backward",
                "advertised but missing", "catch up", "expired while deciding"):
        m = ready()
        m.pending += 1
        m.now = m.age = 40010
        value = frames[-1]
        original = m.digest
        m.digest = envelope(m.key, m.pending, value)
        if bad in ("dead", "advanced", "changed boot", "slow", "expired while deciding"):
            def second():
                yield m.status()
                if bad == "dead":
                    yield None
                if bad == "advanced":
                    m.pending += 1
                if bad == "slow":
                    m.age += PULSE
                if bad == "changed boot":
                    m.key = "0"*24
                if bad == "expired while deciding":
                    m.now += PULSE
                yield m.status()
            calls = second()
            m.gate.status = lambda: next(calls)
        elif bad == "late":
            m.now += PULSE
        elif bad == "backward":
            m.now = 3
        elif bad == "catch up":
            value = tuple(b+b for b in value)
        else:
            value = SILENT
            if bad != "advertised but missing":
                m.pending -= 1
                m.digest = original
                assert m.gate.poll(value) == "IDLE"
                if bad == "frozen":
                    m.age += PULSE
                else:
                    m.now += PULSE
        rejected(m, m.gate.poll(value))
    print("Rejections at publication eight with no later repair", sum(cases.values()), dict(cases))


def held_and_other_stops():
    tests = {}
    for name in ("unfinished", "falling stuck", "redirect", "no movement", "no owner", "wrong owner",
                 "renew indefinitely", "reclaimed", "unfinished on arrival"):
        t = episode(1, 3, fresh=name == "no movement")
        if name in ("no owner", "wrong owner"):
            i = next(i for i, v in enumerate(t.log) if "\towner\t4\t" in v)
            if name == "no owner":
                del t.log[i]
            else:
                t.log[i] = t.log[i].replace("lw-3", "lw-0")
        elif name != "no movement":
            for who in (2, 3, 4):
                t.close(who)
            if name == "redirect":
                t.redirect(1, 36)
            if name == "reclaimed":
                t.claim(2)
                t.step(2)
            if name == "unfinished":
                t.step(1)
            elif name == "unfinished on arrival":
                while t.position[1] != t.goals[1]:
                    t.step(1)
                t.arrive(1)
            elif name == "renew indefinitely":
                t.renew(1)
            t.poll(end=name.startswith("unfinished"))
        m = Model()
        for frame in publications(t):
            if m.submit(frame) == "STOP":
                break
        assert m.gate.failed and m.gate.failed[0] in (8, 9), (name, m.gate.failed)
        tests[name] = m.gate.failed
    assert tests["no movement"][1] == "first step unproved", tests
    assert tests["unfinished"][1] == tests["unfinished on arrival"][1] == "unclosed pressure episode"
    assert tests["redirect"][1] == "redirect without traversal"
    assert tests["no owner"][1] == "missing current identity witness"
    assert tests["wrong owner"][1] == "wrong owner or current intent"
    for name in ("reclaimed", "renew indefinitely", "falling stuck"):
        assert tests[name][1] == "no verified traversal", tests
    print("Stopped while evidence or retirement unresolved", tests)

    alarms = 0
    for stride in (1, 3):
        for metric in ("queue", "handles", "waiting", "routes"):
            count = 1+4*stride
            t = Four()
            def value(i):
                return i//stride if not i % stride else 0
            for n in range(count):
                t.poll(waiting=value(n) if metric == "waiting" else 4,
                       pending=value(n) if metric == "routes" else 0, end=n == count-1)
            m = Model()
            for j, p in enumerate(publications(t)):
                if metric in ("queue", "handles"):
                    report_fields = p[0].decode().strip().split("\t")
                    report_fields[fields.index(metric)] = str(value(max(j-1, 0)))
                    p = (encoded([report_fields]), *p[1:])
                verdict = m.submit(p)
                if verdict == "STOP":
                    break
            assert j == count and verdict == "STOP", (stride, metric, m.gate.failed)
            assert m.gate.failed == (j, "Growth of " + metric), m.gate.failed
            alarms += 1
    return alarms


def expiry():
    # Isolate one valid arrival near actual expiry. Do not move the deadline.
    t = Four()
    t.claim(1, 21)
    t.step(1)
    t.arrive(1)
    t.poll()
    t.poll()
    t.poll()
    before = list(publications(t, 1486))
    expiry_utc = t.until[1]
    assert expiry_utc-t.now() == 200*10000
    for delta in (-1, 0, 1):
        m = Model(locked=1486)
        for frame in before[:-1]:
            assert m.submit(frame) in ("OPEN", "CLEAR")
        def transition():
            yield m.status()
            yield m.key, m.pending, m.now+190, expiry_utc+delta, m.digest
        replies = transition()
        m.gate.status = lambda: next(replies)
        verdict = m.submit(before[-1])
        assert verdict == ("CLEAR" if delta < 0 else "STOP"), m.gate.failed
        if delta >= 0:
            assert m.gate.failed == (3, "expired at decision")
        else:
            # Valid by one UTC tick at the reader. Recheck immediately before the producer could resume.
            assert m.gate.reply[4] == expiry_utc
            for tick in (-1, 0, 1):
                issuer = Pending(TOKEN, 3, m.digest, m.now, m.status()[3], expiry_utc, False)
                result = issuer.take(m.gate.reply, lambda: (m.now+190, expiry_utc+tick))
                assert result == ("CLEAR" if tick < 0 else "STOP")
    for declared in (0, 1485, 1487):
        m = Model(locked=declared)
        assert m.submit(before[0]) == "STOP" and m.gate.failed == (0, "unsafe work report")
    m = Model(locked=1486)
    assert m.submit(before[0]) == "OPEN"
    assert m.submit(list(publications(t))[1]) == "STOP"
    print("One tick before, at and after expiry. Four slot-count mismatches rejected")


def transit():
    t = episode(1, 3)
    m = Model()
    for frame in publications(t):
        m.submit(frame)
    reply = m.gate.reply
    assert reply == (TOKEN, 8, m.digest, "WATCH", min(t.until.values()))
    # The reader approved a valid snapshot. The sender has its own fixed deadline.
    def pending():
        return Pending(TOKEN, 8, m.digest, m.now, m.status()[3], min(t.until.values()), False)
    ok = lambda: (m.now+1, m.status()[3]+10000)
    changed = [("0"*24, *reply[1:]), (TOKEN, 7, *reply[2:]), (TOKEN, 8, "0"*64, *reply[3:]),
               (*reply[:3], "CLOSED", reply[4]), (*reply[:4], 0), None]
    for invalid in changed:
        issued = pending()
        assert issued.take(invalid, ok) == issued.take(reply, ok) == "STOP"
    for delay, utc, expected in ((1, reply[4]-1, "WATCH"), (1, reply[4], "STOP"), (1, reply[4]+1, "STOP"),
                                 (PULSE, m.status()[3]+1, "STOP"), (-1, m.status()[3]+1, "STOP"),
                                 (1, m.status()[3]-1, "STOP")):
        assert pending().take(reply, lambda: (m.now+delay, utc)) == expected
    for invalid in (reply, None):
        end = Pending(TOKEN, 8, m.digest, m.now, m.status()[3], reply[4], True)
        assert end.take(invalid, ok) == "STOP"
    print("Producer rejects stale, duplicate, mismatched, lost or nonterminal replies including transit expiry")


def recorded():
    # Real held rows, real markers. The synchronous controller here is explicitly simulated.
    data = read(ROOT / "lw296.json.gz")
    for b in data["boots"][1:]:
        raw = rebuild(b)
        reports, counters, events, slices = [[line for line in v.splitlines(keepends=True)] for v in raw.values()]
        starts = [i+1 for i, v in enumerate(events) if b"\tflush\t" in v]
        producer = Model(b["observer"]["boot"])
        admission = producer.submit((reports[0], b"", b"", b""))
        if b["index"] == 1:
            assert admission == "STOP" and producer.gate.failed == (0, "process identity")
            print("Missing recording mode rejected at startup")
            continue
        assert admission == "OPEN"
        for j, end in enumerate(starts, 1):
            stop = b["observer"]["marks"][j-1][-1]
            previous = b["observer"]["marks"][j-2][-1] if j > 1 else 0
            new = b"".join(events[starts[j-2] if j > 1 else 0:end])
            frame = (reports[j], counters[j-1], new, b"".join(slices[previous:stop]))
            if j == 3:
                # Substitute all 50 real lines of publication two for the 50 lines of three.
                from copy import deepcopy
                altered = deepcopy(producer)
                altered.gate.status = altered.status
                altered.gate.monotonic = lambda: altered.age*1000000
                wrong = b"".join(slices[b["observer"]["marks"][0][-1]:previous])
                assert len(wrong.splitlines()) == len(frame[3].splitlines()) == 50 and wrong != frame[3]
                assert altered.submit((*frame[:3], wrong), sent=frame) == "STOP"
                assert altered.gate.failed == (3, "publication content changed") and altered.gate.reply is None
            if j == len(starts):
                # In the two child receipts the last complete read came after exit.
                producer.gate.status = lambda: None
                assert producer.submit(frame) == "STOP" and producer.gate.failed == (7, "producer absent")
            else:
                # Optimistic input to a model only. No hold or reply clock existed in lw296.
                events_now = [line.split(b"\t") for line in new.splitlines()]
                observed = [int(r[3]) for r in events_now if r[1] == b"stamp"]
                observed += [int(r[10]) for r in events_now if r[1] == b"spot" and r[3] != b"visit"]
                producer.origin = max(observed)-int(reports[j].split(b"\t")[1])*10000
                assert producer.submit(frame) == "CLEAR", producer.gate.failed
        print("Recorded input, simulated boundary", b["index"], producer.gate.failed)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    archive()
    print("Synthetic alarms, clean retirement and closure", crossing(1, 3), crossing(3, 0), crossing(1, 85, 1486))
    reject_at_alarm()
    assert held_and_other_stops() == 8
    expiry()
    transit()
    recorded()
