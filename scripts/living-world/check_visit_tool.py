"""Reconcile the registered lw257 visit. Check packet identities separately from carried tools."""
import contextlib
import copy
import io
import sys
from check_scale import read, row
from check_visit import unique
from check_visit_market import Stream, names, second, clock, client_records


class Tools(Stream):
    def __init__(self, boot, history, paid):
        super().__init__(boot)
        self.final = boot["index"] == 2
        self.history = history
        self.paid = paid

    def state(self, phase):
        s = row(names, self.take("state"))
        assert s["stage"] == phase and s["role"] == "Weaponsmith"
        assert (s["map"], s["sx"], s["sy"], s["sz"]) == (1, 3001, 1029, 0)
        assert (s["x"], s["y"], s["z"]) == (2999, 1030, 0)
        assert s["kind"] == "Local" and (s["normal"], s["special"]) == (7200*second, 900*second)
        assert abs(s["utc"] - s["local"] - 21600*second) < second
        assert 0 < s["last"] <= s["local"] < s["last"]+s["special"]
        assert s["tables"] == 9 and s["bank"] == (-1 if phase == "end" and self.final else 0)
        assert s["player"] == self.history[-1]["id"] and s["bag"] == self.history[-1]["bag"]
        assert not any(s[k] for k in "lines price stock limit accept stacks item units".split())
        online = phase not in ("loaded", "disconnect", "end", "saved")
        assert s["live"] == str(online)
        if online:
            assert unique(self.history, "login")["utc"] <= s["utc"] <= unique(self.history, "disconnect")["utc"]
            assert (s["region"], s["pmap"]) == ("VillageRegion", 1)
        else:
            expected = 127 if phase == "loaded" or self.final else 1
            assert s["pmap"] == expected
        if phase == "loaded":
            assert s["utc"] <= unique(self.history, "started")["utc"]
        elif phase in ("disconnect", "end", "saved"):
            assert s["utc"] >= unique(self.history, phase)["utc"]
            if phase == "disconnect":
                assert s["utc"] <= unique(self.history, "end")["utc"]
            if phase == "end" and not self.final:
                assert s["utc"] <= unique(self.history, "saved")["utc"]
        count = len(self.paid) + int(phase == "buyDone")
        assert s["gold"] == 110-22*count
        assert self.take("shelves")[1:] == [phase, "Pickaxe_3718_0_22_%s_9" % (2-count),
                                            "WarAxe_5040_0_29_4_4"]
        tools = set()
        for _ in range(count):
            cells = self.take("pick")
            assert cells[2:] == ["1", "50", "True", "True"]
            uid = int(cells[1])
            assert uid > 0 and uid != s["bag"] and uid not in tools
            tools.add(uid)
        owned = {uid for _, uid in self.paid}
        assert owned <= tools
        if phase == "buyDone":
            new, = tools - owned
            self.paid.append((s["utc"], new))
        self.states.append(s)
        return s

    def buy(self, pay):
        before = self.state("buyBefore")
        shop = str(before["shop"])
        assert self.take("public")[1:] == [shop, "False"]
        menu = self.state("buyAfter")
        assert not clock(before, menu, "False")[0]
        stock = 2-len(self.paid)
        assert bool(stock) == pay
        if pay:
            pick = self.take("ask")
            assert pick[1] == shop and pick[3:] == ["22", str(stock), "3718", "0"] and int(pick[2]) > 0
        war = self.take("ask")
        assert war[1] == shop and war[3:] == ["29", "4", "5040", "0"] and int(war[2]) > 0
        assert self.take("retail")[1:] == [shop] + [str(1+int(pay))]*2
        if pay:
            self.state("buyReply")
            assert self.take("request")[1:] == [shop, pick[2], "1", "True"]
            done = self.state("buyDone")
            assert len({int(pick[2]), int(war[2])} | {uid for _, uid in self.paid}) == 2+len(self.paid)
            print("display", pick[2], "physical", self.paid[-1][1], "paid", menu["gold"]-done["gold"])
        else:
            assert int(war[2]) not in {uid for _, uid in self.paid}
        return war[2]


def custody(cuts, first, paid):
    original = cuts[0][0]["children"]
    pack = first["bag"]
    coin, = (k for k, v in original.items() if v[1] == "Gold")
    assert original[coin] == (pack, "Gold", 110, 0)
    assert all(v[1] != "Pickaxe" for v in original.values())
    last = None
    for i, timeline in enumerate(cuts):
        if i:
            assert timeline[0]["children"] == last
        witnessed = set()
        for cut in timeline:
            assert (cut["actor"], cut["pack"]) == (first["player"], pack)
            expected = original.copy()
            count = 0
            for when, uid in paid:
                if when <= cut["utc"]:
                    assert uid not in expected
                    expected[uid] = pack, "Pickaxe", 1, 0
                    count += 1
            expected[coin] = pack, "Gold", 110-22*count, 0
            witnessed.add(count)
            last = cut["children"]
            assert expected == last
        assert witnessed == {i, min(2, i+1)}
        print("boot", i, "cuts", len(timeline), "closing", last[coin][2], "total carried", len(last))


def verify(data):
    assert data["source"] == "3f900ae7b8dd101f8f264b943670fa7fdd3846dc"
    assert data["dataTree"] == "1cb16a5062c18e140eb8b50713b30c10c0c6489b"
    assert not data["args"]["single_lot"] and not data["args"]["visit_party"]
    assert "gap" not in data["marketVisit"] and "CatalogCases" not in data["probes"]
    assert data["probes"]["VisitMarket"] == "843f1e695f6556b7e8051e90307f8a125e1b4b90878ee36759b4dc58c7bc60ad"
    assert data["marketVisit"]["ShopCatalog"] == [
        "98d02b6ee421d011d344f8a0ef55766f83c70a70aa155cf20bc633c5a63f1171",
        "6543c7815882f6493a7f7db786605a4a716b8d66c52a4a612590eb0b3f559da9"]
    histories, cuts = client_records(data, tool=True)
    paid = []
    previous = None
    for i, (boot, history) in enumerate(zip(data["boots"], histories)):
        assert not any(r["phase"] == "logout" for r in history)
        stream = Tools(boot, history, paid)
        if not i:
            assert stream.take("guide")[1:] == ["2", "3568", "3404", "0"]
            # In this receipt the ordinary roll selected the pick. Do not credit recovered access.
            assert stream.take("draw")[1:] == ["True"]
            legacy = stream.take("legacy")
            first = stream.state("arrival")
            assert 0 < first["player"] != first["shop"] > 0
            assert legacy[1:] == [str(first["shop"]), str(first["last"]), "2", "9"]
            stream.buy(True)
        else:
            stream.state("loaded")
            if i == 1:
                stream.state("login")
                war = stream.buy(True)
                assert stream.buy(False) == war
        if i < 2:
            stream.state("disconnect")
        stream.state("end")
        if i < 2:
            stream.state("saved")
        assert not stream.tag()
        for current in stream.states:
            assert all(current[key] == first[key] for key in ("player", "shop", "bag", "last"))
            if previous:
                assert previous["utc"] <= current["utc"] and previous["local"] <= current["local"]
            previous = current
    assert len(paid) == 2 and previous["gold"] == 66
    custody(cuts, first, paid)
    print("Checkout and cold custody only, original draw positive, neither logout observed")


def controls(data):
    failures = 0

    def reject(i, tag, change, stream="market"):
        nonlocal failures
        bad = copy.deepcopy(data)
        lines = bad["boots"][i][stream]
        if isinstance(tag, int):
            del lines[tag]
        else:
            offset = next(k for k, s in enumerate(lines) if s.startswith(tag+"\t"))
            fields = lines[offset].split("\t")
            if not change:
                lines.insert(offset, lines[offset])
            else:
                col, value = change
                assert fields[col] != value
                fields[col] = value
                lines[offset] = "\t".join(fields)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verify(bad)
        except AssertionError:
            failures += 1
            return
        raise AssertionError((i, tag, change))

    for i, boot in enumerate(data["boots"]):
        for k in range(len(boot["market"])):
            reject(i, k, None)
        for tag, col, value in (("pick", 1, "1"), ("pick", 3, "49"), ("pick", 4, "False"), ("pick", 5, "False"),
                                ("state", 10, "1"), ("state", 27, "0"), ("shelves", 3, "WarAxe_5040_0_29_3_4")):
            reject(i, tag, (col, value))
        reject(i, "child", (5, "1"), "property")
        if i:
            child = next(line for line in boot["property"] if "\tPickaxe\t" in line)
            reject(i, child.rsplit("\t", 2)[0], (3, "1"), "property")
        if i < 2:
            reject(i, "request", None)
            for col, value in ((2, "0"), (3, "2"), (4, "False")):
                reject(i, "request", (col, value))
            reject(i, "ask", (3, "21"))
            reject(i, "ask", (4, "3"))
            reject(i, "public", (2, "True"))
            t = next(int(s.split("\t")[1]) for s in boot["visit"] if s.startswith("disconnect\t"))
            reject(i, "end", (1, str(t+5*second)), "visit")
    reject(0, "draw", (1, "False"))
    reject(0, "legacy", (3, "3"))
    print("rejected", failures)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions")
    witness = read(sys.argv[-1])
    verify(witness)
    if "--controls" in sys.argv:
        controls(witness)
