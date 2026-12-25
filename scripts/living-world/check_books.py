"""Observe vendor list membership independently of route, seller, stock and barter."""
from collections import Counter
import gzip
import json
from pathlib import Path
import sys


def read(boot, which):
    result = {}
    for record in boot["books"]:
        mark, serial, facet, stamp, regular, buyer, alive, count, *lines = record.split("\t")
        if mark != which:
            continue
        assert len(lines) == 4 and serial not in result and int(serial) > 0
        result[serial] = (facet, stamp, regular, buyer, alive, int(count), tuple(map(int, lines)))
    assert result
    return result


def contrast(a, b, label):
    common = a.keys() & b.keys()
    exact = {k for k in common if a[k][:6] == b[k][:6] and a[k][2:5] == ("True",)*3}
    print(label, "subjects", len(a), len(b), "missing / added", len(a.keys()-b.keys()), len(b.keys()-a.keys()),
          "matched active incl timestamp", len(exact), "other", len(common - exact))
    for i, item in enumerate(("WoodenKiteShield", "Dagger", "Buckler", "LargeKnife")):
        states = Counter((a[k][6][i], b[k][6][i]) for k in exact)
        print(item, "neutral quote transitions", sorted(states.items()))
        assert sum(states.values()) == len(exact)
        if i == 0:
            assert all(x in (-1, 0, 17) and y in (-1, 0, 17) for x, y in states)


for arg in sys.argv[1:]:
    path = Path(arg)
    data = gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()
    receipt = json.loads(data)
    assert receipt["success"] and receipt["args"]["probe"] == "Books" and receipt["args"]["cold"]
    parent, child = receipt["boots"]
    assert all(x["audited"] > 0 and not x.get("forced") for x in (parent, child))
    assert parent["pair"]["files"] == 21 and not child["save"]
    saved = read(parent, "snapshot")
    contrast(read(parent, "open"), read(parent, "later"), "parent, four seconds")
    contrast(read(parent, "later"), saved, "parent to snapshot")
    contrast(saved, read(child, "open"), "cold reload")
    contrast(read(child, "open"), read(child, "later"), "child, four seconds")
