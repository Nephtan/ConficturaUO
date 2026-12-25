"""Replay the complete ordered terrain blocks. Treat the two orders and cold start separately."""
import json
import math
import sys
from check_districts import table
from check_scale import read
from market_window import manual_cut

labels = ("Mountain", "Tree", "Forge", "Anvil", "All")
locations = tuple((int(row[1]), *map(int, row[3:])) for row in table()) + ((0, 1931, 2191, 5),)


def blocks(boot):
    index = boot["index"]
    data = boot["terrain"]
    assert index in (0, 1) and len(data) == 6511 and int(boot["runtime"][-1]) > 0
    assert data[-1].split("\t") == ["end", "35", "0", str(index), boot["runtime"][-1]]
    lines = iter(data[:-1])
    for town, center in enumerate(locations):
        row = next(lines).split("\t")
        assert row[:2] == ["town", str(town+1)] and tuple(map(int, row[2:])) == center
        for offset in range(0, 9409, 256):
            counts = []
            for slot in range(5):
                row = next(lines).split("\t")
                assert row[0] == "block"
                number, at, tiles, k, first, old, new, a, b, ground, tile, item = map(int, row[1:])
                assert (number, at, tiles) == (town+1, offset, min(256, 9409-offset))
                assert k == (town + offset//256 + slot) % 5
                assert first == int((index + town + offset//256 + k) % 2 == 0)
                assert min(old, new, a, b) > 0 and min(ground, tile, item) >= 0
                assert (k in (0, 4) or not ground) and (k not in (2, 3) or not item)
                assert ground <= tiles
                counts.append((k, ground, tile, item))
                yield number, offset, tiles, k, first, old, new, a, b, ground, tile, item
            merged = sorted(counts)
            for j in (1, 2, 3):
                assert sum(r[j] for r in merged[:4]) == merged[-1][j]
    assert not list(lines)


def percentile(values, p):
    return sorted(values)[math.ceil(len(values)*p/100)-1]


def stats(items, frequency):
    assert items
    native, trial, original, current = [[r[j] for r in items] for j in (5, 6, 7, 8)]
    tails = [[percentile(v, p) for p in (50, 95, 99, 100)] for v in (native, trial)]
    return dict(n=len(items), tiles=sum(r[2] for r in items),
                ms=[round(sum(v)*1000/frequency, 4) for v in (native, trial)],
                us=[[round(t*1e6/frequency, 2) for t in side] for side in tails],
                bytes=[sum(original), sum(current)], savedPct=round(100*(1-sum(trial)/sum(native)), 2),
                faster=sum(trial) < sum(native), meetsTime=10*sum(trial) <= 9*sum(native),
                meetsBytes=sum(current) <= sum(original), meetsP95=tails[1][1] <= tails[0][1])

def study(data):
    a = data["args"]
    assert data["success"] and a["probe"] == "Terrain" and a["world"] == "frozen"
    assert a["slots"] and a["cold"] and a["arch"] == "x86" and a["cpu"] == "dual" and not a["people"]
    assert not data.get("edits") and data.get("configuration")
    assert data["terrain"]["before"] == "21dffdd5b61f429f5b966e5151737331641f223b6a8776a60bbcb5cad21975f4"
    assert [b["save"] for b in data["boots"]] == [True, False]
    result = dict(label=a["label"], candidate=data["terrain"]["candidate"], boots=[], coldDifferences=[])
    previous = {}
    for i, boot in enumerate(data["boots"]):
        assert manual_cut(boot) and boot["index"] == i and boot["terrainRejected"] == 0
        assert all(not r["clients"] and not r["residents"] and not r["bodies"] for r in boot["rows"])
        obs = list(blocks(boot))
        freq = int(boot["runtime"][-1])
        record = dict(index=i, uses={}, towns={})
        result["boots"].append(record)
        for k, name in enumerate(labels):
            selected = [r for r in obs if r[3] == k]
            report = stats(selected, freq)
            report.update(first=stats([r for r in selected if r[4]], freq),
                          second=stats([r for r in selected if not r[4]], freq),
                          afterFirstTown=stats([r for r in selected if r[0] != 1], freq))
            report["results"] = [sum(r[j] for r in selected) for j in (9, 10, 11)]
            report["qualifies"] = all(report[v] for v in ("meetsTime", "meetsBytes", "meetsP95")) and all(
                report[side]["faster"] for side in ("first", "second"))
            record["uses"][name] = report
        for t in range(1, len(locations)+1):
            values = [r for r in obs if r[0] == t]
            counts = [sum(sum(r[9:]) for r in values if r[3] == k) for k in range(4)]
            record["towns"][t] = counts
            for r in values:
                key = r[0], r[1], r[3]
                if i:
                    old = previous[key]
                    assert r[4] != old[4]
                    if r[9:] != old[9:]:
                        result["coldDifferences"].append([key, old[9:], r[9:]])
                previous[key] = r
    result["qualified"] = [k for k in labels[:4] if all(b["uses"][k]["qualifies"] for b in result["boots"])]
    return result


if __name__ == "__main__":
    for file in sys.argv[1:]:
        print(json.dumps(study(read(file)), indent=2))
