"""Reconcile due replenishment, surplus and a single real customer's sale separately."""
from collections import namedtuple
from pathlib import Path
import re
import sys

from check_scale import read, health
from pilot_cases import parse, products

keys = (1, 31, 2, 41, 27, 73, 57, 50, 93, 82)
Record = namedtuple("Record", "key name mode shop actor single cash start allowance credit price bought pocket "
                              "held before left stamp due now delay buy served stock limit renewed serial paid end "
                              "kept closing remaining final others")


def unpack(lines):
    assert __debug__ and len(lines) == 30
    for i, line in enumerate(lines):
        fields = line.split("\t")
        assert len(fields) == len(Record._fields) and len(line) < 460 and line.isascii()
        assert re.fullmatch("[0-9a-zA-Z/+]{43}=", fields[-1])
        assert fields[1] == products[i % 10] and all(re.fullmatch("[0-9]{1,19}", n) for n in fields[:1]+fields[2:-1])
        r = Record(int(fields[0]), fields[1], *map(int, fields[2:-1]), fields[-1])
        assert (r.key, r.mode) == (keys[i % 10], i // 10)
        yield r


def collect(path):
    assert path.stat().st_size <= 16000
    lines = path.read_text("utf-8-sig").splitlines()
    list(unpack(lines))
    return lines


def replay(path):
    data = read(path)
    assert data["success"] and data["args"]["probe"] == "ServiceCases" and data["args"]["world"] == "empty"
    boot, = data["boots"]
    assert not boot.get("forced") and not boot["save"] and boot["configuration"]["matched"] == 91
    health(boot)
    census = read(Path(__file__).resolve().parents[2] / "docs/living-world/evidence/lw284.json.gz")
    stock, _ = parse(census["boots"][0]["goods"])
    rows = list(unpack(boot["service"]))
    for r in rows:
        s = stock[0, r.key, r.name]
        assert s.limit == s.amount == r.start and s.price == r.price and s.buyers == s.visible == 1
        assert 0 < r.shop != r.actor > 0 and r.single > 0 and r.cash == 500 and r.price > r.credit > 0
        assert r.bought == r.held == r.start-r.before == (0, 12 if r.name.startswith("Iron") else 2, r.start)[r.mode]
        assert r.pocket == r.cash+r.credit-r.price*r.bought and r.left == r.allowance-1 >= 0
        assert r.stamp > r.due and r.now-r.due > r.delay == 7200*10000000
        assert r.buy == (r.mode == 1) and r.now <= r.served == r.final and r.stock <= r.limit
        assert r.renewed > 0 and r.end-r.pocket == r.paid
        assert (r.serial > 0) == (r.paid > 0) == (r.mode > 0)
        assert r.kept == r.held-(r.mode > 0) and (r.mode == 0 or r.paid == r.credit)
        assert r.stock <= r.closing <= r.limit and 0 <= r.remaining <= r.renewed
        assert r.closing-r.stock + r.renewed-r.remaining == r.held-r.kept
    print(data["args"]["label"], "bought", sum(r.bought for r in rows), "paid", sum(r.price*r.bought for r in rows),
          "opening disposal", sum(r.credit for r in rows), "returned", sum(r.paid for r in rows))
    for mode in range(3):
        group = [r for r in rows if r.mode == mode]
        print("full partial empty".split()[mode], "before, service, final", *[sum(getattr(r, f) for r in group)
              for f in ("before", "stock", "closing")], "authorized surplus", sum(r.renewed for r in group))
    return data, rows


def compare(before, after):
    old, a = before
    new, b = after
    assert old["probes"] == new["probes"] and old["dataTree"] == new["dataTree"] and not old["edits"]
    assert sorted(new["edits"]) == ["Data/Scripts/Mobiles/Base/" + p + ".cs" for p in ("BaseVendor", "ShopShortages")]
    assert dict(new["args"], label=old["args"]["label"], overlay=[]) == old["args"]
    for x, y in zip(a, b, strict=True):
        assert x[:3] == y[:3] and x[6:16] == y[6:16] and x[26:29] == y[26:29]
        assert x.others == y.others and x.stock == x.limit == x.renewed and x.closing == x.stock
        batch = 10 if y.name in ("IronOre", "IronIngot") else 1
        assert y.start == y.limit and y.renewed == y.allowance
        assert y.stock == y.before + min(batch, y.bought)
        assert y.closing-y.stock == (y.mode > 0) and y.remaining == y.renewed
    print("Paired", len(a), "real services, verified native returns", sum(r.mode > 0 for r in b))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (2, 3):
        raise SystemExit("service_cases.py control.json[.gz] [candidate.json[.gz]]")
    runs = [replay(Path(name)) for name in sys.argv[1:]]
    if len(runs) == 2:
        compare(*runs)
