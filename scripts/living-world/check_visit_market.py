"""Reconstruct the two sterile in-person visits from menu, reply, balance and custody records."""
import sys
from datetime import datetime

from check_party import disconnect, belongings
from check_visit import point, fields, unique, verify_boxes, inspect_sequence
from check_scale import row, read
import viewer

second = 10**7
shops = ("Blacksmith", "IronWorker")
names = ("event stage local shop role map sx sy sz kind last normal special lines price stock limit "
         "accept tables player pmap x y z region live bag gold bank stacks item units utc").split()
catalog = "shop role map kind last normal special lines price stock limit accept tables".split()
holding = "player bag gold bank stacks item units".split()


def same(a, b, keys):
    for k in keys:
        assert a[k] == b[k], (a["stage"], b["stage"], k, a[k], b[k])


def state(cells, roles=shops):
    r = row(names, cells)
    assert r["event"] == "state" and r["kind"] == "Local"
    assert r["normal"] == 7200*second and r["special"] == 900*second
    assert 0 < r["last"] <= r["local"] and 0 <= r["stock"] <= r["limit"]
    assert r["role"] in roles and r["map"] == 1 and 0 < r["shop"] != r["player"]
    assert 0 <= r["accept"] <= r["tables"] and r["lines"] >= 0
    assert r["stacks"] in (0, 1) and (r["item"] > 0) == (r["units"] > 0) == bool(r["stacks"])
    assert r["live"] in ("True", "False") and r["gold"] >= 0
    return r


def clock(a, b, predicate):
    # The first comparison short-circuits PublicRegion. Never infer False from its absence.
    age = a["local"] - a["last"]
    assert a["local"] <= b["local"] and a["kind"] == b["kind"]
    if predicate is None:
        assert b["local"] - a["last"] > a["normal"]
        due = True
    else:
        assert predicate in ("True", "False") and age <= a["normal"]
        due = predicate == "True" and age > a["special"]
        if not due:
            assert predicate == "False" or b["local"] - a["last"] <= a["special"], "boundary"
    if due:
        assert a["local"] <= b["last"] <= b["local"] and b["last"] > a["last"]
    else:
        same(a, b, catalog)
    return due, age/second


def menu(a, after, lines, report, public):
    buy = a["stage"] == "buyBefore"
    same(a, after, holding + "shop role map sx sy sz normal special pmap x y z region live".split())
    due, age = clock(a, after, public)
    assert len(report) == 4 and int(report[2]) >= int(report[3]) == len(lines) <= 1
    assert report[0] == ("retail" if buy else "purchase")
    assert all(int(v[1]) == a["shop"] for v in lines+[report])
    assert after["lines"] in (0, 1), "Unresolved duplicate retail rows"
    if buy:
        assert int(report[2]) > 0 and bool(lines) == bool(after["stock"])
    elif lines:
        assert after["accept"] and lines[0][-1] == "True"
        assert int(lines[0][2]) == a["item"] and int(lines[0][4]) == a["units"]
    if lines:
        line, = lines
        assert len(line) == (7 if buy else 6) and line[0] == ("ask" if buy else "bid")
        assert int(line[2]) > 0 and int(line[3]) > 0
        if buy:
            assert int(line[4]) == after["stock"]
    was, now = bool(a["accept"]), bool(after["accept"])
    change = ("retained" if was else "new") if now else ("withdrawn" if was else "absent")
    return dict(action="buy" if buy else "sell", role=a["role"], due=due, age=age, public=public,
                region=a["region"], prior=a, fresh=after, change=change, line=lines[0] if lines else None,
                count=int(report[2]), reply=None)


def settle(contact, start, done, reply):
    buy = contact["action"] == "buy"
    assert start["stage"] == contact["action"]+"Reply" and done["stage"] == contact["action"]+"Done"
    line = contact["line"]
    assert line and len(reply) == 5 and reply[-1] == "True" and reply[1:3] == line[1:3]
    assert reply[0] == ("request" if buy else "offer") and int(reply[1]) == start["shop"]
    same(contact["fresh"], start, catalog + holding)
    same(start, done, [k for k in catalog if k != "stock"] + "player bag bank pmap x y z".split())
    qty, unit_price = int(reply[3]), int(line[3])
    assert 0 < qty <= int(line[4])
    paid = (start["gold"]-done["gold"]) * (1 if buy else -1)
    units = (done["units"]-start["units"]) * (1 if buy else -1)
    shelf = (start["stock"]-done["stock"]) * (1 if buy else -1)
    if paid == units == 0:
        assert not shelf
        same(start, done, holding)
    else:
        assert paid == qty*unit_price and qty == units
        assert shelf == qty if buy else 0 <= shelf <= min(qty, start["limit"]-start["stock"])
        if not buy and done["units"]:
            assert done["item"] == start["item"]
        if buy:
            assert not start["units"] and done["item"] and done["item"] != int(line[2])
    contact["reply"] = dict(requested=qty, paid=paid, units=units, shelf=shelf, done=done, start=start)


class Stream:
    def __init__(self, boot):
        self.lines = [x.split("\t") for x in boot["market"]]
        self.cursor = 0
        self.states = []

    def tag(self):
        return self.lines[self.cursor][0] if self.cursor < len(self.lines) else None

    def take(self, event):
        assert self.tag() == event, (self.cursor, self.tag(), event)
        self.cursor += 1
        return self.lines[self.cursor-1]

    def snapshot(self, stage):
        s = state(self.take("state"))
        assert s["stage"] == stage, (s["stage"], stage)
        if self.states:
            last = self.states[-1]
            assert last["utc"] <= s["utc"] and last["local"] <= s["local"]
            if stage not in ("sellDone", "buyDone"):
                same(last, s, [k for k in holding if k != "bank"])
        assert s["bank"] in (-1, 0)
        self.states.append(s)
        return s

    def both(self, stage):
        pair = [self.snapshot(stage) for _ in shops]
        assert tuple(s["role"] for s in pair) == shops and pair[0]["shop"] != pair[1]["shop"]
        same(*pair, holding + "live pmap x y z region".split())
        return {r["role"]: r for r in pair}

    def present(self, action):
        s = self.snapshot(action)
        assert s["live"] == "True" and s["pmap"] == 1
        assert max(abs(s["x"]-s["sx"]), abs(s["y"]-s["sy"])) <= 10
        return s

    def contact(self):
        action = self.lines[self.cursor][1]
        assert action in ("buyBefore", "sellBefore")
        prefix = action[:-6]
        prior = self.present(action)
        public = None
        if self.tag() == "public":
            _, who, public = self.take("public")
            assert int(who) == prior["shop"]
        after = self.present(prefix+"After")
        detail = "ask" if prefix == "buy" else "bid"
        lines = []
        while self.tag() == detail:
            lines.append(self.take(detail))
        report = self.take("retail" if prefix == "buy" else "purchase")
        visit = menu(prior, after, lines, report, public)
        if self.tag() == "state" and self.lines[self.cursor][1] == prefix+"Reply":
            start = self.present(prefix+"Reply")
            reply = self.take("request" if prefix == "buy" else "offer")
            done = self.present(prefix+"Done")
            settle(visit, start, done, reply)
        return visit


def session(boot, previous, history):
    events = Stream(boot)
    index = boot["index"]
    if index == 0:
        guide = events.take("guide")
        assert tuple(map(int, guide[2:])) in ((3568, 3404, 0), (3566, 3404, 0))
        first = active = events.both("arrival")
        for r, coords in zip(first.values(), ((3000, 1027, 0), (2996, 1031, 0))):
            assert (r["sx"], r["sy"], r["sz"]) == coords
            assert (r["pmap"], r["x"], r["y"], r["z"]) == (1, 2999, 1030, 0)
    else:
        first = active = events.both("loaded")
        for role, s in first.items():
            same(previous[role], s, catalog + holding + ["sx", "sy", "sz"])
            assert s["live"] == "False" and s["pmap"] == 127
        if index == 1:
            active = events.both("login")
            for role in shops:
                same(first[role], active[role], catalog)
    latest = dict(active)
    contacts = []
    if index < 2:
        assert all(r["live"] == "True" for r in active.values())
        while events.tag() == "state" and events.lines[events.cursor][1] != "disconnect":
            c = events.contact()
            key = c["role"]
            same(latest[key], c["prior"], catalog)
            latest[key] = c["reply"]["done"] if c["reply"] else c["fresh"]
            contacts.append(c)
        leave = events.both("disconnect")
        for role in shops:
            same(latest[role], leave[role], catalog)
        assert point(unique(history, "disconnect")) == tuple(leave[shops[0]][k] for k in ("pmap", "x", "y", "z"))
        login, stop = (unique(history, k)["utc"] for k in ("login", "disconnect"))
        assert all(login <= c["prior"]["utc"] <= c["fresh"]["utc"] <= stop for c in contacts)
    end = events.both("end")
    for role in shops:
        same(latest[role], end[role], catalog)
        assert end[role]["live"] == "False"
    last = end
    if index < 2:
        last = events.both("saved")
        for role in shops:
            same(end[role], last[role], catalog + holding + ["sx", "sy", "sz"])
    assert not events.tag() and all(s["player"] == first[shops[0]]["player"] and s["bag"] == first[shops[0]]["bag"]
                                    for s in events.states)
    return dict(first=first, end=end, last=last, contacts=contacts, states=events.states)


def property_history(records, sessions):
    # Inventory is observed independently of the menu. Each cut must correspond to a real balance.
    prior = base = None
    for cuts, visit in zip(records, sessions):
        if prior:
            assert prior == cuts[0]["children"]
        opening = visit["first"][shops[0]]
        snapshots = [opening] + [c["reply"]["done"] for c in visit["contacts"] if c["reply"]]
        history = []
        for cut in cuts:
            assert cut["actor"] == opening["player"] and cut["pack"] == opening["bag"]
            goods = cut["children"]
            gold, iron, remainder = 0, {}, {}
            for uid, (parent, name, qty, hue) in goods.items():
                if name == "Gold":
                    assert parent == cut["pack"]
                    gold += qty
                elif name == "IronIngot":
                    assert parent == cut["pack"]
                    iron[uid] = qty
                else:
                    remainder[uid] = goods[uid]
            if base is None:
                base = remainder
            assert remainder == base
            t = cut["utc"]
            actual = (gold, iron)
            # A cut sharing a clock tick with a payment can be on either side of it.
            possible = [(s["gold"], {s["item"]: s["units"]} if s["item"] else {})
                        for i, s in enumerate(snapshots)
                        if (i == 0 or t >= s["utc"]) and
                        (i+1 == len(snapshots) or t <= snapshots[i+1]["utc"])]
            assert actual in possible, (t, actual, possible)
            if not history or history[-1] != actual:
                history.append(actual)
        final = snapshots[-1]
        assert history[-1] == (final["gold"], {final["item"]: final["units"]} if final["item"] else {})
        print("independent cuts", len(cuts), "changes", history)
        prior = cuts[-1]["children"]


def gap(data, first, following):
    interval = data["marketVisit"]["gap"]
    assert isinstance(interval, dict), "No exposure to a natural cold deadline"
    left = max(s["last"]+s["normal"]-s["local"] for s in first["end"].values())
    planned = left//second + 5
    assert 0 < left <= 7200*second and interval["seconds"] == planned <= interval["elapsed"]
    begin, end = (datetime.fromisoformat(interval[k]) for k in ("begin", "end"))
    assert abs((end-begin).total_seconds()-interval["elapsed"]) < 1
    for name in shops:
        a, b = first["last"][name], following["first"][name]
        assert b["local"]-a["last"] > a["normal"] and b["utc"]-a["utc"] >= planned*second
    print("cold offline seconds", interval["elapsed"])


def disconnected_save(boot):
    # The tool and street visits leave Visit.EarlyFinish intact. This cut never verifies logout.
    history = inspect_sequence(boot, True, ["connect", "login", "disconnect"])
    left, end, saved = [unique(history, phase) for phase in ("disconnect", "end", "saved")]
    assert point(left) == point(end) == point(saved) == (1, 2999, 1030, 0)
    assert end["clients"] == saved["clients"] == 0
    assert 6*second <= end["utc"]-left["utc"] <= saved["utc"]-left["utc"] < 300*second
    return history, dict(completed=False, seconds=(saved["utc"]-left["utc"])/second,
                         state="disconnected save, logout censored")


def client_records(data, iron=False, armor=False, tool=False, street=(), deficit=False, choices=False):
    a, v, boots = data["args"], data["viewer"], data["boots"]
    assert data["success"] and sum((iron, armor, tool, bool(street), choices)) <= 1
    assert a.get("visit_choices", False) == choices
    assert a.get("deficit_only", False) == deficit and (not deficit or iron and not a.get("single_lot"))
    assert (a["visit_market"], a.get("visit_iron", False), a.get("visit_armor", False),
            a.get("visit_tool", False), a.get("visit_street", False)) == (
                not (iron or armor or tool or street or choices), iron, armor, tool, bool(street))
    assert a["world"] == "empty" and a["probe"] == "Visit"
    assert a["cold"] and a["cpu"] == "six" and a["arch"] == "x86" and a["seconds"] == 480
    assert data["port"] == 39274 and not data["edits"] and len(boots) == 3
    assert v["engine"] == viewer.engine_pin and v["assets"] == viewer.assets_pin
    assert (v["access"], v["count"], v["files"], v["originalProfiles"], v["authoritative"], v["plugins"]) == (
        "Player", 282, 270, 0, 22, 0)
    if street:
        assert "VisitStreet" in data["probes"] and len(street) == len(set(street)) == 2
    else:
        assert "VisitMarket" in data["probes"] and data["marketVisit"]["BaseVendor"][0] != data["marketVisit"]["BaseVendor"][1]
    histories, inventories, exits, personal = [], [], [], []
    equipped = None
    for i, b in enumerate(boots):
        assert b["index"] == i
        counts = [r["residents"] for r in b["rows"]]
        assert counts == [r["bodies"] for r in b["rows"]] == sorted(counts)
        assert set(counts) == ({0, 2} if street and i == 0 else {len(street)})
        complete = any(s.startswith("logout\t") for s in b["visit"])
        interrupted = tool or street or deficit or choices
        history, leave = disconnected_save(b) if interrupted and i < 2 and not complete else disconnect(b, complete)
        exits.append(leave)
        if i < 2:
            assert b["save"] and b["pair"]["sequence"] == i+1 and not b["nativeLogout"]
        else:
            assert not b["save"] and "pair" not in b
        if i:
            assert b["previous"] == boots[0]["pair"] and history[0]["map"] == 127
            prior = histories[-1][-1]
            assert all(prior[k] == history[0][k] for k in fields[2:] if k != "map" or exits[-2]["completed"])
        if i == 0:
            assert not history[0]["slots"] and point(unique(history, "login")) == (1, 3579, 3423, 0)
        if i == 1:
            assert point(unique(histories[0], "disconnect")) == point(unique(history, "login"))
        visitor, inventory = belongings(b, history, set(street))
        personal.append(visitor)
        if i:
            assert inventories[-1][len(histories[-1])] == inventory[1]
        for items in inventory.values():
            worn = {k: v for k, v in items.items() if v[0] != "BankBox"}
            if equipped is None:
                equipped = worn
            assert worn == equipped
        histories.append(history)
        inventories.append(inventory)
    print("logout", exits)
    return histories, verify_boxes(personal, histories, inventories)


def verify(data):
    histories, records = client_records(data)
    sessions = []
    previous = None
    for b, history in zip(data["boots"], histories):
        session_data = session(b, previous, history)
        sessions.append(session_data)
        previous = session_data["last"]
    property_history(records, sessions)
    first, returning, _ = sessions
    gap(data, first, returning)
    first_buy = first["contacts"][0]
    assert first_buy["action"] == "buy" and first_buy["role"] == "Blacksmith"
    assert first_buy["reply"] and first_buy["reply"]["units"] > 0
    asset = first_buy["reply"]["done"]["item"]
    for i, visit in enumerate((first, returning)):
        assert bool(i) == bool(visit["first"][shops[0]]["units"])
        assert visit["last"][shops[0]]["item"] == asset
        for role in shops:
            visits = [c for c in visit["contacts"] if c["role"] == role]
            assert visits and any(c["action"] == "sell" for c in visits)
            if i:
                assert visits[0]["action"] == "sell" and visits[0]["due"]
            for j, c in enumerate(visits):
                assert c["due"] == (bool(i) and not j)
                if c["action"] == "sell":
                    assert c["prior"]["item"] == asset and c["prior"]["units"]
                m = c["reply"]
                print(i, role, c["action"], c["region"], round(c["age"], 3), c["due"], c["change"],
                      "shelf before/after", c["prior"]["stock"], c["fresh"]["stock"],
                      "listed", c["line"], "settlement",
                      None if not m else tuple(m[k] for k in ("requested", "paid", "units", "shelf")))
    assert any(c["action"] == "buy" and c["role"] == "Blacksmith" for c in returning["contacts"])
    return sessions


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]
    for path in sys.argv[1:]:
        data = read(path)
        print(data["args"]["label"], data["source"])
        verify(data)
