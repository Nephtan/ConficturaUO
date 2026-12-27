"""Trace each synthetic public iron receipt to the selected items and both cold pairs."""
from collections import deque
import sys
from check_birth import property_cuts
from check_scale import read
from check_visit_market import client_records, state, same, catalog, second


def lift_history(boot, cuts, history, bag, snapshots, single, bounds, expected=None):
    """Validate the actual handoff separately from pulse sampling and from payment."""
    entries = deque(t.split("\t") for t in boot.get("lift", []))
    i = boot["index"]
    cursors, returns = {}, []
    state_at = {r["utc"]: r for r in snapshots}
    timed = sorted(state_at)
    occupied = [n for n, v in enumerate(history, 1) if v["slots"]]
    assert len(occupied) == len(cuts)
    pending = carrying = None
    previous = 0
    while entries:
        action, sample, utc, actor, pack, uid, count = entries.popleft()
        sample, utc, actor, pack, uid, count = map(int, (sample, utc, actor, pack, uid, count))
        assert previous <= utc and timed[0] <= utc and action in ("cursor", "drop", "return")
        previous = utc
        assert bounds and bounds[0][0] <= utc <= bounds[0][1]
        showing = state_at[max(x for x in timed if x <= utc)]
        assert (actor, pack, uid) == (showing["player"], showing["bag"], bag)
        held = {}
        for _ in range(count):
            tag, owner, lot, n = entries.popleft()
            assert tag == "inside" and int(owner) == bag and int(lot) not in held
            held[int(lot)] = int(n)
        assert held == showing["held"] and count > 0
        if action == "cursor":
            assert pending is None and sample in occupied
            j = occupied.index(sample)
            assert j not in cursors and j+1 < len(cuts) and cuts[j]["phase"] == "pulse"
            assert cuts[j]["utc"] <= utc <= cuts[j+1]["utc"]
            assert carrying in (None, held)
            carrying = cursors[j] = held
        elif action == "drop":
            assert not sample and pending is None and carrying in (None, held)
            pending, carrying = held, None
        else:
            assert not sample and pending == held
            bounds.popleft()
            returns.append(sum(held.values()))
            pending = None
    assert pending is None and carrying is None
    if expected is not None or single or boot.get("lift"):
        if expected is None:
            expected = ([22, 9], [9], []) if single else ([21], [8], [])
        assert not bounds and returns == expected[i], returns
    print("returned stacks by total units", returns, "held samples", len(cursors))
    return cursors


def verify(data):
    histories, records = client_records(data, iron=True)
    single = data["args"].get("single_lot", False)
    excess = 6 if single else 5
    assert "CatalogCases" in data["probes"] and "gap" not in data["marketVisit"]
    first = bag = previous = prior = None
    sales, windows, pages, missing = [], [], [], []
    for i, b in enumerate(data["boots"]):
        events = deque(line.split("\t") for line in b["market"])
        _, box_events = property_cuts(b)
        snapshots = []
        times = {}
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
                assert i == 0 and container == bag and count == (2 if single else 7) and room == 16
                assert units == total
                if single:
                    assert (checked, units) in ((2, 22), (1, 13))
                else:
                    assert units == 3 * checked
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
                if single and not i:
                    assert preview and kind == "False"
                if single and preview:
                    assert list(preview.values()) == [3] and list(prior["held"].values()) == [9]
                    if not i:
                        # A preview was closed by the player. No sale reply before disconnect.
                        assert events[0][:2] == ["state", "disconnect"]
                        preview = None
                if preview == {}:
                    assert i == 1 and room == "0" and kind == "False"
                    preview = None
                continue
            x = state(events.popleft())
            stage = x["stage"]
            times.setdefault(stage, x["utc"])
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
                assert x["price"] == 5 and x["bank"] == 0
                assert sorted(x["held"].values()) == ([9, 13] if single else [3]*7)
            same(first, x, catalog + ["player", "bag", "stacks", "item", "units"])
            assert x["local"] - x["last"] <= 7200 * second
            boxes = [e[0] for e in box_events if int(e[2]) <= x["utc"]]
            assert x["bank"] == (records[i][0]["n"] if not boxes else 0 if boxes[-1] == "add" else -1)
            assert (x["x"], x["y"], x["z"]) == (2999, 1030, 0)
            assert sum(x["held"].values()) - x["left"] == excess and 0 <= x["left"] <= 16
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
            ["arrival", "sellReply", "sellDone", "sellBefore", "sellAfter"] +
            ([] if single else ["sellReply", "sellDone"]) + close,
            ["loaded", "login", "bagWindow", "sellReply", "sellDone", "sellBefore", "sellAfter"] + close,
            ["loaded", "end"])[i]
        assert predicates == (["arrival"] + (["sellDone"] if single else []) + ["sellBefore"],
                              ["login", "sellBefore"], [])[i]
        cuts = records[i]
        ranges = ([("arrival", "sellReply")] + ([("sellDone", "sellBefore")] if single else []),
                  [("login", "bagWindow")], [])[i]
        bounds = deque((times[a], times[b]) for a, b in ranges)
        cursors = lift_history(b, cuts, histories[i], bag, snapshots, single, bounds)
        if previous:
            assert previous == cuts[0]["children"]
        previous = cuts[-1]["children"]
        covered = 0
        for pos, cut in enumerate(cuts):
            if cut["utc"] < first["utc"]:
                continue
            contents = cut["children"]
            assert cut["pack"] == first["bag"] and cut["actor"] == first["player"]
            lifted = cursors.pop(pos, None)
            if lifted:
                assert bag not in contents and not any(v[1] == "IronIngot" for v in contents.values())
            elif bag not in contents:
                # Pack membership alone does not identify an item on a cursor.
                assert cut["phase"] == "pulse" and 0 < pos < len(cuts)-1
                before, after = cuts[pos-1], cuts[pos+1]
                assert bag in before["children"] and before["children"] == after["children"]
                assert contents == {k: v for k, v in before["children"].items() if k != bag and v[0] != bag}
                assert not any(before["utc"] <= v["utc"] <= after["utc"] for v in snapshots)
                missing.append((i, pos+1, cut["utc"]))
                continue
            else:
                assert contents[bag] == (cut["pack"], "Bag", 1, 0x48E)
            coins, owned = 0, lifted or {}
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
        assert not cursors and covered and (coins, owned) == (prior["gold"], prior["held"])
        print("verified property cuts", covered, "retained", owned)
    if single:
        assert pages == [(0, 22), (0, 13)] and windows == [(0, 3), (1, 3), (1, 0)]
        assert sales == [(0, False, 13), (1, True, 3)]
    else:
        assert pages == [(0, 21), (1, 21), (1, 18), (0, 18), (0, 15), (0, 12)]
        assert windows == [(0, 4), (1, 3), (1, 0)]
        assert sales == [(0, False, 12), (0, True, 1), (1, True, 3)]
    assert sum(prior["held"].values()) == excess and prior["left"] == 0
    print("same shop clock", prior["last"], "windows", windows, "sales", sales)
    return missing


def controls(data):
    """Counterfactuals only, on a copy of the cold login with a single 9-stack."""
    import io
    from contextlib import redirect_stdout
    from copy import deepcopy

    def accepts(d):
        with redirect_stdout(io.StringIO()):
            try:
                return not verify(d)
            except (AssertionError, ValueError, KeyError, IndexError):
                return False

    assert data["args"]["single_lot"] and accepts(data)
    trial = deepcopy(data)
    b = trial["boots"][1]
    drop, inside, returned, same_lot = b["lift"]
    assert inside == same_lot and drop.startswith("drop\t0\t")
    *_, pack, bag, n = drop.split("\t")
    assert n == "1" and inside.split("\t")[1] == bag
    last = int(drop.split("\t")[2])
    # All cuts have a character in the second boot. Model the last pulse before the handoff.
    k = max(int(v[1]) for v in (s.split("\t") for s in b["property"])
            if v[0] == "bank" and v[4] == "pulse" and int(v[2]) < last)
    changes, rejected = 0, 0
    changed = []
    for line in b["property"]:
        cells = line.split("\t")
        if int(cells[1]) == k:
            if cells[0] == "bank":
                assert cells[7] == pack
                stamp = int(cells[2]) + 1
                cells[-1] = str(int(cells[-1])-1)
            elif cells[0] == "child" and bag in cells[2:4]:
                changes += 1
                continue
        changed.append("\t".join(cells))
    assert changes == 2 and stamp < last
    b["property"] = changed
    assert not accepts(trial)
    b["lift"][:0] = ["\t".join(["cursor", str(k), str(stamp)] + drop.split("\t")[3:]), inside]
    assert accepts(trial)
    for field, replacement in (("property", data["boots"][1]["property"]),
                               ("lift", b["lift"] * 2), ("lift", b["lift"][:-2]),
                               ("lift", b["lift"][:2] * 2 + b["lift"][2:])):
        value, b[field] = b[field], replacement
        assert not accepts(trial)
        b[field] = value
        rejected += 1
    for j, line in enumerate(b["lift"]):
        del b["lift"][j]
        assert not accepts(trial)
        b["lift"].insert(j, line)
        rejected += 1
        cells = line.split("\t")
        for col in range(1, len(cells)):
            altered = list(cells)
            altered[col] = str(0 if col == 2 and cells[0] != "inside" else int(cells[col])+1)
            b["lift"][j] = "\t".join(altered)
            assert not accepts(trial), (line, col)
            b["lift"][j] = line
            rejected += 1
    print("Simulated held sample accepted, missing one rejected, other rejected changes", rejected)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]
    negative = sys.argv[1] == "--controls"
    paths = sys.argv[2:] if negative else sys.argv[1:]
    assert paths
    for path in paths:
        data = read(path)
        gaps = verify(data)
        assert not gaps, ("Settlement and cold checks passed, unresolved intervening property cuts", gaps)
        if negative:
            controls(data)
