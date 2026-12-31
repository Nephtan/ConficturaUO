"""M4-67 offline fixtures only. No successor decision, lab, or admission authority.

cases(stride) yields (label, Four, expected evidence). Feed Four.log and Four.q
in publication order. The old reader must still stop, even with a good suffix.
Use compare(factory) for a successor's independent native and host traces.
"""
from copy import deepcopy

from check_reservations import Four, NO_STEP, PULSE


def rise(stride, *, stale=False, simultaneous=False, terminal=False, two=False,
         overlap=False, aged=False):
    assert stride in (1, 3)
    t = Four()
    last = 4 * stride
    for i in range(last + 1):
        # Stagger the first acquisition so stride 3 normally triggers just once.
        if i == (stride if overlap else 1):
            t.claim(1)
        elif i in (2*stride, 3*stride):
            t.claim(i // stride)
        if aged and i == last:
            t.ms -= 100
            t.claim(4)  # Exactly one pulse old at the alarm. Event order alone is insufficient.
        for actor in list(t.goals):
            if actor == 4:
                continue
            if i == last and actor == 3 and two:
                t.close(actor)
            elif i == last and actor == 1 and stale:
                t.redirect(actor, 36)
            else:
                t.step(actor)
        if i == last and not aged:
            # Like the unresolved M4-14 age, but wholly synthetic.
            t.ms = (last+1)*PULSE - 320
            t.claim(4)
            if two:
                t.claim(3)
        t.poll(waiting=i//stride if simultaneous else 4, end=terminal and i == last)
    return t


def cases(stride):
    base = rise(stride)
    yield "prefix", base, "unresolved"
    for label, options in (("old redirected holder", dict(stale=True)),
                           ("one pulse old", dict(aged=True)),
                           ("waiting also rose", dict(simultaneous=True)),
                           ("terminal alarm", dict(terminal=True))):
        yield label, rise(stride, **options), "stop at rise"

    missing = deepcopy(base)
    missing.log.remove(next(s for s in missing.log if "\towner\t4\t" in s))
    yield "missing witness", missing, "stop at rise"

    if stride == 3:
        overlap = rise(stride, overlap=True)
        for actor in (1, 2, 3):
            overlap.step(actor)
        moving = deepcopy(overlap)
        moving.step(4)
        moving.poll()
        yield "second rise despite motion", moving, "stop at next"
        overlap.close(4)
        overlap.claim(4)
        overlap.poll()
        yield "second rise with new claim", overlap, "stop at next"

    for label in ("step", "release", "renew only", "redirect only", "late step",
                  "wrong owner", "missed report", "only one of two", "reacquired"):
        t = rise(stride, two=True) if label == "only one of two" else deepcopy(base)
        for actor in (1, 2, 3):
            if actor != 3 or label != "only one of two":
                t.step(actor)
        if label in ("release", "reacquired"):
            t.close(4)
            if label == "reacquired":
                # Same actor and tile. Only the release retires the old claim.
                t.claim(4)
                t.step(4)
        elif label in ("renew only", "late step"):
            t.renew(4)
        elif label == "redirect only":
            t.redirect(4, 36)
        else:
            t.step(4)
        t.poll()
        if label == "wrong owner":
            t.edit("owner", 3, "lw-2")
        elif label == "missed report":
            t.q.pop()
        elif label == "late step":
            for actor in t.goals:
                t.step(actor)
            t.poll()
        yield label, t, {"step": "first step", "release": "retired",
                         "reacquired": "retired then distinct claim"}.get(label, "stop at next")


def compare(factory, fixtures=cases):
    """factory() returns read(log, q) for one fresh synthetic history.

    Each read receives complete prefixes and returns (new_native, new_host).
    Each side emits one tuple per NEW town report, zero-based, excluding startup:
    (ordinal, ms, state, admission_veto, write_veto). Only M4-67 vetoes count.
    A reread emits nothing. Compare observations, never use this to decide a run.
    """
    for stride in (1, 3):
        alarm = 4 * stride
        for label, trace, expected in fixtures(stride):
            # Missing peer publication has no paired decision to compare.
            if label == "missed report":
                continue
            ends = [i+1 for i, line in enumerate(trace.log) if line.split("\t")[1] == "flush"]
            states = ["NORMAL"] * alarm
            states.append("STOP" if expected == "stop at rise" else "PENDING")
            if len(trace.q) > alarm+1:
                states.append("STOP" if expected == "stop at next" else "RESOLVED")
            # Exercise a repeated prefix and delivery of both cuts together.
            finish = len(trace.q)
            for schedule in ((alarm, alarm+1, alarm+1, finish), (alarm, finish)):
                read = factory()
                start = 0
                for end in schedule:
                    native, host = read(trace.log[:ends[end-1]], deepcopy(trace.q[:end]))
                    want = []
                    for i in range(start, min(end, len(states))):
                        veto = states[i] in ("PENDING", "STOP")
                        want.append((i, trace.q[i][0], states[i], veto, veto))
                    for side, rows in (("native", native), ("host", host)):
                        got = list(rows)
                        if got != want or any(tuple(map(type, row)) != (int, int, str, bool, bool)
                                              for row in got):
                            raise AssertionError((stride, label, side, start, end, want, got))
                    start = end


def adapter_controls():
    # Scripted outputs test the comparison only. Neither side is a native run.
    def motion(stride):
        if stride == 3:
            yield next(c for c in cases(stride) if c[0] == "second rise despite motion")

    def scripted(fault=None):
        start = 0
        rows = [(i, (i+1)*PULSE, "NORMAL", False, False) for i in range(12)]
        rows += [(12, 65000, "PENDING", True, True), (13, 70000, "STOP", True, True)]

        def read(log, q):
            nonlocal start
            assert log[-1].startswith(str(q[-1][0]) + "\tflush\t")
            native = rows[start:len(q)]
            host = native.copy()
            start = len(q)
            if len(host) == 2 and fault == "collapsed pair":
                host.pop(0)
            if not host and fault == "reread":
                host.append(rows[12])
            if len(native) == 2 and fault in ("open admission", "open writes"):
                native[0] = (12, 65000, "PENDING", fault != "open admission", fault != "open writes")
            if start == 14 and fault == "motion clears overlap":
                native[-1] = host[-1] = (13, 70000, "RESOLVED", False, False)
            return native, host
        return read

    compare(scripted, motion)
    for fault in ("collapsed pair", "reread", "open admission", "open writes", "motion clears overlap"):
        try:
            compare(lambda: scripted(fault), motion)
        except AssertionError as ex:
            assert ex.args[0][1] == "second rise despite motion"
        else:
            raise AssertionError(fault)
    print("Synthetic trace adapter rejected five publication and decision errors")


def check(stride):
    # Check fixture fidelity with the unmodified offline reader, never relax its veto.
    alarm = 4 * stride
    reference = rise(stride)
    for label, trace, expected in cases(stride):
        w = trace.read()
        assert w.verdict == "STOP" and w.stop[0] == alarm, (label, w.stop, w.invalid)
        cut = w.pulses[alarm]
        assert cut["alarms"] == (stride,) and cut["status"][4] == NO_STEP
        assert all(p["blocked"] for p in w.pulses[alarm:])
        acquired = next(int(s.split("\t")[0]) for s in trace.log if "\tspot\t4\tclaim\t" in s)
        assert cut["ms"] - acquired == (PULSE if label == "one pulse old" else 220)
        if label == "one pulse old":
            assert w.stop[2] == NO_STEP
        elif expected == "stop at rise":
            assert cut["missing"] or len(cut["faults"]) > 1 or w.done, label
        else:
            if label != "only one of two" and not label.startswith("second rise"):
                assert trace.log[:len(reference.log)] == reference.log
            assert w.stop[2] == NO_STEP and not cut["missing"]
            pending = {3, 4} if label == "only one of two" else {4}
            assert sorted(cut["faults"]) == sorted((i, NO_STEP) for i in pending)
        if label == "missed report":
            assert w.invalid and len(w.pulses) == alarm+1
        elif len(trace.q) > alarm+1:
            assert not w.invalid, (label, w.invalid)
            after = w.pulses[alarm+1]
            assert after["ms"] == cut["ms"] + PULSE
            assert after["alarms"] == ((3,) if label.startswith("second rise") else ())
            if label == "second rise despite motion":
                assert not after["missing"] and not after["faults"]
                assert after["watched"] == cut["watched"] and w.live[4].epoch == 1
                assert set(after["status"].values()) == {"walking"}
            elif expected == "stop at next":
                actor = 3 if label == "only one of two" else 4
                reason = {"wrong owner": "wrong owner or current intent",
                          "redirect only": "redirect without traversal",
                          "second rise with new claim": NO_STEP}.get(label, "no verified traversal")
                assert (actor, reason) in after["faults"], (label, after)
            else:
                assert not after["faults"] and not after["missing"]
                assert (4 in after["watched"]) == (label == "step")
                assert (4 in after["status"]) == (label != "release")
                if label != "release":
                    assert after["status"][4] == "walking"
                    assert w.live[4].epoch == (2 if label == "reacquired" else 1)
            if label == "late step":
                assert w.pulses[alarm+2]["status"][4] == "walking"
        print(stride, label, expected)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    for step in (1, 3):
        check(step)
    adapter_controls()
