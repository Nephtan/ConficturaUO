"""Reconstruct E25 from native events. A call is not an alternative and a quote is not a buyer."""
from collections import Counter
import sys
from check_scale import read


def actor(boot, serial, tag=None):
    for s in boot["town"]:
        v = s.split("\t")
        if len(v) > 2 and v[2] == str(serial) and (tag is None or tag == v[1]):
            yield v


def delivery(records):
    """A fresh purpose starts a candidate. Keep an incomplete suffix and every non-delivery."""
    attempts, other, pending = [], [], None
    unmatched = []
    for i, event in enumerate(records):
        t, kind = int(event[0]), event[1]
        if kind == "purpose":
            choice, need, shift, ongoing = event[3:]
            assert ongoing in ("True", "False")
            if need != "Deliver" or ongoing == "False":
                if pending:
                    pending["end"] = "changed"
                    pending = None
                if need != "Deliver":
                    other.append((i, t, choice, need))
                    continue
                pending = dict(start=t, row=i, choice=int(choice), calls=[], counters=[], stage=[],
                               shift=shift, end="cut")
                attempts.append(pending)
            if not pending:
                unmatched.append(event)
                continue
            assert pending["choice"] == int(choice) and pending["shift"] == shift
            pending["calls"].append((t, ongoing))
        elif kind == "bid":
            if pending:
                pending["counters"].append(tuple(event[3:]))
            else:
                unmatched.append(event)
        elif pending and kind == "notice":
            pending["stage"].append(event[3])
            if event[3] in ("bound", "continue-forge", "stop", "finish", "continue-sale"):
                pending.update(end=event[3], when=t)
                pending = None
        elif pending and kind == "reason" and event[3] == "alternate":
            assert pending["stage"][-1:] == ["alternate"]
            pending.update(end="alternate", when=t, following=int(event[4]), last=i)
            pending = None
    return attempts, other, unmatched


def dusk(records):
    attempts, other, unmatched = delivery(records)
    assert not unmatched
    continuations = [a for a in attempts if a["end"] == "continue-forge"]
    assert len(continuations) == 2 and continuations == attempts[:2]
    for a in continuations:
        assert len(a["calls"]) == 1 and not a["counters"] and a["choice"] == 0
    scans = attempts[2:]
    assert len(scans) == 22 and scans[0]["start"] == 68406
    assert Counter(t["end"] for t in scans) == {"alternate": 22}
    original = scans[0]["counters"]
    assert len(original) == len(set(q[0] for q in original)) == 18
    assert all(q[2:] == ("1073756231", "ShadowIronIngot", "3", "0", "noSellableLine") for q in original)
    trips = []
    for first, second in zip(scans[::2], scans[1::2]):
        for choice, part in enumerate((first, second)):
            assert part["choice"] == choice and part["following"] == choice + 1
            assert part["counters"] == original and part["stage"] == ["alternate"]
            assert [c for _, c in part["calls"]] == ["False"] + ["True"] * 5
            interval = records[part["row"]:part["last"]+1]
            order = [s[1] for s in interval if s[1] not in ("bid", "state", "skills", "lot", "asset")]
            assert order == ["purpose", "act"] * 5 + ["purpose", "notice", "reason"]
            assert all(s[3] == "wait" for s in interval if s[1] == "act")
            assert part["when"] == part["calls"][-1][0]
        assert first["last"] < second["row"] and not any(first["last"] < i < second["row"] for i, *_ in other)
        after = next(r for r in records[second["last"]+1:] if r[1] == "purpose")
        assert after[3:5] == ["2", "None"]
        trips.append((first["start"], second["start"], second["start"]-first["start"]))
    # Separate reconstruction from the bid stream alone. Repetition does not imply unchanged stock.
    raw = [tuple(s[3:]) for s in records if s[1] == "bid"]
    assert raw == original * len(scans)
    assert Counter(q[0] for q in raw) == {q[0]: 22 for q in original}
    assert not any(s[1] in ("field", "wear", "use", "made", "cash", "swing", "held", "retail")
                   for s in records[scans[0]["row"]:])
    return trips


def reproduce(data):
    assert data["success"] and data["head"].startswith("d18fa810") and data["args"]["district"] == 8
    assert not data["args"]["pair_work"] and "choices" not in data
    assert [b["index"] for b in data["boots"]] == [0, 1, 2, 3]
    boot = data["boots"][2]
    records = list(actor(boot, 521))
    trips = dusk(records)
    # Verify break, ingot merge, end and cold opening, including unsuccessful work and the same serial.
    assert [r[0] for r in records if r[1:4] == ["field", "521", "stop"]] == ["58717"]
    assert [r[3:] for r in records if r[1] == "merge"] == [
        ["1073756231", "2", "1073756236", "1", "Smelt", "ShadowIronIngot", "3", "True"]]
    for i, ix in ((2, -1), (3, 0)):
        b = data["boots"][i]
        end = list(actor(b, 521, "state"))[ix]
        assert end[3] == ("end" if i == 2 else "opening") and end[16:18] == ["978", "96"]
        lot = list(actor(b, 521, "lot"))[ix]
        assert lot[3:] == ["1073756231", "Server.Items.ShadowIronIngot", "Smelt", "3", "0", "3", "True", "False"]
    print("starts and differences in milliseconds", trips)
    print("pairs", len(trips), "range", min(t[-1] for t in trips), max(t[-1] for t in trips),
          "recorded delivery completion flags", 0)
    for n in range(8):
        damaged = [v[:] for v in records]
        first = next(i for i, s in enumerate(records) if s[1] == "bid")
        again = next(i for i, s in enumerate(records) if s[1] == "bid" and i > first)
        alt = next(i for i, s in enumerate(records) if i > first and s[1:4] == ["reason", "521", "alternate"])
        if n == 0:
            del damaged[first]
        elif n == 1:
            damaged[first], damaged[again] = damaged[again], damaged[first]
        elif n == 2:
            damaged[first][5] = "1073756236"
        elif n == 3:
            damaged[first][8] = "3"
        elif n == 4:
            damaged[alt][4] = "2"
        elif n == 5:
            damaged[next(i for i, s in enumerate(records) if i > first and s[1] == "act")][3] = "Travel"
        elif n == 6:
            damaged[alt][0] = str(int(damaged[alt][0]) + 5000)
        else:
            damaged = damaged[:alt]
        try:
            dusk(damaged)
        except AssertionError:
            continue
        raise AssertionError(n)
    print("eight altered streams rejected")


if __name__ == "__main__":
    for file in sys.argv[1:]:
        reproduce(read(file))
