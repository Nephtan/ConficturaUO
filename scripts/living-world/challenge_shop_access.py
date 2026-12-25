"""Check the four historical opportunities without relying on a purpose, clock or movement as sale proof."""
from copy import deepcopy
from collections import Counter
import sys

from check_scale import read
from check_shop_access import displays, prices, tools, sources


def cross(data, result):
    assert result["name"] in ("lw124", "lw125", "lw126", "lw133")
    smith = result["smith"]
    _, x, y, _ = map(int, result["home"])
    summaries = []
    for b, cut in zip(data["boots"], result["boots"], strict=True):
        # Independently delimit the initial shop display by the first flush and the closing one
        # by the following lines. Even on the 6 or 8 s boots there is a separate 5 s flush.
        raw = b["town"]
        records = [r.split("\t") for r in raw]
        mid = next(i for i, v in enumerate(records) if v[1] == "flush")
        assert records[mid][5] == "False" and records[-1][5] == "True"
        limits = []
        for k, span in enumerate((records[:mid], records[mid+1:])):
            addresses = {v[2]: v for v in span if v[1] == "shop"}
            assert len(addresses) == cut["shops"][k]
            listed = []
            for v in span:
                if v[1] != "retail" or v[3] not in tools:
                    continue
                host = addresses[v[2]]
                a, b_ = abs(int(host[5])-x), abs(int(host[6])-y)
                if a <= 48 and b_ <= 48:
                    listed.append((v[2], v[3], int(v[4]), int(v[5])))
            assert Counter(listed) == Counter((v[0], *v[3:]) for v in cut["listed"][k])
            limits.append(len(listed))
        paid = []
        for ms, vendor, serial, item, gold, success, change in cut["transactions"]:
            if not success:
                continue
            events = [v for v in records if v[1] == "cash" and v[2] == smith and v[6] == str(serial)
                      and v[3] in ("before", "after") and v[4] in ("Purchase", "Practice")]
            first, second = events
            assert first[3] == "before" and second[3] == "after" and first[5:10] == second[5:10]
            assert first[14] == "False" and second[14] == "True" and int(first[0]) == ms
            assert first[5:10] == [str(vendor), str(serial), item, "1", str(gold)]
            assert int(first[11])+int(first[12])-int(second[11])-int(second[12]) == gold
            shelves = [v for v in records if v[1] == "shelf" and v[2] == smith and v[4] == str(vendor)
                       and v[5] == str(serial) and v[7] == item and v[3] in ("before", "after")]
            left, right = shelves
            assert left[3] == "before" and right[3] == "after" and int(left[10])-1 == int(right[10])
            assert left[4:10] == right[4:10] and left[11:] == right[11:] and int(left[12]) == gold
            assert any(v[1] == "bill" and v[2] == smith and v[4] == first[4] and v[5] == "Settled"
                       and v[6:10] == [str(vendor), str(serial), "1", str(gold)] for v in records)
            assert any(v[1] == "asset" and v[2] == smith and v[3:7] == ["pack", str(serial), item, "1"]
                       and int(v[0]) >= int(second[0]) for v in records)
            arrival, = [r for r in cut["journeys"] if r["key"] == str(vendor) and r["outcome"] == "arrived"]
            visit, = [v for v in records if v[1:5] == ["primary", smith, "visit", str(vendor)]
                      and v[7] == "tool" and v[9:] == [item, left[10]]]
            assert arrival["end"] <= int(visit[0]) <= ms
            paid.append(serial)
        calls = [v for v in records if v[1:3] == ["primary", smith] and v[7] == "tool"]
        offers = [v for v in calls if v[9] != "-"]
        assert cut["tool"]["counts"]["calls"] == len(calls)
        assert len(cut["tool"]["products"]) == len(offers)
        assert sum(v[3] == "visit" for v in offers) == len(paid)
        if calls:
            assert all(v[3] in ("search", "visit") for v in calls)
            assert {v[4] for v in offers} <= {v[0] for v in cut["listed"][0]}
        # Reconstruct the raw per-actor positive trace without the route classifier.
        timeline = [v for v in records if v[2] == smith]
        raw = []
        for idx, v in enumerate(timeline):
            if v[1] != "route" or v[3] != "start":
                continue
            prior = timeline[idx-1]
            if prior not in offers:
                continue
            assert timeline[idx-2] in offers and timeline[idx-2][4] == prior[4]
            assert timeline[idx+2][3:5] == ["bound", "Shop"]
            dispatch = []
            for after in timeline[idx+1:]:
                if after[1] == "route":
                    assert after[3] != "start"
                    if after[3] == "search":
                        dispatch.append(int(after[4]))
                    if after[3] in ("arrived", "no-route"):
                        raw.append((int(v[0]), prior[4], dispatch, after[3], int(after[0])))
                        break
        assert raw == [(t["start"], t["key"], t["searches"], t["outcome"], t["end"])
                       for t in cut["journeys"]]
        summaries.append((limits, len(cut["journeys"]), len(paid)))
    print(result["name"], "local endpoint counts, pre-purchase shop route candidates, purchases", summaries)


def cases():
    # A plain hammer fits a carpenter. A smith's hammer one tile out of radius stays outside.
    example = lambda mode: [
        "0 stamp " + mode, "0 shop 1 Tinker 0 52 5 0 48 True True 1",
        "0 retail 1 Hammer 4 17", "0 retail 1 SledgeHammer 1 20",
        "0 shop 2 Tinker 0 53 1 0 49 True True 1", "0 retail 2 Tongs 1 13"]
    rows = [r.split() for r in example("opening")+example("end")]
    home = ["0", "4", "4", "0"]
    from check_shop_access import local
    assert all(local(b) == [["1", "Tinker", 48, "SledgeHammer", 1, 20]] for b in displays(rows, home))
    for i, j, value in ((1, 2, "2"), (2, 2, "3"), (3, 4, "0"), (4, 4, "1"), (4, 10, "False")):
        broken = deepcopy(rows)
        broken[i][j] = value
        try:
            displays(broken, home)
        except AssertionError:
            continue
        raise AssertionError((i, j))


def damaged(data):
    if data["args"]["label"] not in ("lw124", "lw126"):
        return
    log = data["boots"][1]["town"]
    rows = [r.split("\t") for r in log]
    expense, = [r for r in rows if r[1:5] == ["cash", "530", "before", "Practice"] and r[7] == "Tongs"]
    serial = expense[6]
    for label in ("primary", "bill", "shelf", "asset", "cash", "route"):
        altered = deepcopy(data)
        removals = [v for v in rows if v[1:3] == [label, "530"] and (
            (label == "primary" and v[3] == "visit" and v[9] == "Tongs") or
            (label == "route" and v[3] == "arrived" and int(v[0]) <= int(expense[0])) or
            (serial in v and (label != "shelf" or v[7] == "Tongs")))]
        assert removals
        altered["boots"][1]["town"] = ["\t".join(v) for v in rows if v not in removals]
        try:
            cross(altered, prices(altered))
        except (AssertionError, ValueError):
            continue
        raise AssertionError(label)
    print("rejected six broken purchase chains")


if __name__ == "__main__":
    assert __debug__
    sources()
    cases()
    for filename in sys.argv[1:]:
        d = read(filename)
        cross(d, prices(d))
        damaged(d)
