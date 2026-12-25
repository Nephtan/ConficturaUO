"""Cross-check ordinary client, server and persistence observations. Keep incomplete attempts failed."""
from collections import Counter
import contextlib
import copy
import io
import sys
from check_birth import property_cuts
from check_scale import read, row
import viewer

fields = ("phase utc slots clients id alive map x y z str dex int strLock dexLock intLock statCap skillCap "
          "base stamina mana hits bag worn med focus medLock focusLock").split()
lock_keys = "strLock dexLock intLock medLock focusLock".split()


def point(record):
    return tuple(record[k] for k in ("map", "x", "y", "z"))


def locks(record):
    return tuple(record[k] for k in lock_keys)


def inspect(b, player):
    return inspect_sequence(b, player, ["connect", "login", "disconnect", "logout"] if player else [])


def inspect_sequence(b, player, expected):
    assert b["audited"] > 0 and b["forceCompile"] and not b.get("forced")
    assert b["rows"][0]["kind"] == "started" and b["rows"][-1]["clients"] == 0
    assert all(x["accounts"] == 1 and x["clients"] <= int(player) and x["healthy"] == "True" and
               not x["carry"] for x in b["rows"])
    assert b["environment"][3:] == ["1", "1", "0", "True"]
    if player:
        c = b["client"]
        assert c["started"] and c["held"] == 282 and c["audits"] >= c["established"] > 0
        assert not c.get("watchdog") and c["exit"] == 0
    else:
        assert "client" not in b
    records = []
    for text in b["visit"]:
        pieces = text.split("\t")
        assert len(pieces) == (len(fields) if pieces[2] == "1" else 4)
        records.append(row(fields[:len(pieces)], pieces))
    assert all(a["utc"] <= z["utc"] for a, z in zip(records, records[1:]))
    assert [r["phase"] for r in records if r["phase"] in ("started", "pulse", "end", "saved")] == [
        x["kind"] for x in b["rows"]]
    assert [r["phase"] for r in records if r["phase"] in ("connect", "login", "disconnect", "logout")] == expected
    populated = [r for r in records if r["slots"]]
    assert populated and all(r["alive"] == "True" and 0 < r["id"] < r["bag"] and r["statCap"] == 250 and
                             r["skillCap"] == 10000 and r["clients"] <= int(player) for r in populated)
    print("boot", b["index"], "callbacks", Counter(r["phase"] for r in records),
          "world saves", b["rows"][-1]["saves"], "strategies", b["strategies"])
    return records


def unique(rows, phase):
    result, = (r for r in rows if r["phase"] == phase)
    return result


def details(b, records, mage=False):
    by_cut = {}
    saves, rates, actions = [], [], []
    templates = []
    for text in b["steps"]:
        s = text.split("\t")
        if s[0] == "item":
            assert len(s) == 8 and s[7] == "True" and 1 <= int(s[1]) <= len(records)
            items = by_cut.setdefault(int(s[1]), {})
            assert s[2] not in items
            items[s[2]] = tuple(s[3:7])
        elif s[0] == "template":
            if mage:
                assert s[2:] == ["0", "0", "1000", "1000", "500", "1000", "1000"]
            else:
                assert s[2:6] == ["500", "500", "1000", "1000"]
                assert s[6:] in ([], ["0", "1000", "1000"])
            templates.append(int(s[1]))
        elif s[0] == "report":
            assert mage
        elif s[0] == "save":
            saves.append(s)
        elif s[0] == "skill":
            actions.append(s)
        else:
            assert s[0] == "rate" and len(s) == 20
            rates.append(s)
    for n, r in enumerate(records, 1):
        items = by_cut.get(n, {})
        assert len(items) == r.get("worn", 0)
        if items:
            assert str(r["bag"]) in items
    if "property" in b:
        assert templates == list(by_cut)
    if b["index"] < 2:
        assert len(saves) == b["rows"][-1]["saves"] == len(b["strategies"]) == 1
        if "configuration" in b:
            assert not b["nativeLogout"] and saves[0][2:] == ["False", "False", "1", "True", "True"]
            assert unique(records, "logout")["utc"] <= unique(records, "end")["utc"] <= int(saves[0][1])
            assert int(saves[0][1]) <= unique(records, "saved")["utc"] and not b["rows"][-2]["saves"]
            assert not b["configuration"]["effective"]["started"]["logoutSave"]
        else:
            assert b["nativeLogout"] and saves[0][2:] == ["True", "True", "1", "True"]
            assert unique(records, "login")["utc"] < int(saves[0][1]) < unique(records, "logout")["utc"]
        assert b["save"] and b["pair"]["files"] == 21 and b["pair"]["sequence"] == b["index"] + 1
        n = records.index(unique(records, "login")) + 1
        last = by_cut[len(records)]
        print("objects added since login", [item for k, item in last.items() if k not in by_cut[n]],
              "removed", [item for k, item in by_cut[n].items() if k not in last])
    else:
        assert not b["save"] and not b["strategies"] and not b["rows"][-1]["saves"] and not saves
    print("rate origin", Counter(tuple(s[3:6] + s[14:]) for s in rates), "skill uses", actions)
    if b["index"] == 0:
        assert len(actions) == 1
        login = unique(records, "login")
        assert actions[0][2:] == [str(login["id"])] + [str(login["mana"])]*3 + ["False", "100000000"]
        assert login["utc"] < int(actions[0][1]) < unique(records, "disconnect")["utc"]
        assert len(rates) == 4
        prior = med = focus = 0
        for i, s in enumerate(rates):
            assert int(s[1]) < unique(records, "connect")["utc"]
            assert s[2:10] == [str(login["id"]), str(i >= 2), "True", "False", "0", "2", "0", "2"]
            assert s[14:] == ["True", "True"] + ["False"]*4
            old, total, m, f = map(int, s[10:14])
            assert old == prior and total == m + f
            print("creation", i, "gain tenths (meditation, focus)", m-med, f-focus)
            if "property" in b:
                assert m == f == total == 0, "Practice without recovery during initialization"
            else:
                assert 1 <= f-focus <= 4 and (1 <= m-med <= 4 if i >= 2 else m == med)
            prior, med, focus = total, m, f
        assert (med + 500*mage, focus) == (login["med"], login["focus"])
    else:
        assert not actions and not rates
    return by_cut


def verify_boxes(boots, histories, objects):
    result = []
    for i, (b, rows, inventory) in enumerate(zip(boots, histories, objects)):
        records, events = property_cuts(b)
        result.append(records)
        occupied = [n for n, r in enumerate(rows, 1) if r["slots"]]
        assert len(records) == len(occupied)
        bank = records[0]["bank"]
        assert (bank == -1) == (i == 0)
        print("boot", i, "bank callbacks", events)
        expected = [["add"]] if i == 0 else [["remove", "add"]]
        if i == 2:
            expected.append(["remove"])
        assert [x[0] for x in events] in expected
        cursor = 0
        for step, (n, cut) in enumerate(zip(occupied, records)):
            row = rows[n-1]
            assert (row["id"], row["phase"], row["bag"]) == (cut["actor"], cut["phase"], cut["pack"])
            assert row["utc"] <= cut["utc"]
            while cursor < len(events) and int(events[cursor][1]) == step:
                event = events[cursor]
                assert step and records[step-1]["utc"] <= int(event[2]) <= cut["utc"]
                assert int(event[3]) == cut["actor"] and event[5:7] == ["0", "True"]
                if event[0] == "remove":
                    assert bank == int(event[4]) and event[8:] == ["True", "Cleanup.Run"]
                    bank = -1
                else:
                    origin = "Announce.World_Login" if i < 2 else "Statistics.CollectStats"
                    assert bank == -1 and event[8:] == ["False", origin]
                    bank = int(event[4])
                cursor += 1
            # Exact raw identity at every cut. An empty box may turn over only with a verified event.
            boxes = {int(k): v for k, v in inventory[n].items() if v[0] == "BankBox"}
            assert boxes == ({} if bank == -1 else {bank: ("BankBox", "29", "1", "0")})
            assert cut["bank"] == bank and cut["n"] == (-1 if bank == -1 else 0)
        assert cursor == len(events)
    return result


def confirm_property(boots, histories, objects):
    preserved = None
    for records in verify_boxes(boots, histories, objects):
        for cut in records:
            if preserved is None:
                preserved = cut["children"]
                assert preserved
                print("carried items", len(preserved), "gold", sum(v[2] for v in preserved.values() if v[1] == "Gold"))
            assert cut["children"] == preserved


def check_reports(boots, histories):
    panels = []
    for i, (boot, history) in enumerate(zip(boots, histories)):
        observations = [s.split("\t") for s in boot["steps"] if s.startswith("report\t")]
        assert observations
        owned, changes = property_cuts(boot)
        first, last = history[0]["utc"], history[-1]["utc"]
        online, offline = (unique(history, "login")["utc"], unique(history, "disconnect")["utc"]) if i < 2 else (last, last)
        previous = first
        prior = None
        cached = ["0"]*5
        phases = []
        for s in observations:
            assert len(s) == 16
            now = int(s[2])
            assert previous <= now <= last
            previous = now
            active = online <= now < offline
            assert s[-1] == str(active) and int(active) <= int(s[5]) <= int(i < 2)
            # Rebuild identity, gold and bank independently of the reported balances.
            actor, bank, cash = -1, -1, 0
            if now >= owned[0]["utc"]:
                actor, bank = owned[0]["actor"], owned[0]["bank"]
                cash = sum(v[2] for v in owned[0]["children"].values() if v[1] == "Gold")
                for change in changes:
                    if int(change[2]) <= now:
                        bank = int(change[4]) if change[0] == "add" else -1
            assert list(map(int, s[6:10])) == [actor, cash, bank, 0]
            kind = s[1]
            if kind == "begin":
                assert not prior and s[10:15] == cached and s[3] == "0"
                prior = s
            elif kind == "done":
                assert prior and s[3:10] == prior[3:10] and s[-1] == prior[-1]
                prior = None
                assert s[10:14] == ["1", str(int(active)), "0", str(cash)]
                assert int(s[14]) > int(cached[-1])
                cached = s[10:15]
                phases.append((int(active), int(s[13])))
                if i == 2:
                    assert int(s[8]) == -1 and int(s[7]) > 0
            else:
                assert i < 2 and not prior and cached == s[10:15] and s[-1] == "True"
                assert s[11] == "1" and int(s[13]) == int(s[7]) > 0
                panels.append((i, kind, int(s[3])))
        assert not prior and phases
        print("boot", i, "online and gold", phases)
    assert [(kind, origin) for _, kind, origin in panels] == [
        ("open", 0), ("command", 0), ("close", 0), ("open", 3002), ("close", 3002)]
    assert panels[0][0] == panels[2][0] and panels[3][0] == panels[4][0]
    print("verified statistics panels", panels)


def check(data):
    args, boots = data["args"], data["boots"]
    assert args["probe"] == "Visit" and args["world"] == "empty" and args["cold"]
    assert len(boots) >= 2 and data["port"] == 39274
    v = data["viewer"]
    assert v["engine"] == viewer.engine_pin and v["assets"] == viewer.assets_pin
    assert (v["access"], v["count"], v["files"], v["originalProfiles"], v["authoritative"], v["plugins"]) == (
        "Player", 282, 270, 0, 22, 0)
    print(args["label"], data["source"][:10], "complete", data["success"], data.get("stop", ""))
    first, second = [inspect(b, True) for b in boots[:2]]
    assert not first[0]["slots"]
    login, leave = unique(first, "login"), unique(first, "disconnect")
    cold, back = second[0], unique(second, "login")
    assert point(login) == (1, 3579, 3423, 0) and point(leave) == point(back) != point(login)
    assert first[-1]["map"] == cold["map"] == 127
    assert all(first[-1][k] == cold[k] for k in fields[2:])
    assert all(leave[k] == back[k] for k in fields[4:] if k != "worn")
    assert login["worn"] == back["worn"] and leave["worn"] == unique(second, "disconnect")["worn"]
    assert all(r["id"] == login["id"] and r["bag"] == login["bag"] for r in first+second if r["slots"])
    mage = args.get("visit_report", False)
    assert mage == ("reportSite" in data["probes"])
    if mage:
        assert all(10 <= login[key] <= 60 for key in ("str", "dex", "int"))
        assert sum(login[key] for key in ("str", "dex", "int")) == 80
        for key, pool in (("str", "hits"), ("dex", "stamina"), ("int", "mana")):
            assert login[key]*2 == login[pool]
        assert login["med"] == 500 and login["focus"] == 0
    else:
        assert (login["str"], login["dex"], login["int"], login["hits"]) == (60, 10, 10, 120)
    assert locks(login) == ("Up",)*5
    assert locks(leave) == ("Up", "Down", "Locked", "Locked", "Up")
    assert locks(unique(second, "disconnect")) == ("Up", "Locked", "Up", "Up", "Up")
    practice = args.get("visit_practice", False)
    assert practice == ("practiceSite" in data["probes"])
    if practice:
        assert not mage and login["base"] == 1000
    else:
        assert all(r["base"] == 1000+r["med"]+r["focus"]-500*mage == login["base"] for r in first+second if r["slots"])
    print("Login, one body and bag, move and locks verified. Initial Meditation and Focus (tenths)",
          login["med"], login["focus"], "Mobile.Items counts", [
              (r["phase"], r["worn"]) for r in [login, leave, cold, back, second[-1]]])
    if not data["success"]:
        return False
    assert len(boots) == 3
    final = inspect(boots[2], False)
    if practice:
        assert "useSite" in data["probes"], "Missing direct XMLSpawner and clock dispatch evidence"
        import check_lesson
        check_lesson.check(boots, (first, second, final))
    assert boots[1]["previous"] == boots[2]["previous"] == boots[0]["pair"]
    items = [details(b, v, mage) for b, v in zip(boots, (first, second, final))]
    for i, history in enumerate((first, second)):
        assert items[i][len(history)] == items[i+1][1]
    assert all(second[-1][k] == final[0][k] for k in fields[2:])
    reference = items[0][first.index(login)+1]
    fixed = True
    for i, cuts in enumerate(items):
        last = None
        for cut, objects in cuts.items():
            carried = {k: v for k, v in objects.items() if v[0] != "BankBox"}
            assert carried == reference
            bank = [k for k, v in objects.items() if v[0] == "BankBox"]
            if bank != last:
                print("boot", i, "cut", cut, "bank", bank)
                fixed &= i == 0 or last is None or last == bank
                last = bank
    if "bankSite" in data["probes"]:
        confirm_property(boots, (first, second, final), items)
        if mage:
            check_reports(boots, (first, second, final))
        assert all(all(final[0][k] == r[k] for k in fields[2:] if k != "worn") for r in final)
    else:
        assert fixed, "Bank identity changed after load, contents and cause unverified"
        assert all(all(final[0][k] == r[k] for k in fields[2:]) for r in final)
    return True


def challenge(data):
    # Exercise joins and absence guards on copies only.
    tests = [(1, "property", "remove", None, ""), (2, "property", "remove", 8, "False"),
             (1, "property", "remove", 5, "1"), (0, "property", "add", 6, "False"),
             (1, "property", "child", None, ""), (2, "property", "child", 5, "999997"),
             (1, "property", "bank", 5, "999998"), (0, "steps", "template", 3, "499"),
             (0, "steps", "rate", 11, "3"), (1, "steps", "save", 2, str("configuration" in data)),
             (0, "steps", "skill", None, ""), (1, "steps", "item", 7, "False"),
             (1, "property", "add", 9, "Unknown")]
    if "configuration" in data:
        tests.extend([(0, "steps", "save", 6, "False"), (0, "steps", "save", 3, "True"),
                      (1, "steps", "save", 1, "1")])
    if data["args"].get("visit_practice"):
        tests.extend([(0, "lesson", "enter", None, ""), (0, "lesson", "roll", None, ""),
                      (0, "lesson", "roll", 8, "99"), (0, "lesson", "roll", 9, "0"),
                      (0, "lesson", "roll", 11, "0"), (0, "lesson", "roll", 13, "False"),
                      (0, "lesson", "enter", 29, "True"), (0, "lesson", "enter", 15, "8"),
                      (0, "lesson", "enter", 32, "False"), (0, "lesson", "route", 4, "False"),
                      (0, "lesson", "route", 5, "False"), (0, "lesson", "route", 6, "False"),
                      (0, "lesson", "route", 7, "False"), (0, "lesson", "route", 10, "Unknown"),
                      (0, "lesson", "route", 11, "False"), (0, "lesson", "route", 12, "999999999999999999"),
                      (0, "lesson", "route", 14, "0"), (0, "lesson", "route", None, ""),
                      (0, "lesson", "leave", 28, "100"), (0, "lesson", "leave", 16, "True"),
                      (0, "lesson", "leave\t2", 28, "0"), (0, "lesson", "enter\t3", 33, "0"),
                      (0, "lesson", "route\t3", 13, "0"),
                      (1, "lesson", "cut", 6, "Up"), (2, "lesson", "cut", 6, "Locked"),
                      (1, "lesson", "cut", 8, "-1"), (2, "lesson", "cut", 5, "0"),
                      (2, "visit", "started", 18, "1000")])
    if data["args"].get("visit_report"):
        first = next(i for i, b in enumerate(data["boots"]) if any(
            s.startswith("report\tcommand\t") for s in b["steps"]))
        tests.extend([(first, "steps", "report\tcommand", None, ""),
                      (first, "steps", "report\topen", 3, "3002"),
                      (first, "steps", "report\topen", 2, "0"),
                      (first, "steps", "report\tclose", 14, "0"),
                      (first, "steps", "report\topen", 6, "999998"),
                      (first, "steps", "report\tclose", 5, "0"),
                      (first, "steps", "report\tclose", 8, "-1"),
                      (2, "steps", "report\tdone", 4, "99999"),
                      (2, "steps", "report\tdone", 7, "0"),
                      (2, "steps", "report\tdone", 11, "1"),
                      (2, "steps", "report\tdone", 13, "0"),
                      (2, "steps", "report\tdone", 15, "True")])
    for index, key, prefix, column, value in tests:
        altered = copy.deepcopy(data)
        lines = altered["boots"][index][key]
        n = next(i for i, s in enumerate(lines) if s.startswith(prefix + "\t"))
        if column is None:
            del lines[n]
        else:
            words = lines[n].split("\t")
            assert words[column] != value
            words[column] = value
            lines[n] = "\t".join(words)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                check(altered)
        except AssertionError:
            continue
        raise AssertionError((prefix, column, value))
    print("damaged copies rejected", len(tests))


if __name__ == "__main__":
    for file in sys.argv[1:]:
        data = read(file)
        if not check(data):
            sys.exit(1)
        if "bankSite" in data["probes"]:
            challenge(data)
