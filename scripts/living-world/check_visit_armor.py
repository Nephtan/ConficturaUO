"""Reconcile the lw248 Armorer visit. Its witnessed prices and quantities are receipt specific."""
import contextlib
import copy
import io
import sys

from collections import Counter
from check_scale import read, row
from check_visit import point, unique
from check_visit_market import Stream, names, second, same, holding, catalog, clock, client_records

types = ("WoodenKiteShield", "MetalShield", "Buckler")
goods = holding + ["samples"]
terms = catalog + ["quotes", "retail"]


def identity(line):
    kind, uid, name, art, hue = line
    assert name in types and int(uid) > 0 and int(art) > 0 and int(hue) == 0
    return int(uid), (name, int(art), int(hue))


class Armor(Stream):
    def snapshot(self, phase):
        state = row(names, self.take("state"))
        assert state["stage"] == phase and state["role"] == "Armorer" and state["map"] == 1
        assert state["kind"] == "Local" and state["normal"] == second*7200 and state["special"] == second*900
        assert 0 < state["last"] <= state["local"] < state["last"]+state["special"]
        assert state["live"] in ("True", "False") and state["gold"] >= 0 and state["bank"] in (-1, 0)
        assert 0 < state["player"] != state["shop"] > 0 and state["tables"] == 9
        assert not any(state[k] for k in ("lines", "price", "stock", "limit", "accept", "stacks", "item", "units"))
        record = self.take("armor")
        assert record[1:3] == [phase, str(state["shop"])] and len(record) == 6
        state["quotes"] = tuple(map(int, record[3:]))
        assert state["quotes"] == (17, 30, 12)
        package = self.take("shelves")
        assert package[1] == phase and len(package) > 2
        shelves = []
        for spec in package[2:]:
            item, *numbers = spec.rsplit("_", 5)
            art, hue, amount, held, maximum = map(int, numbers)
            assert item and art > 0 and amount > 0 and 0 <= held <= maximum
            shelves.append((item, art, hue, amount, held, maximum))
        assert len(shelves) == 39 and not any(t[0] == "WoodenKiteShield" for t in shelves)
        state["retail"] = shelves
        state["samples"] = {}
        while self.tag() == "shield":
            uid, product = identity(self.take("shield"))
            assert uid not in state["samples"]
            state["samples"][uid] = product
        self.states.append(state)
        return state

    def opening(self, action):
        before = self.present(action+"Before")
        assert self.take("public")[1:] == [str(before["shop"]), "False"]
        after = self.present(action+"After")
        assert not clock(before, after, "False")[0]
        same(before, after, terms + goods + "sx sy sz pmap x y z live region".split())
        return after

    def buy(self, pay):
        menu = self.opening("buy")
        offers = {}
        while self.tag() == "ask":
            shop, uid, price, qty, art, hue = map(int, self.take("ask")[1:])
            assert shop == menu["shop"] and uid not in offers and uid > 0 and price > 0 and qty > 0
            offers[uid] = art, hue, price, qty
        count = len(offers)
        assert count == 39
        assert tuple(map(int, self.take("retail")[1:])) == (menu["shop"], count, count)
        assert Counter(offers.values()) == Counter(line[1:5] for line in menu["retail"] if line[4])
        if not pay:
            return
        start = self.present("buyReply")
        same(menu, start, terms + goods)
        record = self.take("request")
        assert record[1] == str(start["shop"]) and record[3:] == ["1", "True"]
        self.preview = int(record[2])
        assert self.preview in offers
        chosen = offers[self.preview]
        done = self.present("buyDone")
        changes = [(x, y) for x, y in zip(start["retail"], done["retail"]) if x != y]
        assert len(start["retail"]) == len(done["retail"])
        assert len(changes) == 1
        (old, new), = changes
        assert old[0] == "LeatherArms" and old[3:5] == (80, 6)
        assert old[1:5] == chosen and old[4] > 0 and new == (*old[:4], old[4]-1, old[5])
        assert done["gold"] == start["gold"]-chosen[2] and start["samples"] == done["samples"]
        self.acquired = old[0], old[2]
        print("retail", count, "charged", chosen[2], old, new)

    def sell(self, pay):
        menu = self.opening("sell")
        bids = {}
        while self.tag() == "bid":
            record = self.take("bid")
            assert record[1] == str(menu["shop"]) and record[4:] == ["1", "True"]
            uid, price = map(int, record[2:4])
            assert uid in menu["samples"] and uid not in bids and price > 0
            bids[uid] = price
        shop, total, count = map(int, self.take("purchase")[1:])
        assert shop == menu["shop"] and total == 4 and count == len(bids) == len(types)
        # This particular player has ordinary quality, no adjustment. No general price identity implied.
        assert bids == {uid: menu["quotes"][types.index(name)]
                        for uid, (name, _, _) in menu["samples"].items()}
        if pay:
            start = self.present("sellReply")
            same(menu, start, terms + goods)
            record = self.take("offer")
            assert record[1] == str(start["shop"]) and record[3:] == ["1", "True"]
            uid = int(record[2])
            assert uid in bids and types.index(start["samples"][uid][0]) == min(
                types.index(start["samples"][other][0]) for other in bids)
            done = self.present("sellDone")
            assert done["gold"] == start["gold"]+bids[uid]
            assert done["samples"] == {k: v for k, v in start["samples"].items() if k != uid}
            same(start, done, terms)
            self.sold = uid
            print("paid", uid, start["samples"][uid], bids[uid], "shelf unchanged")
        return total, bids

    def reconcile(self, history, previous):
        for current in self.states:
            phase = current["stage"]
            assert abs(current["utc"]-current["local"]-21600*second) < second
            if previous is not None:
                assert previous["utc"] <= current["utc"] and previous["local"] <= current["local"]
                same(previous, current, catalog + ["player", "bag", "quotes"])
                if phase != "buyDone":
                    same(previous, current, ["retail"])
                if phase not in ("buyDone", "sellDone"):
                    same(previous, current, [k for k in goods if k != "bank"])
                if phase in ("loaded", "saved"):
                    same(previous, current, goods + "sx sy sz x y z".split())
            if phase in ("loaded", "disconnect", "end", "saved"):
                assert current["live"] == "False"
            else:
                assert current["live"] == "True" and current["region"] == "VillageRegion"
                assert (current["pmap"], current["x"], current["y"], current["z"]) == (1, 2999, 1030, 0)
                assert max(abs(current["x"]-current["sx"]), abs(current["y"]-current["sy"])) <= 3
                assert unique(history, "login")["utc"] <= current["utc"] <= unique(history, "disconnect")["utc"]
            previous = current
        assert not self.tag()
        return previous


def possessions(cuts, sessions):
    initial, returned, final = sessions
    arrival = initial.states[0]
    pack, samples = arrival["bag"], arrival["samples"]
    ancestors = cuts[0][0]["children"]
    assert not set(samples).intersection(ancestors)
    added = {uid: (pack, kind, 1, hue) for uid, (kind, _, hue) in samples.items()}
    # Identify the purchased item independently of its vendor display serial.
    last = cuts[0][-1]["children"]
    retail, = set(last)-set(ancestors)-set(added)
    name, hue = initial.acquired
    assert retail != initial.preview and last[retail] == (pack, name, 1, hue)
    transitions = [s for session in sessions for s in session.states if s["stage"] in ("arrival", "buyDone", "sellDone")]
    assert len(transitions) == 3
    previous = None
    touched = set()
    for index, timeline in enumerate(cuts):
        if previous:
            assert previous == timeline[0]["children"]
        for cut in timeline:
            assert (cut["actor"], cut["pack"]) == (arrival["player"], pack)
            now = cut["children"]
            count = sum(cut["utc"] >= s["utc"] for s in transitions)
            touched.add(count)
            expected = ancestors.copy()
            if count:
                expected.update(added)
            if count >= 2:
                expected[retail] = last[retail]
            if count == 3:
                del expected[returned.sold]
            gold = [r for r in now.values() if r[1] == "Gold"]
            assert all(v[0] == pack and v[3] == 0 for v in gold)
            assert sum(v[2] for v in gold) == (transitions[count-1] if count else arrival)["gold"]
            def objects(data):
                return {k: v for k, v in data.items() if v[1] != "Gold"}
            assert objects(now) == objects(expected), (index, cut["utc"])
            previous = now
        print("pack", index, "cuts", len(timeline), "gold", sum(v[2] for v in gold))
    assert touched == set(range(4))
    assert returned.sold not in previous and retail in previous and final.states[-1]["samples"] == {
        k: v for k, v in samples.items() if k != returned.sold}
    print("display", initial.preview, "carried", retail, "retained", sorted(final.states[-1]["samples"]))


def verify(data):
    assert not data["args"].get("single_lot") and not data["args"]["visit_party"]
    assert data["dataTree"] == "e1622e93fc106027a74a32ac0d6e93def7981ce3"
    assert data["source"] == "f84ec7f444012fd73cb18a0df21424dd227a6509"
    assert "gap" not in data["marketVisit"] and "CatalogCases" not in data["probes"]
    histories, inventories = client_records(data, armor=True)
    assert [sum(r["phase"] == "logout" for r in h) for h in histories] == [0, 1, 0]
    streams = []
    previous = None
    for i, (boot, history) in enumerate(zip(data["boots"], histories)):
        assert boot["forceCompile"]
        if i < 2:
            client = boot["client"]
            assert client["started"] and client["exit"] == 0 and 0 < client["established"] <= client["audits"]
        else:
            assert "client" not in boot
        stream = Armor(boot)
        streams.append(stream)
        if not i:
            assert tuple(map(int, stream.take("guide")[2:])) in ((3568, 3404, 0), (3566, 3404, 0))
            items = [identity(stream.take("sample")) for _ in range(3)]
            assert tuple(item[1][0] for item in items) == types and len(dict(items)) == 3
            start = stream.snapshot("arrival")
            assert start["gold"] == 146 and sum(t[4] for t in start["retail"]) == 298
            assert start["samples"] == dict(items)
            assert (start["x"], start["y"], start["z"]) == (2999, 1030, 0)
            assert (start["sx"], start["sy"], start["sz"]) in ((3001, 1029, 0), (3000, 1027, 0))
            stream.buy(True)
            preview = stream.sell(False)
            print("bids", preview)
        else:
            start = stream.snapshot("loaded")
            assert start["pmap"] == 127 and start["live"] == "False"
            if i == 1:
                stream.snapshot("login")
                stream.buy(False)
                assert stream.sell(True) == preview
        if i < 2:
            out = stream.snapshot("disconnect")
            assert point(unique(history, "disconnect")) == tuple(out[k] for k in ("pmap", "x", "y", "z"))
        stream.snapshot("end")
        if i < 2:
            stream.snapshot("saved")
        previous = stream.reconcile(history, previous)
    possessions(inventories, streams)
    assert sum(t[4] for t in previous["retail"]) == 297 and previous["gold"] == 83
    print("Retained", previous["shop"], "last", previous["last"], "closing gold", previous["gold"])


def controls(data):
    # A replayed acknowledgement, incorrect quantities or a lucky cash match must not pass.
    def changed(index, tag, column=None, value=None, occurrence=0):
        result = copy.deepcopy(data)
        entries = result["boots"][index]["market"]
        offset = [i for i, text in enumerate(entries) if text.startswith(tag+"\t")][occurrence]
        if column is None:
            del entries[offset]
        else:
            cells = entries[offset].split("\t")
            assert cells[column] != str(value)
            cells[column] = str(value)
            entries[offset] = "\t".join(cells)
        return result

    def rejects(variant):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verify(variant)
        except AssertionError:
            return 1
        raise AssertionError("Accepted corrupt Armorer history")

    failures = 0
    for i, flag in enumerate(("visit_armor", "visit_market", "visit_iron")):
        case = copy.deepcopy(data)
        case["args"][flag] = i != 0
        failures += rejects(case)
    for i in (0, 1):
        case = copy.deepcopy(data)
        case["boots"][i]["client"]["established"] = 0
        failures += rejects(case)
    for b in data["boots"]:
        i = b["index"]
        for k, text in enumerate(b["market"]):
            case = copy.deepcopy(data)
            del case["boots"][i]["market"][k]
            failures += rejects(case)
    for i in (1, 2):
        for tag, column, value in (("state", 10, 1), ("state", 27, 0), ("armor", 3, 1),
                                   ("shelves", 2, "LeatherArms_5069_0_80_6_6"), ("shield", 1, 7)):
            failures += rejects(changed(i, tag, column, value))
    for i, tag in ((0, "request"), (1, "offer")):
        for column, value in ((2, 0), (3, 2), (4, "False")):
            failures += rejects(changed(i, tag, column, value))
        case = copy.deepcopy(data)
        lines = case["boots"][i]["market"]
        lines.append(next(text for text in lines if text.startswith(tag+"\t")))
        failures += rejects(case)
    for i in (0, 1):
        for column, value in ((2, 0), (3, 0), (4, 2), (5, "False")):
            failures += rejects(changed(i, "bid", column, value))
    for i in (1, 2):
        for kind in ("LeatherArms", "Gold", "MetalShield"):
            case = copy.deepcopy(data)
            lines = case["boots"][i]["property"]
            idx = next(k for k, line in enumerate(lines) if "\t"+kind+"\t" in line)
            cells = lines[idx].split("\t")
            cells[5] = str(int(cells[5])+1)
            lines[idx] = "\t".join(cells)
            failures += rejects(case)
    print("rejected", failures)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions")
    witness = read(sys.argv[-1])
    verify(witness)
    if "--controls" in sys.argv:
        controls(witness)
