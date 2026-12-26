"""Trace each synthetic public iron receipt to the selected items and both cold pairs."""
from collections import deque
import sys
from check_birth import property_cuts
from check_scale import read
from check_visit_market import client_records, state, same, catalog, second


def verify(data):
    _, records = client_records(data, iron=True)
    assert "CatalogCases" in data["probes"] and "gap" not in data["marketVisit"]
    first = bag = previous = prior = None
    sales, windows, pages, missing = [], [], [], []
    for i, b in enumerate(data["boots"]):
        events = deque(line.split("\t") for line in b["market"])
        _, box_events = property_cuts(b)
        snapshots = []
        preview = None

        def take(name):
            row = events.popleft()
            assert row[0] == name, (name, row)
            return row[1:]

        def follows(name):
            return events and events[0][0] == name

        if i == 0:
            guide = list(map(int, take("guide")))
            assert guide[1:] in ([3568, 3404, 0], [3566, 3404, 0])
        stages, predicates = [], []
        while events:
            if follows("public"):
                shop, flag = take("public")
                assert int(shop) == first["shop"] and flag == "False"
                predicates.append(stages[-1])
                continue
            if follows("selected"):
                container, page, count, checked, units, total, room = map(int, take("selected"))
                assert i == 0 and container == bag and count == 7 and room == 16
                assert units == total == 3 * checked
                pages.append((page, units))
                continue
            if follows("window"):
                kind, room = take("window")
                assert kind in ("True", "False") and preview is None
                assert stages[-1] == ("bagWindow" if kind == "True" else "sellAfter")
                assert int(room) == prior["left"] >= 0
                expected = {}
                available = int(room)
                for uid, count in sorted(prior["held"].items()):
                    if available:
                        expected[uid] = min(count, available)
                        available -= expected[uid]
                preview = {}
                while follows("bid"):
                    merchant, uid, price, full, owned = take("bid")
                    assert int(merchant) == first["shop"] and owned == "True" and price == "1"
                    assert int(full) == prior["held"][int(uid)]
                    item, quantity = map(int, take("visible"))
                    assert item == int(uid) and item not in preview
                    preview[item] = quantity
                assert preview == expected
                assert list(map(int, take("purchase"))) == [first["shop"], len(preview), len(preview)]
                windows.append((i, sum(preview.values())))
                if not preview:
                    assert i == 1 and room == "0" and kind == "False"
                    preview = None
                continue
            x = state(events.popleft())
            stage = x["stage"]
            stages.append(stage)
            tag, standing, remaining, room, mode = take("iron")
            assert tag == stage and standing == "True" and room == remaining
            assert mode == ("True" if i or stage in ("disconnect", "end", "saved") else "False")
            x.update(left=int(remaining), held={})
            while follows("lot"):
                uid, amount, owner = map(int, take("lot"))
                if bag is None:
                    bag = owner
                assert bag == owner != x["bag"] and uid not in x["held"] and amount > 0
                x["held"][uid] = amount
            if first is None:
                first = x
                assert x["role"] == "Blacksmith" and x["left"] == 16
                assert x["stock"] == x["limit"] == 16 and x["accept"] == x["lines"] == 1
                assert x["price"] == 5 and x["bank"] == 0 and list(x["held"].values()) == [3]*7
            same(first, x, catalog + ["player", "bag", "stacks", "item", "units"])
            assert x["local"] - x["last"] <= 7200 * second
            boxes = [e[0] for e in box_events if int(e[2]) <= x["utc"]]
            assert x["bank"] == (records[i][0]["n"] if not boxes else 0 if boxes[-1] == "add" else -1)
            assert (x["x"], x["y"], x["z"]) == (2999, 1030, 0)
            assert sum(x["held"].values()) - x["left"] == 5 and 0 <= x["left"] <= 16
            assert x["gold"] - first["gold"] == 16 - x["left"]
            if stage in ("sellReply", "sellDone", "sellBefore", "sellAfter", "bagWindow"):
                assert x["live"] == "True" and x["pmap"] == x["map"] and x["region"] == "VillageRegion"
                assert max(abs(x["x"] - x["sx"]), abs(x["y"] - x["sy"])) <= 3
            if prior:
                assert x["utc"] >= prior["utc"] and x["local"] >= prior["local"]
                if stage == "sellDone":
                    assert prior["stage"] == "sellReply" and prior["held"] == held
                    assert x["held"] == kept and x["gold"] == prior["gold"] + paid
                    assert x["left"] == prior["left"] - paid
                    sales.append((i, packet, paid))
                else:
                    same(prior, x, ["held", "gold", "left"])
            if stage == "sellReply":
                held = dict(x["held"])
                kept = dict(held)
                paid = 0
                packet = preview is not None
                chosen = set()
                while follows("offer"):
                    shop, serial, amount, by_packet = take("offer")
                    uid, n = int(serial), int(amount)
                    assert int(shop) == x["shop"] and by_packet == str(packet)
                    assert uid not in chosen and 0 < n <= kept[uid]
                    chosen.add(uid)
                    if packet:
                        assert n <= preview[uid]
                    else:
                        assert n == kept[uid] and pages[-1][1] <= x["left"]
                    kept[uid] -= n
                    if not kept[uid]:
                        del kept[uid]
                    paid += n
                assert 0 < paid <= x["left"] and events[0][:2] == ["state", "sellDone"]
                assert packet or paid == pages[-1][1]
                preview = None
            if len(stages) == 1 or stage == "sellDone":
                snapshots.append(x)
            prior = x
        assert preview is None
        print("boot", i, stages, "remaining / gold", prior["left"], prior["gold"])
        close = ["disconnect", "end", "saved"]
        assert stages == (
            ["arrival", "sellReply", "sellDone", "sellBefore", "sellAfter", "sellReply", "sellDone"] + close,
            ["loaded", "login", "bagWindow", "sellReply", "sellDone", "sellBefore", "sellAfter"] + close,
            ["loaded", "end"])[i]
        assert predicates == (["arrival", "sellBefore"], ["login", "sellBefore"], [])[i]
        cuts = records[i]
        if previous:
            assert previous == cuts[0]["children"]
        previous = cuts[-1]["children"]
        covered = 0
        for pos, cut in enumerate(cuts):
            if cut["utc"] < first["utc"]:
                continue
            contents = cut["children"]
            assert cut["pack"] == first["bag"] and cut["actor"] == first["player"]
            if bag not in contents:
                # Pack membership alone does not identify an item on a cursor.
                assert cut["phase"] == "pulse" and 0 < pos < len(cuts)-1
                before, after = cuts[pos-1], cuts[pos+1]
                assert bag in before["children"] and before["children"] == after["children"]
                assert contents == {k: v for k, v in before["children"].items() if k != bag and v[0] != bag}
                assert not any(before["utc"] <= v["utc"] <= after["utc"] for v in snapshots)
                missing.append((i, pos+1, cut["utc"]))
                continue
            assert contents[bag] == (cut["pack"], "Bag", 1, 0x48E)
            coins, owned = 0, {}
            for uid, (parent, kind, n, hue) in contents.items():
                if kind == "Gold":
                    assert parent == cut["pack"]
                    coins += n
                if kind == "IronIngot":
                    assert parent == bag and hue == 0
                    owned[uid] = n
            possible = [(v["gold"], v["held"]) for j, v in enumerate(snapshots)
                        if (j == 0 or v["utc"] <= cut["utc"]) and
                        (j + 1 == len(snapshots) or snapshots[j+1]["utc"] >= cut["utc"])]
            assert (coins, owned) in possible, (cut["utc"], coins, owned, possible)
            covered += 1
        assert covered and (coins, owned) == (prior["gold"], prior["held"])
        print("verified property cuts", covered, "retained", owned)
    assert pages == [(0, 21), (1, 21), (1, 18), (0, 18), (0, 15), (0, 12)]
    assert windows == [(0, 4), (1, 3), (1, 0)]
    assert sales == [(0, False, 12), (0, True, 1), (1, True, 3)]
    assert sum(prior["held"].values()) == 5 and prior["left"] == 0
    print("same shop clock", prior["last"], "windows", windows, "sales", sales)
    return missing


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]
    for path in sys.argv[1:]:
        gaps = verify(read(path))
        assert not gaps, ("Settlement and cold checks passed, unresolved intervening property cuts", gaps)
