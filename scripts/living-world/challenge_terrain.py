"""Countercheck fixed pairing and totals directly from raw block lines, including the first town."""
from collections import defaultdict
import copy
import sys
from check_terrain import blocks, labels, read, study


def verify(data):
    report = study(data)
    readings = {}
    for b in data["boots"]:
        index = b["index"]
        trials = defaultdict(list)
        for s in b["terrain"]:
            if not s.startswith("block\t"):
                continue
            town, start, n, k, first, a, c, x, y, g, t, e = map(int, s.split("\t")[1:])
            key = (town, start, k)
            if index:
                assert readings[key] == (1-first, g, t, e)
            else:
                assert key not in readings
                readings[key] = first, g, t, e
            trials[k].append((n, a, c, x, y, first, town, start))
        assert len(readings) == 6475
        for k in range(5):
            r = report["boots"][index]["uses"][labels[k]]
            rows = trials[k]
            assert len(rows) == r["n"] == 1295 and sum(v[0] for v in rows) == 329315
            elapsed = [sum(v[i] for v in rows) for i in (1, 2)]
            assert r["bytes"] == [sum(v[i] for v in rows) for i in (3, 4)]
            assert r["meetsTime"] == (elapsed[0]-elapsed[1] >= elapsed[0]/10)
            assert r["meetsP95"] == (sorted(v[2] for v in rows)[1230] <= sorted(v[1] for v in rows)[1230])
            for first in (1, 0):
                savings = sum(v[1]-v[2] for v in rows if v[5] == first)
                assert r["first" if first else "second"]["faster"] == (savings > 0)
            peak = max(rows, key=lambda v: v[2])
            print(index, labels[k], "ticks", elapsed, "worst trial town, start, ticks", peak[6], peak[7], peak[2])
        assert not any(sum(v[1:]) for key, v in readings.items() if key[0] in (7, 35) and key[2] == 0)
        bad = 0
        for pos, col, delta in ((0, 3, 1), (1, 1, 1), (1, 2, 1), (1, 3, -1), (1, 4, 1), (1, 5, 1),
                                (1, 6, -10**8), (1, 9, -10**8), (1, 10, 1), (1, 11, 1), (1, 12, 1),
                                (-1, 1, -1), (-1, 3, 1), (-1, 4, 1), (2, None, 0)):
            clone = copy.deepcopy(b)
            if col is None:
                del clone["terrain"][pos]
            else:
                row = clone["terrain"][pos].split("\t")
                row[col] = str(int(row[col])+delta)
                clone["terrain"][pos] = "\t".join(row)
            try:
                list(blocks(clone))
            except AssertionError:
                bad += 1
        assert bad == 15
        print("rejected", bad)
    print("eligible for integration study", report["qualified"])


if __name__ == "__main__":
    for name in sys.argv[1:]:
        verify(read(name))
