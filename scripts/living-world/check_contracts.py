"""Check each applicable shell, refusal and active item re-entry against the native roster."""
from collections import Counter
from check_scale import read
from contracts import pin
import sys


kinds = ("HenchmanFamiliar PackBeast FrankenPorter FrankenFighter GolemPorter GolemFighter Robot "
         "HenchmanFighter HenchmanArcher HenchmanWizard HenchmanMonster").split()


def matrix():
    tests = [(1, "handler"), ("outside", "False"), (7, "noInn"), ("rest", "True")]
    for i in range(len(kinds)):
        cases = ["outside", "small", "blocked", "valid"]
        cases += ["owner", "empty", "negative"] if i < 7 else ["dead", "mounted"]
        tests.extend((i, k) for k in cases)
    return tests + [(0, k) for k in ("unskilled", "elemental", "necro")] + [(11, "base")]


def verify(lines):
    cursor = iter(s.split("\t") for s in lines)
    def take(*wanted):
        row = next(cursor, [])
        assert row[:len(wanted)] == [str(v) for v in wanted], (wanted, row)
        return row[len(wanted):]
    totals = Counter()
    for index, case in matrix():
        if isinstance(index, str):
            assert not take(index, case)
            continue
        special = index < 7
        fields = take("use", index, case)
        assert len(fields) == 20, fields
        before, after = map(int, fields[:2])
        totals["attempt"] += 1
        if special:
            assert before == {"negative": -1, "empty": 0}.get(case, 2), (index, case, before)
        expected = case in ("valid", "mounted", "necro", "elemental")
        assert before - after == int(special and expected)
        assert fields[-2:] == ["False", str((4 if special else 0) if case == "small" else 5)]
        if not expected:
            assert fields[2:8] == ["True", "0", "0", "0", "0", "0"] and fields[13] == "0", (index, case, fields)
            assert fields[8:13] == ["none", "0", "False", "False", "False"]
            assert fields[14:18] == ["False", "False", "False", "-"]
            totals["refused"] += 1
            continue
        totals["placed"] += 1
        slots = 5 if special else 1
        mounted = case == "mounted" and index != 10
        linked = fields[3]
        assert int(linked) > 0
        assert fields[2:18] == ["False", linked, linked, "1", str(slots), "1", kinds[index], str(slots),
                                "True", "True", "True", str(int(mounted)), str(mounted), str(special),
                                str(special), "Come" if special else "Guard"], (index, case, fields)
        if index >= 7 and case == "valid":
            assert not take("ride", index, int(index != 10), index != 10)
            assert not take("walk", index, 0, False)
            totals["rideWalk"] += 1
        assert not take("repeat", index, case, False, False, after, after, linked, linked, False, True, 1,
                        slots, 1, int(mounted), True, True)
        totals["repeat"] += 1
        cargo = index in (0, 1, 2, 4)
        assert not take("release", index, case, True, after, 0, True, 0, 0, 0, "ground" if cargo else "-")
        totals["release"] += 1
        totals["cargo"] += int(cargo)
    assert not take("done", 0) and next(cursor, None) is None
    return totals


def check(data):
    a = data["args"]
    assert data["success"] and a["probe"] == "Contracts" and a["world"] == "empty" and not a["cold"]
    assert data["probes"]["recruitment"] == pin and len(data["boots"]) == 1
    b = data["boots"][0]
    assert not b["save"] and b["forceCompile"] and b["audited"] and not b.get("forced")
    assert all(r["accounts"] == r["clients"] == r["saves"] == r["carry"] == 0 for r in b["rows"])
    lines = b["contracts"]
    result = verify(lines)
    print(a["label"], len(lines), dict(result))
    bad = [lines[:i]+lines[i+1:] for i in range(len(lines))]
    bad.append(lines + lines[-1:])
    for k in ("use", "repeat", "release"):
        i = next(n for n, line in enumerate(lines) if line.startswith(k+"\t0\tvalid\t"))
        for j in range(3, len(lines[i].split("\t"))):
            fields = lines[i].split("\t")
            fields[j] = "-99"
            bad.append(lines[:i]+["\t".join(fields)]+lines[i+1:])
    for i, history in enumerate(bad):
        try:
            verify(history)
        except AssertionError:
            continue
        raise AssertionError(("unexpected acceptance", i))
    print("Rejected", len(bad), "damaged traces")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
