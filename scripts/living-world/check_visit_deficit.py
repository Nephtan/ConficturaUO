"""Reconcile the directed shortage-only iron visit, including both cold loads."""
import sys
from check_scale import read
from check_visit_market import Stream, catalog, client_records, same, second, settle


def verify(data):
    _, records = client_records(data, iron=True, deficit=True)
    assert "CatalogCases" in data["probes"] and "gap" not in data["marketVisit"]
    assert data["args"]["keep_register"] and all(b["forceCompile"] for b in data["boots"])
    first = prior = sample = bag = bought = None
    stock, loose, delta = 65, 0, 0
    changes = []
    for i, boot in enumerate(data["boots"]):
        rows = Stream(boot)

        def expect(*values):
            assert rows.take(values[0]) == list(map(str, values)), values

        def frame(stage):
            nonlocal first, prior, sample, bag
            s = rows.snapshot(stage)
            if first is None:
                first = s
                assert s["role"] == "Blacksmith" and s["limit"] == 65 and s["price"] == 5
                assert s["lines"] == s["tables"] == 1 and s["accept"] == 0
            same(first, s, [k for k in catalog if k != "stock"] + "player bag sx sy sz x y z".split())
            if prior:
                assert prior["local"] <= s["local"] and prior["utc"] <= s["utc"]
            assert s["local"] - s["last"] < second*900
            assert (s["x"], s["y"], s["z"]) == (2999, 1030, 0)
            assert (s["sx"], s["sy"], s["sz"]) == (3001, 1029, 0)
            closed = stage in ("disconnect", "end", "saved", "loaded")
            assert s["live"] == str(not closed)
            if not closed:
                assert s["pmap"] == s["map"] and s["region"] == "VillageRegion"
            assert (s["stock"], s["units"], s["gold"]) == (stock, loose, first["gold"] + delta)
            assert s["bank"] == (-1 if i == 2 and stage == "end" else 0)
            expect("iron", stage, False, 0, 65-stock, i > 0 or closed)
            lots = {}
            while rows.tag() == "lot":
                serial, count, owner = map(int, rows.take("lot")[1:])
                assert serial not in lots
                lots[serial] = (count, owner)
            if sample is None:
                (sample, (_, bag)), = lots.items()
                assert bag != s["bag"] and min(bag, sample) > 0
            expected = {sample: (7, bag)}
            if loose:
                assert s["item"] > 0 and s["item"] not in (sample, bag, s["bag"])
                expected[s["item"]] = (loose, s["bag"])
            assert lots == expected
            prior = s
            if stage in ("arrival", "buyDone", "sellDone"):
                changes.append(s)
            return s

        if not i:
            guide = list(map(int, rows.take("guide")[1:]))
            assert guide[0] > 0 and guide[1:] in ([3568, 3404, 0], [3566, 3404, 0])
            shop = frame("arrival")["shop"]
            frame("buyBefore")
            expect("public", shop, False)
            after = frame("buyAfter")
            ask = rows.take("ask")
            assert int(ask[2]) > 0 and list(map(int, ask[1:])) == [shop, int(ask[2]), 5, 65, 7154, 0]
            expect("retail", shop, 1, 1)
            start = frame("buyReply")
            request = rows.take("request")
            stock, loose, delta = 63, 2, -10
            done = frame("buyDone")
            bought = done["item"]
            settle(dict(action="buy", fresh=after, line=ask), start, done, request)
        else:
            frame("loaded")
            assert records[i-1][-1]["children"] == records[i][0]["children"]
            if i == 1:
                frame("login")

        if i < 2:
            # No pulse caught this bag in transit. Require both direct witnesses.
            start = prior
            expect("public", shop, False)
            returned = frame("bagReview")
            expect("review", bag, 0, False, loose)
            lift = iter(boot["lift"])
            tick = start["utc"]
            for phase in ("drop", "return"):
                tag, *values = next(lift).split("\t")
                n, when, player, pack, target, count = map(int, values)
                assert tag == phase and tick <= when <= returned["utc"]
                assert (n, player, pack, target, count) == (0, first["player"], first["bag"], bag, 1)
                assert next(lift).split("\t") == ["inside", str(bag), str(sample), "7"]
                tick = when
            assert next(lift, None) is None
            frame("sellBefore")
            expect("public", shop, False)
            after = frame("sellAfter")
            expect("window", False, loose)
            bid = rows.take("bid")
            assert bid[1:] == [str(shop), str(bought), "1", str(loose), "True"]
            expect("visible", bought, loose)
            expect("purchase", shop, 1, 1)
            start = frame("sellReply")
            reply = rows.take("offer")
            stock, loose, delta = stock+1, loose-1, delta+1
            done = frame("sellDone")
            settle(dict(action="sell", fresh=after, line=bid), start, done, reply)
            if i == 1:
                frame("sellBefore")
                expect("public", shop, False)
                frame("sellAfter")
                expect("window", False, 0)
                expect("purchase", shop, 0, 0)
            frame("disconnect")
            frame("end")
            frame("saved")
        else:
            assert not boot.get("lift")
            frame("end")
        assert rows.tag() is None

    observed = set()
    before = after = 0
    for cut in (v for group in records for v in group):
        pack, items = cut["pack"], cut["children"]
        assert (pack, cut["actor"]) == (first["bag"], first["player"])
        gold = [(parent, n, hue) for parent, k, n, hue in items.values() if k == "Gold"]
        assert gold and all(p == pack and hue == 0 for p, _, hue in gold)
        coins = sum(n for _, n, _ in gold)
        metal = {u: v for u, v in items.items() if v[1] == "IronIngot"}
        if cut["utc"] < first["utc"]:
            assert not metal and bag not in items and coins == first["gold"]
            before += 1
            continue
        s = next(v for v in reversed(changes) if v["utc"] <= cut["utc"])
        assert items[bag] == (pack, "Bag", 1, 0x48E) and coins == s["gold"]
        expected = {sample: (bag, "IronIngot", 7, 0)}
        if s["units"]:
            expected[bought] = (pack, "IronIngot", s["units"], 0)
        assert metal == expected
        observed.add(s["utc"])
        after += 1
    assert len(observed) == len(changes) == 4 and before > 0
    print("property cuts before/after arrival", before, after, "bag", bag, "seven", sample, "loose", bought)
    print("shop clock", first["last"], "stock, loose, gold", [(s["stock"], s["units"], s["gold"]) for s in changes])


def challenge(data):
    """Second pass on lw263. Rewind the actual replies, then damage copies only."""
    from contextlib import redirect_stdout
    from copy import deepcopy
    from io import StringIO

    money, stock, units = 121, 65, 0
    frames = 0
    for boot in reversed(data["boots"]):
        for line in reversed(boot["market"]):
            r = line.split("\t")
            if r[0] == "offer":
                assert r[1:] == ["3", "1073741876", "1", "True"]
                money, stock, units = money-1, stock-1, units+1
            elif r[0] == "request":
                assert r[1:] == ["3", "1073741874", "2", "True"]
                money, stock, units = money+10, stock+2, units-2
            elif r[0] == "state":
                assert (int(r[27]), int(r[15]), int(r[31])) == (money, stock, units)
                frames += 1
    assert (money, stock, units, frames) == (129, 65, 0, 27)
    cases = [(0, "market", "ask", 3, "4"), (0, "market", "request", 3, "1"),
             (0, "market", "request", 4, "False"), (0, "market", "review", 2, "1"),
             (1, "market", "review", 3, "True"), (1, "market", "iron", 5, "False"),
             (0, "market", "bid", 2, "1073741872"), (0, "market", "visible", 2, "7"),
             (1, "market", "offer", 4, "False"), (1, "market", "offer", 2, "1073741872"),
             (0, "market", "state", 15, "62"), (2, "market", "state", 10, "639339398529868804"),
             (0, "lift", "inside", 3, "6"), (1, "lift", "return", 5, "1073741872"),
             (2, "market", "lot", 3, "1073741837"), (1, "property", "child", 5, "78"),
             (2, "property", "child", 5, "122"), (0, "market", "public", 2, "True")]
    for i, key, tag, col, value in cases:
        copy = deepcopy(data)
        stream = copy["boots"][i][key]
        pos = next(n for n, line in enumerate(stream) if line.startswith(tag+"\t"))
        fields = stream[pos].split("\t")
        assert fields[col] != value
        fields[col] = value
        stream[pos] = "\t".join(fields)
        try:
            with redirect_stdout(StringIO()):
                verify(copy)
        except AssertionError:
            continue
        raise AssertionError((i, key, tag, col, value))
    print("reverse frames", frames, "rejected changes", len(cases))


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:-1] in ([], ["--controls"]) and len(sys.argv) >= 2
    receipt = read(sys.argv[-1])
    verify(receipt)
    if len(sys.argv) == 3:
        challenge(receipt)
