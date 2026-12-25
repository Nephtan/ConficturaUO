"""Reconstruct visible smith kits by boot and join the actual purchases to the four prior cohorts."""
from collections import Counter
from pathlib import Path
import json
import re
import sys

from check_chain import moves
from check_scale import read
from check_cycle import samples
from market_window import manual_cut

tools = ("Tongs", "SmithHammer", "SledgeHammer")


def sources():
    folder = Path(__file__).resolve().parents[2] / "Data/Scripts/Custom/Shardfolk"
    code = (folder / "WorkshopOrders.cs").read_text("utf-8-sig")
    assert tuple(re.findall(r"typeof\((\w+)\)", code.split("ShoppingList Smith = ", 1)[1].split(";", 1)[0])) == tools
    assert "Kits = { Smith, Tailor, Carpenter, Tinker, Fletcher }" in code
    assert "internal const int WorkRadius = 48;" in (folder / "DailyLife.cs").read_text("utf-8-sig")
    assert "WorkshopOrders.WorkTool(type)" in Path(__file__).with_name("Town.cs.txt").read_text("utf-8-sig")


def displays(lines, home):
    """Split using actual state markers. Count only the positive ordinary list observed by Shops."""
    snapshots = {"opening": {}, "end": {}}
    mode, current = None, None
    for row in lines:
        if row[1] == "stamp":
            mode = row[2]
        if row[1] == "shop":
            _, _, key, kind, facet, x, y, z, distance, buyer, seller, clock = row
            assert mode in snapshots and key not in snapshots[mode] and int(distance) <= 96
            assert facet == home[0]
            radius = max(abs(int(x)-int(home[1])), abs(int(y)-int(home[2])))
            current = (key, kind, radius, int(clock), seller, [])
            snapshots[mode][key] = current
        elif row[1] == "retail":
            _, _, key, name, amount, price = row
            assert current and current[0] == key and current[4] == "True" and int(price) > 0 and int(amount) > 0
            if name in tools:
                current[-1].append((name, int(amount), int(price)))
        else:
            current = None
    assert snapshots["opening"] and snapshots["end"]
    return list(snapshots.values())


def trace(lines, who, acquiring):
    stream = [v for v in lines if v[2] == who]
    attempts, statuses = [], Counter()
    for i, v in enumerate(stream):
        if v[1] == "reason" and v[3:5] == ["tool-search", "WorkshopSupply"]:
            statuses["toolSearch"] += 1
        if int(v[0]) >= acquiring or v[1] != "reason" or v[3:5] != ["bound", "Shop"] or i < 4:
            continue
        first, check, start, notice = stream[i-4:i]
        if (first[1] != "primary" or first[7] != "tool" or first[9] not in tools or
                first[3] != "search" or check[1:] != first[1:]):
            continue
        assert start[1:4] == ["route", who, "start"] and notice[1:4] == ["notice", who, "bound"]
        trip = dict(start=int(start[0]), searches=[], result=[], outcome="unresolved",
                    key=check[4], observations=[int(first[0]), int(check[0])])
        attempts.append(trip)
        for event in stream[i+1:]:
            if event[1] == "reason" and event[3] == "search":
                trip["result"].append(event[4:])
            if event[1] == "route":
                if event[3] == "search":
                    trip["searches"].append(int(event[4]))
                elif event[3] in ("arrived", "no-route", "cancelled", "start"):
                    assert event[3] != "start"
                    trip.update(outcome=event[3], end=int(event[0]))
                    break
            if event[1] == "reason" and event[3] in ("alternate", "finish"):
                break
    return attempts, statuses


def primary(lines, who, trips):
    hits = Counter()
    ids, positive = set(), []
    catalog = []
    for v in lines:
        if v[2] != who or v[1] != "primary" or v[7] != "tool":
            continue
        ms, _, _, stage, key, kind, recipe, _, missing, item, number = v
        assert stage in ("search", "visit") and recipe == "Dagger" and int(missing) > 0
        assert (item == "-" and number == "0") or (item in tools and int(number) > 0)
        catalog.append(int(ms))
        ids.add(key)
        hits["calls"] += 1
        hits[stage] += 1
        if kind == "Tinker":
            hits["tinker"] += 1
        if item in tools:
            positive.append([int(ms), key, stage, item, int(number)])
            hits["positive/" + stage] += 1
    # No linkage by timestamp alone. Rejection or delay is not a visit.
    checked = Counter((t, trip["key"]) for trip in trips for t in trip["observations"])
    seen = Counter((t, key) for t, key, step, _, _ in positive if step == "search")
    assert not checked - seen
    assert sum((seen-checked).values()) == hits["positive/visit"]
    assert len(trips) == len([trip for trip in trips if trip["outcome"] != "unresolved"])
    hits["distinct"] = len(ids)
    return dict(counts=hits, products=positive, ids=sorted(ids),
                bounds=[min(catalog), max(catalog)] if catalog else [])


def local(board):
    return [[k, t, d, *line] for k, t, d, clock, seller, stock in board.values() if d <= 48 for line in stock]


def prices(data):
    assert data["success"] and data["args"]["journey"] and not data.get("edits")
    assert [b["save"] for b in data["boots"]] == [True, True, True, False]
    changes, record = [], []
    home, who, previous, kit = None, None, None, False
    for number, boot in enumerate(data["boots"]):
        assert boot["index"] == number and manual_cut(boot)
        assert boot["configuration"]["loaded"]["S_SellChance"] == 50
        lines = [line.split("\t") for line in boot["town"]]
        assert lines[-1][-1] == "True" and all(v[2] == "0" for v in lines if v[1] == "flush")
        frames = list(samples(lines))
        assert [frames[j]["mark"] for j in (0, -1)] == ["opening", "end"]
        candidates = [v for v in lines if v[1] == "state" and v[3] == "opening"]
        assert len(candidates) == 4
        actor, = [v for v in candidates if v[5:7] == ["Crafter", "Blacksmith"]]
        if not number:
            who = actor[2]
            home = actor[8:12]
        assert who == actor[2]
        left, right = displays(lines, home)
        if previous:
            for key in sorted(previous.keys() & left.keys()):
                a, b = previous[key], left[key]
                if a[5] != b[5] and min(a[2], b[2]) <= 48:
                    changes.append([number, key, a[3] == b[3], a[5], b[5]])
        previous = right
        bugs, transactions = [], []
        for event, success, delta, room, count in moves(lines, bugs):
            if str(event["id"]) == who and event["product"] in tools and event["kind"] in ("Practice", "Purchase"):
                assert event["units"] == 1
                if success:
                    assert not kit and delta == -1 and count > 0
                transactions.append([event["ms"], event["counterparty"], event["item"], event["product"],
                                     event["gold"], success, delta])
        assert not bugs, bugs
        until = 0 if kit else min((t[0] for t in transactions if t[5]), default=10**10)
        trips, counts = trace(lines, who, until)
        if transactions and any(t[5] for t in transactions):
            kit = True
        movements = [v[3:6] for v in lines if v[1] == "refresh" and v[5] != v[6]]
        record.append(dict(boot=number, shops=[len(left), len(right)], listed=[local(left), local(right)],
                           transactions=transactions, journeys=trips, counts=counts, changedClocks=movements,
                           tool=primary(lines, who, trips)))
    return dict(name=data["args"]["label"], smith=who, home=home, boots=record, coldChanges=changes)


if __name__ == "__main__":
    assert __debug__
    sources()
    for filename in sys.argv[1:]:
        print(json.dumps(prices(read(filename))))
