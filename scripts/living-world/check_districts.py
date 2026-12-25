"""Check ordinary staff placement and settlement surveys against a common, two-way preview."""
from collections import Counter
import json
from pathlib import Path
import sys

from check_scale import read
from market_window import manual_cut


def table():
    path = Path(__file__).resolve().parents[2] / "Data/Shardfolk/Settlements.cfg"
    rows = [s.split("|") for s in path.read_text("utf-8-sig").splitlines() if s.startswith("town|")]
    assert len(rows) == len(set(v[2] for v in rows)) == 34
    return rows


def distance(a, b):
    return max(abs(a[0]-b[0]), abs(a[1]-b[1]))


def reduce_survey(events, towns):
    assert len(events) == 205
    empty = (0, 0, 0)
    summaries, counts = [], Counter()
    for number, town in enumerate(towns, 1):
        start, survey, *walks = [s.split("\t") for s in events[6*number-6:6*number]]
        assert all(v[0] == str(number) for v in (start, survey, *walks))
        assert start[1] == "start" and len(start) == 14 and [town[1], *town[3:]] == start[2:6]
        center = tuple(map(int, start[3:6]))
        types, approaches = map(int, start[6:8])
        goal = tuple(map(int, start[8:11]))
        manual = tuple(map(int, start[11:]))
        assert (goal == empty) == (approaches == 0) and types > 0
        assert manual == empty or 1 <= distance(manual, center) <= 3
        assert survey[1] == "survey" and len(survey) == 11 and 0 <= int(survey[2]) <= 32
        assert int(survey[3]) >= 1
        planned = tuple(map(int, survey[5:8]))
        origin = tuple(map(int, survey[8:11]))
        assert (survey[4] == "-") == (planned == empty)
        if planned != empty:
            assert 6 <= distance(planned, origin) <= 12 and int(survey[2]) > 0
        entry = dict(index=number, name=town[2], center=center, services=types, approaches=approaches,
                     counter=goal, suggested=survey[4], anchor=origin, staff=manual, settlement=planned)
        for k, home in enumerate((manual, planned)):
            name = "staff" if not k else "settlement"
            legs = []
            for leg in (0, 1):
                v = walks[2*k+leg]
                assert v[2] == str(2*k+leg)
                if home == empty or goal == empty:
                    assert v[1] == "skip" and v[3:] == [str(home == empty), str(goal == empty)]
                    legs.append(dict(state="missing-home" if home == empty else "missing-counter"))
                    continue
                assert v[1] == "walk" and len(v) == 10 and v[3] == "True" and v[5] in ("True", "False")
                expanded, length, seen, stops, cost = (int(v[i]) for i in (4, 6, 7, 8, 9))
                assert 0 < expanded <= 4096 and seen > 0 and 0 <= stops <= min(approaches, seen)
                if length >= 0:
                    assert v[5] == "False" and length >= distance(home, goal) and cost >= 10*length
                    assert stops and (length == 0) == (home == goal) == (cost == 0)
                    state = "path"
                else:
                    assert length == -1 and cost == 0
                    if v[5] == "True":
                        state = "exhausted"
                    else:
                        assert expanded == 4096
                        state = "limit"
                legs.append(dict(state=state, expanded=expanded, steps=length, seen=seen, stops=stops, cost=cost))
            entry[name+"Legs"] = legs
            counts[name + "/" + "/".join(z["state"] for z in legs)] += 1
            if legs[0]["state"] == "exhausted" and legs[0]["stops"] == 0:
                counts[name + "/no-counter-discovered"] += 1
        summaries.append(entry)
    assert events[-1] == "34\tend\tTrue\t4\t" + survey[3]
    return dict(counts=counts, towns=summaries)


def challenge(events, towns):
    def changed(row, col, value):
        copy = list(events)
        fields = copy[row].split("\t")
        fields[col] = value
        copy[row] = "\t".join(fields)
        return copy

    # Exercise the real layout without assuming a particular town or route passed.
    defects = [events[:-1], [events[1], events[0], *events[2:]],
               changed(0, 3, "-1"), changed(0, 11, "-1"), changed(1, 2, "33"),
               changed(2, 2, "1"), changed(3, 2, "0"), changed(4, 2, "3"), changed(-1, 2, "False")]
    for i, row in enumerate(events):
        if row.split("\t")[1] == "walk":
            defects.extend([changed(i, 3, "False"), changed(i, 8, "-1"),
                            changed(i, 9, "-1"), changed(i, 6, "-2")])
            break
    for invalid in defects:
        try:
            reduce_survey(invalid, towns)
        except AssertionError:
            continue
        raise AssertionError("Accepted corrupted survey")


def analyze(d):
    a = d["args"]
    assert a["world"] == "frozen" and a["cold"] and a["slots"] and a["probe"] == "Districts"
    assert d["success"] and d["input"]["originalAccounts"] == 0 and len(d["boots"]) == 2
    assert [b["save"] for b in d["boots"]] == [True, False] and d["boots"][0]["pair"]["sequence"] == 1
    result = []
    for b in d["boots"]:
        assert manual_cut(b) and b["audited"] and not b.get("forced")
        assert all(r["accounts"] == d["locked"] and r["clients"] == r["bodies"] == r["residents"] == r["carry"] == 0
                   for r in b["rows"])
        towns = table()
        result.append(reduce_survey(b["districts"], towns))
        challenge(b["districts"], towns)
    return result


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(json.dumps(analyze(read(file)), indent=2))
