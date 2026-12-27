"""Check the two ClassicUO pickaxe visits, the rejected basket and the final cold read."""
from collections import deque
from contextlib import redirect_stdout
from io import StringIO
import sys

from check_scale import read
from check_visit_iron import lift_history
from check_visit_market import Stream, catalog, client_records, same, second, state


def verify(data):
    assert data["dataTree"] == "aa997a85c1952fa308fd27dc8d7236f1f725f832"
    assert data["args"]["keep_register"] and all(b["forceCompile"] for b in data["boots"])
    assert "gap" not in data["marketVisit"] and "CatalogCases" not in data["probes"]
    histories, cuts = client_records(data, choices=True)
    first = last = bag = None
    paid = 0
    charges = {}
    for i, boot in enumerate(data["boots"]):
        rows = Stream(boot)
        snapshots = []
        bounds = deque()

        def expect(*values):
            assert rows.take(values[0]) == list(map(str, values)), values

        def frame(stage):
            nonlocal first, last, bag
            s = state(rows.take("state"), ("Tinker",))
            assert s["stage"] == stage and s["local"] - s["last"] < 900 * second
            if first is None:
                first = s
                assert (s["sx"], s["sy"], s["sz"], s["x"], s["y"], s["z"]) == (3001, 1029, 0, 2999, 1030, 0)
            same(first, s, catalog + "player bag sx sy sz x y z".split())
            if last:
                assert last["utc"] <= s["utc"] and last["local"] <= s["local"]
            closed = stage in ("loaded", "disconnect", "end", "saved")
            assert s["live"] == str(not closed)
            if not closed:
                assert s["region"] == "VillageRegion" and s["map"] == s["pmap"]
            assert s["gold"] == first["gold"] + paid and s["bank"] in (0, -1)
            room = int(not paid)
            expect("choice", stage, s["shop"], True, 1, 1, room, room, bool(i or closed))
            inventory = {}
            while rows.tag() == "pick":
                _, uid, count, uses, parent, owned = rows.take("pick")
                if bag is None:
                    bag = int(parent)
                    assert bag > 0 and bag != s["bag"]
                assert int(parent) == bag and int(uid) not in inventory and (count, owned) == ("1", "True")
                inventory[int(uid)] = int(uses)
            if stage == "arrival":
                charges.update(inventory)
                assert [charges[k] for k in sorted(charges)] == [1, 50]
            assert inventory == {k: v for k, v in charges.items() if not paid or v == 1}
            s["held"] = dict.fromkeys(inventory, 1)
            snapshots.append(s)
            last = s
            return s["utc"]

        def window(in_bag):
            expect("window", in_bag, int(not paid))
            prices = {}
            while rows.tag() == "bid":
                _, vendor, uid, price, count, owned = rows.take("bid")
                assert (int(vendor), count, owned) == (shop, "1", "True") and int(uid) not in prices
                expect("visible", uid, 1)
                prices[int(uid)] = int(price)
            expect("purchase", shop, len(prices), len(prices))
            assert prices == ({} if paid else {worn: 1, fresh: 8})

        def review(start):
            expect("public", shop, False)
            bounds.append((start, frame("bagReview")))
            expect("review", bag, 2, False, 1)

        if i == 0:
            _, actor, x, y, z = rows.take("guide")
            assert int(actor) > 0 and int(x) in (3568, 3566) and (y, z) == ("3404", "0")
            frame("arrival")
            shop = first["shop"]
            worn, fresh = sorted(charges)
            frame("sellBefore")
            expect("public", shop, False)
            frame("sellAfter")
            expect("shared", shop, 1)
            window(False)
            frame("sellReply")
            expect("offer", shop, worn, 1, True)
            expect("offer", shop, fresh, 1, True)
            expect("refused", shop, 1)
            review(frame("sellDone"))
            for n, amount in ((2, 9), (1, 8), (0, 0), (1, 1)):
                expect("selected", bag, 0, 2, n, n, amount, 1)
        else:
            assert cuts[i-1][-1]["children"] == cuts[i][0]["children"]
            frame("loaded")
            if i == 1:
                review(frame("login"))
                expect("shared", shop, 1)
                frame("bagWindow")
                window(True)
                frame("sellReply")
                expect("offer", shop, fresh, 1, True)
                paid = 8
                frame("sellDone")
                frame("sellBefore")
                expect("public", shop, False)
                frame("sellAfter")
                window(False)
        if i < 2:
            frame("disconnect")
        frame("end")
        if i < 2:
            frame("saved")
        assert rows.tag() is None

        cursors = lift_history(boot, cuts[i], histories[i], bag, snapshots, False, bounds, ([2], [2], []))
        for pos, cut in enumerate(cuts[i]):
            items = cut["children"]
            assert (cut["pack"], cut["actor"]) == (first["bag"], first["player"])
            visible = {k: v for k, v in items.items() if v[1] == "Pickaxe"}
            coins = sum(v[2] for v in items.values() if v[1] == "Gold")
            assert all(v[0] == first["bag"] and v[3] == 0 for v in items.values() if v[1] == "Gold")
            if cut["utc"] < first["utc"]:
                assert bag not in items and not visible and coins == first["gold"]
                continue
            prior = next((s for s in reversed(snapshots) if s["utc"] <= cut["utc"]), snapshots[0])
            assert coins == prior["gold"]
            if pos in cursors:
                assert bag not in items and not visible and cursors.pop(pos) == prior["held"]
            else:
                assert items[bag] == (first["bag"], "Bag", 1, 0x48E)
                assert visible == {k: (bag, "Pickaxe", 1, 0) for k in prior["held"]}
        assert not cursors
    print("shop", shop, "local clock", first["last"], "bag", bag, "worn/fresh", worn, fresh,
          "gold", first["gold"], last["gold"], "cuts", list(map(len, cuts)))


def challenge(data):
    # Second reconstruction from the final pack back across each actual reply.
    latest = data["boots"][2]["market"]
    last = next(s.split("\t") for s in reversed(latest) if s.startswith("state\t"))
    coins = int(last[27])
    held = {int(s.split("\t")[1]) for s in latest if s.startswith("pick\t")}
    assert len(held) == 1
    for b in reversed(data["boots"][:2]):
        lines = [s.split("\t") for s in b["market"]]
        bids = {int(r[2]): int(r[3]) for r in lines if r[0] == "bid"}
        offered = {int(r[2]) for r in lines if r[0] == "offer"}
        removed = offered - held
        assert len(removed) == b["index"]
        coins -= sum(bids[k] for k in removed)
        held |= removed
        assert held == set(bids)
        assert coins == int(next(r[27] for r in lines if r[:2] == ["state", "sellReply"]))
    print("reversed opening cash", coins, "originals", sorted(held))
    rejected = 0
    for b in data["boots"]:
        for field in ("market", "lift"):
            events = b.get(field, [])
            for index in range(len(events)):
                row = events.pop(index)
                try:
                    with redirect_stdout(StringIO()):
                        verify(data)
                except (AssertionError, ValueError, IndexError, KeyError):
                    rejected += 1
                else:
                    raise AssertionError(("lost receipt accepted", b["index"], field, index))
                finally:
                    events.insert(index, row)
    print("rejected missing market or handoff records", rejected)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) in (2, 3)
    data = read(sys.argv[-1])
    verify(data)
    if len(sys.argv) == 3:
        assert sys.argv[1] == "--controls"
        challenge(data)
