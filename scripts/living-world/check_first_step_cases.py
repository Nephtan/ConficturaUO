"""M4-67 offline fixtures only. No successor decision, lab, or admission authority.

cases(stride) yields (label, Four, expected evidence). Feed Four.log and Four.q
in publication order. The old reader must still stop, even with a good suffix.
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
            if label not in ("only one of two", "second rise with new claim"):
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
            assert after["alarms"] == ((3,) if label == "second rise with new claim" else ())
            if expected == "stop at next":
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
