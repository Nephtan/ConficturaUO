"""Validate the one-visitor party fixture. Keep refused, unaccepted and cut-short invites."""
from collections import Counter
import contextlib
import copy
import io
import json
import sys
import viewer
from check_visit import confirm_property, fields, inspect, inspect_sequence, point, unique, property_cuts
from check_scale import read, row

columns = ("phase ticks channel result clients player actor controller intent alive ownerAlive "
           "playerMap px py pz map x y z seats state linked members leader candidate member slot stance hold posted").split()
flags = "intent alive ownerAlive linked leader candidate member hold posted".split()


roster = ("Adventurer", "Mage", "Adventurer", "Socialite")
sites = ((1, 3001, 1028, 0), (1, 2997, 1032, 0), (1, 3001, 1032, 0), (1, 2997, 1028, 0))


def sample(s, company=False):
    r = row(columns + (["index", "job"] if company else []), s.split("\t"))
    r["witness"] = company
    if company:
        assert 0 <= r["index"] < len(roster) and roster[r["index"]] == r["job"]
    else:
        r.update(index=0, job="Adventurer")
    for key in flags:
        assert r[key] in ("True", "False")
        r[key] = r[key] == "True"
    assert r["alive"] and r["ownerAlive"] and 0 < r["player"] != r["actor"] and r["actor"] > 0
    assert r["clients"] in (0, 1)
    if r["phase"] in ("admitted", "login"):
        assert r["clients"] == 1
    if r["phase"] in ("loaded", "end", "saved"):
        assert r["clients"] == 0
    assert r["state"] in ("joined", "offered", "none")
    assert r["intent"] == (r["state"] == "joined")
    assert r["controller"] == (r["player"] if r["intent"] else 0)
    capacity = 3 if company else 1
    assert 0 <= r["seats"] <= capacity and 0 <= r["members"] <= r["seats"] + 1
    assert r["leader"] == (r["members"] > 0) and (not r["seats"] or r["leader"])
    if r["state"] == "none":
        assert not any(r[k] for k in ("linked", "member", "candidate", "hold", "posted"))
        assert r["stance"] == "-" and r["slot"] == "free" and r["seats"] <= (capacity if company else 0)
    else:
        accepted = r["state"] == "joined"
        assert r["seats"] >= 1 and r["linked"] and r["leader"]
        assert r["candidate"] != accepted and r["member"] == accepted
        assert 1 + accepted <= r["members"] <= r["seats"] + accepted
        assert r["slot"] == ("member" if accepted else "pending")
        assert r["stance"] in ("Aggressive", "Defensive", "Passive")
    if r["phase"] == "order":
        assert r["intent"] and r["channel"] in ("spoken", "party", "private") and r["clients"] == 1
        if r["result"] == "Stay":
            assert r["hold"] and r["posted"]
        if r["result"] in ("Follow", "Come"):
            assert not r["hold"]
        if r["result"] in ("Aggressive", "Defensive", "Passive"):
            assert r["stance"] == r["result"]
    elif r["phase"] == "attempt":
        assert r["clients"] == 1 and r["result"] in ("yes", "no") and r["state"] == "none"
        assert r["channel"] in ("menu", "target", "unknown")
    elif r["phase"] in ("entry", "decision"):
        assert company and r["clients"] == 1 and r["channel"] == "-" and r["result"] in ("below", "met")
        assert r["state"] == ("none" if r["phase"] == "entry" else "offered")
    else:
        assert r["result"] == r["channel"] == "-"
        if r["phase"] in ("offered", "answered", "declining"):
            assert company and r["clients"] == 1
            assert r["state"] in (("joined", "none") if r["phase"] == "answered" else ("offered",))
    return r


def moves(records):
    # Collapse repeated polls. A stop at the boundary is an unfinished observation.
    result, active = [], None
    for r in records:
        order = r["result"] if r["phase"] == "order" else None
        if active and (r["state"] != "joined" or order in ("Stay", "Follow", "Come", "Leave")):
            active["end"] = order or r["phase"]
            active = None
        if order in ("Stay", "Follow", "Come"):
            active = dict(order=order, channel=r["channel"], owner=[], actor=[], end="cut")
            result.append(active)
        if active:
            leader = tuple(r[k] for k in ("playerMap", "px", "py", "pz"))
            for who, place in (("owner", leader), ("actor", point(r))):
                if not active[who] or active[who][-1] != place:
                    active[who].append(place)
            if active["order"] == "Stay" and not r["posted"]:
                active["offPost"] = True
    return result


def summarize(records):
    attempts, orders, transitions, issues, state, pending = [], [], [], [], "none", None
    stage = None
    for r in records:
        if r["phase"] == "entry":
            assert stage is None and not pending
            stage = r["result"]
        if r["phase"] == "attempt":
            if pending:
                issues.append("earlier approval without a sampled offer")
            attempt = dict(route=r["channel"], start=r["ticks"], allowed=r["result"] == "yes",
                           outcome="refused" if r["result"] == "no" else "unobserved")
            attempts.append(attempt)
            attempt["threshold"] = stage or "not observed"
            if r["witness"]:
                assert not attempt["allowed"] or stage == "met"
            stage = None
            pending = attempt if attempt["allowed"] else None
            if attempt["route"] == "unknown":
                issues.append("invitation entry unknown")
        if r["phase"] == "decision":
            assert pending and pending["outcome"] == "waiting" and "second" not in pending
            pending["second"] = r["result"]
        if r["phase"] == "declining":
            assert pending and pending["outcome"] == "waiting"
            pending["declining"] = True
        if r["phase"] == "order":
            orders.append((r["channel"], r["result"]))
        if r["state"] == state:
            continue
        transitions.append((r["ticks"], state, r["state"]))
        if r["state"] == "offered":
            assert state == "none" and pending and pending["outcome"] == "unobserved"
            assert not r["witness"] or r["phase"] == "offered"
            pending["offered"] = r["ticks"]
            pending["outcome"] = "waiting"
        elif r["state"] == "joined":
            assert state == "offered" and pending
            if r["witness"]:
                assert r["phase"] == "answered" and pending["second"] == "met" and "declining" not in pending
            pending["outcome"] = "joined"
            pending["delayMs"] = (r["ticks"] - pending["start"])/10000
            assert pending["delayMs"] >= 1200
        else:
            assert pending
            pending["cleared"] = r["ticks"]
            if state == "offered":
                pending["outcome"] = "ended before acceptance"
            pending = None
        state = r["state"]
    assert not stage
    if pending:
        issues.append("outstanding approval or offer")
    return dict(attempts=attempts, orders=orders, moves=moves(records), transitions=transitions, gaps=issues)


def journey(b, player, records, size=1):
    columns = "phase ticks actor map x y z value".split()
    data = [row(columns, x.split("\t")) for x in b.get("origin", [])]
    assert all(u["ticks"] <= v["ticks"] for u, v in zip(data, data[1:]))
    assert all(r["actor"] == player and r["map"] == 1 for r in data
               if r["phase"] not in ("guide", "town", "forest"))
    order = [x["phase"] for x in data if x["phase"] != "walk"]
    complete = bool(data and data[-1]["phase"] == "logout")
    first = b["index"] == 0
    assert order == (["start", "forest", "guide", "seat", "card"] + ["town"] * size if first else []) + (
        ["logout"] if complete else [])
    if first:
        beginning, trial, guide, seat, card = (unique(data, kind) for kind in order[:5])
        assert point(beginning) == (1, 3579, 3423, 0) and beginning["value"] == seat["value"] == 0
        assert point(trial) == (1, 3581, 3421, 0) and trial["value"] == 0
        assert point(guide) in ((1, 3568, 3404, 0), (1, 3566, 3404, 0))
        assert point(seat) == (1, 3567, 3404, 0)
        assert point(card) == (1, 2999, 1030, 0) and card["value"] == 1
        towns = [r for r in data if r["phase"] == "town"]
        assert tuple(map(point, towns)) == sites[:size] and all(r["value"] == 1 for r in towns)
        assert towns[-1]["ticks"] < records[0]["ticks"] and records[0]["phase"] == "admitted"
        assert (records[0]["playerMap"], records[0]["px"], records[0]["py"], records[0]["pz"]) == point(card)
        walk = [beginning] + [r for r in data if r["phase"] == "walk"] + [seat]
        assert len(walk) > 2 and all(u["ticks"] <= v["ticks"] and
            max(abs(u["x"] - v["x"]), abs(u["y"] - v["y"])) <= 1 for u, v in zip(walk, walk[1:]))
    elif b["index"] == 2:
        assert not data
    return complete


def disconnect(b, complete):
    live = b["index"] < 2
    if not live:
        return inspect(b, False), "no client"
    if complete:
        history = inspect(b, True)
        stop = unique(history, "logout")
        assert stop["map"] == 1 and unique(history, "end")["map"] == 127
    else:
        # Never certify logout from this path. Only a full time-limit cut in
        # Britain before its five-minute timer may have a disconnected Player.
        history = inspect_sequence(b, True, ["connect", "login", "disconnect"])
        stop = unique(history, "saved")
        assert unique(history, "end")["map"] == 1 and b["rows"][-2]["ms"] >= 479000
        assert stop["clients"] == 0 and stop["map"] == 1
    last = unique(history, "disconnect")
    assert point(stop) == point(last) and 2929 <= last["x"] < 3056 and 985 <= last["y"] < 1128
    seconds = (stop["utc"]-last["utc"])/10000000
    assert 0 < seconds and (seconds >= 300) == complete
    return history, dict(completed=complete, seconds=seconds, state="logout" if complete else "right censored")


def belongings(b, history, actors):
    inventory, saves, templates = {}, [], []
    for line in b["steps"]:
        r = line.split("\t")
        if r[0] == "item":
            assert len(r) == 8 and r[7] == "True" and 1 <= int(r[1]) <= len(history)
            items = inventory.setdefault(int(r[1]), {})
            assert r[2] not in items
            items[r[2]] = tuple(r[3:7])
        elif r[0] == "template":
            assert r[2:] == ["0", "0", "1000", "1000", "0", "1000", "1000"]
            templates.append(int(r[1]))
        elif r[0] == "save":
            saves.append(r)
        else:
            assert r[0] == "rate" and len(r) == 20
    expected = [n for n, r in enumerate(history, 1) if r["slots"]]
    assert templates == list(inventory) == expected
    for n, items in inventory.items():
        p = history[n-1]
        assert str(p["bag"]) in items and len(items) == p["worn"]
    if b["index"] < 2:
        save, = saves
        assert save[2:] == ["False", "False", "1", "True", "True"]
        assert unique(history, "end")["utc"] <= int(save[1]) <= unique(history, "saved")["utc"]
        assert b["rows"][-1]["saves"] == len(b["strategies"]) == 1
        assert not b["rows"][-2]["saves"] and b["pair"]["files"] == 21
    else:
        assert not saves and not b["strategies"] and not b["rows"][-1]["saves"]
    # BankWitness captures all PlayerMobile changes, including resident admission.
    # Separate those exact callbacks, then audit the visitor as in every other visit.
    cuts, events = property_cuts(b)
    admissions = [r for r in events if int(r[3]) in actors]
    assert sorted(int(r[3]) for r in admissions) == (sorted(actors) if not b["index"] else [])
    for event in admissions:
        assert event[0] == "add" and event[5:] == ["0", "True", "True", "False", "ResidentRegistry.Admit"]
        assert 0 < int(event[1]) < len(cuts)
        assert cuts[int(event[1])-1]["utc"] <= int(event[2]) <= cuts[int(event[1])]["utc"]
    reserved = {int(r[4]) for r in admissions}
    assert len(reserved) == len(admissions) and not reserved.intersection(c["bank"] for c in cuts)
    for_player = [s for s in b["property"] if s.split("\t") not in admissions]
    return dict(property=for_player), inventory


def verify(data):
    a, v, boots = data["args"], data["viewer"], data["boots"]
    assert a.get("visit_party") and a["probe"] == "Visit" and a["world"] == "empty" and a["cold"]
    assert a["seconds"] == 480 and data["success"] and len(boots) == 3
    assert "offerSite" in data["probes"] and "originSite" in data["probes"]
    assert v["engine"] == viewer.engine_pin and v["assets"] == viewer.assets_pin
    assert (v["access"], v["count"], v["files"], v["originalProfiles"], v["authoritative"], v["plugins"]) == (
        "Player", 282, 270, 0, 22, 0)
    company = a.get("visit_company", False)
    size = len(roster) if company else 1
    original, past, ids, result, pending, residents = None, None, set(), [], False, {}
    personal, histories, inventories, equipped = [], [], [], None
    for i, b in enumerate(boots):
        records = [sample(s, company) for s in b["party"]]
        complete = journey(b, records[0]["player"], records, size)
        history, logout = disconnect(b, complete)
        members = [r for r in history if r["slots"]]
        player = members[0]["id"]
        assert all(r["id"] == player and r["bag"] == members[0]["bag"] for r in members)
        if past is not None:
            # Mobile.Deserialize sets the map to Internal when loading a present
            # Player. The saved coordinates must still be restored on reconnect.
            assert history[0]["map"] == 127
            assert all(past[k] == history[0][k] for k in fields[2:] if not (pending and k == "map"))
        pending = not complete
        past = history[-1]
        if i < 2:
            assert b["pair"]["sequence"] == i+1 and b["save"] and not b["nativeLogout"]
            if i == 0:
                leave = point(unique(history, "disconnect"))
            else:
                assert point(unique(history, "login")) == leave
        else:
            assert not b["save"] and "pair" not in b
        if i:
            assert b["previous"] == boots[0]["pair"]
        cuts, events = property_cuts(b)
        assert len(cuts) == len(members)
        for cut, person in zip(cuts, members):
            assert cut["actor"] == player and cut["pack"] == person["bag"] and cut["phase"] == person["phase"]
            if original is None:
                original = cut["children"]
                assert original
            assert cut["children"] == original
        assert all(prev["ticks"] <= r["ticks"] for prev, r in zip(records, records[1:]))
        ids.update((r["player"], r["actor"], r["index"]) for r in records)
        assert all(r["player"] == player for r in records)
        serials = {r["actor"] for r in records}
        assert len(ids) == len(serials) == size
        assert all(r["members"] == r["seats"] == 0 and r["state"] == "none" for r in records if r["phase"] in (
            "admitted", "login", "end", "loaded", "saved"))
        assert b["rows"][-1]["residents"] == b["rows"][-1]["bodies"] == size
        outcomes = []
        for j in range(size):
            one = [r for r in records if r["index"] == j]
            assert one and len({r["actor"] for r in one}) == 1
            if i:
                assert residents[j] == point(one[0])
            residents[j] = point(one[-1])
            milestones = [r["phase"] for r in one if r["phase"] not in (
                "change", "order", "attempt", "entry", "decision", "offered", "answered", "declining")]
            assert milestones == (["loaded"] if i else []) + (
                ["admitted" if not i else "login", "disconnect", "end", "saved"] if i < 2 else ["end"])
            result_one = summarize(one)
            result_one.update(actor=one[0]["actor"], job=one[0]["job"])
            outcomes.append(result_one)
        report = dict(roster=outcomes, gaps=[gap for o in outcomes for gap in o["gaps"]]) if company else outcomes[0]
        isolated, inventory = belongings(b, history, serials)
        if inventories:
            assert inventories[-1][len(histories[-1])] == inventory[1]
        personal.append(isolated)
        histories.append(history)
        inventories.append(inventory)
        for items in inventory.values():
            visible = {k: v for k, v in items.items() if v[0] != "BankBox"}
            if equipped is None:
                equipped = visible
            assert visible == equipped
        report["logout"] = logout
        report.update(cuts=len(cuts), bankEvents=len(events), stages=Counter(r["state"] for r in records))
        result.append(report)
    assert len(ids) == size
    confirm_property(personal, histories, inventories)
    return result


def challenge(data):
    cases = [(0, "party", "disconnect", 20, "invalid"), (0, "party", "admitted", 4, "0"),
             (0, "origin", "guide", 4, "0"), (0, "origin", "seat", 5, "3405"),
             (0, "origin", "card", 7, "2"), (0, "origin", "town", 7, "0"),
             (0, "origin", "forest", 7, "1"), (0, "visit", "disconnect", 7, "9999"),
             (1, "visit", "started", 6, "1"), (1, "visit", "login", 7, "9999"),
             (2, "party", "loaded", 6, "9999"), (0, "property", "add", 5, "1"),
             (0, "property", "add", 9, "ResidentRegistry.Admit"), (1, "property", "remove", 8, "False"),
             (1, "property", "child", 5, "9999"), (2, "steps", "item", 7, "False"),
             (1, "steps", "save", 6, "False"), (1, "party", "loaded", 16, "9999")]
    for i, b in enumerate(data["boots"][:2]):
        if data["args"].get("visit_company"):
            cases.extend([(i, "party", "change", 30, "9"), (i, "party", "end", 31, "Unknown")])
            for phase, column, value in (("answered", 7, "9999"), ("offered", 24, "False"),
                                         ("entry", 3, "unknown"), ("decision", 3, "unknown"),
                                         ("order", 2, "unknown")):
                if any(s.startswith(phase + "\t") for s in b["party"]):
                    cases.append((i, "party", phase, column, value))
        if any(s.startswith("attempt\t") for s in b["party"]):
            cases.extend([(i, "party", "attempt", 7, "9999"), (i, "party", "attempt", 19, "9999")])
        if any(s.startswith("logout\t") for s in b["visit"]):
            cases.append((i, "visit", "logout", 6, "127"))
        else:
            cases.extend([(i, "visit", "saved", 6, "127"), (i, "visit", "end", 6, "127")])
    for i, key, phase, column, value in cases:
        damaged = copy.deepcopy(data)
        lines = damaged["boots"][i][key]
        n = next(n for n, line in enumerate(lines) if line.startswith(phase + "\t"))
        parts = lines[n].split("\t")
        assert parts[column] != value
        parts[column] = value
        lines[n] = "\t".join(parts)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                verify(damaged)
        except AssertionError:
            continue
        raise AssertionError((i, key, phase, column))
    print("damaged copies rejected", len(cases))


if __name__ == "__main__":
    for name in sys.argv[1:]:
        data = read(name)
        result = verify(data)
        print(json.dumps(result, indent=2))
        assert not any(r["gaps"] for r in result)
        challenge(data)
