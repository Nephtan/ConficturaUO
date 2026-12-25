"""Cross-check ordinary client, server and persistence observations. Keep incomplete attempts failed."""
from collections import Counter
import sys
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
    assert [r["phase"] for r in records if r["phase"] in ("connect", "login", "disconnect", "logout")] == (
        ["connect", "login", "disconnect", "logout"] if player else [])
    populated = [r for r in records if r["slots"]]
    assert populated and all(r["alive"] == "True" and 0 < r["id"] < r["bag"] and r["statCap"] == 250 and
                             r["skillCap"] == 10000 and r["clients"] <= int(player) for r in populated)
    print("boot", b["index"], "callbacks", Counter(r["phase"] for r in records),
          "world saves", b["rows"][-1]["saves"], "strategies", b["strategies"])
    return records


def unique(rows, phase):
    result, = (r for r in rows if r["phase"] == phase)
    return result


def details(b, records):
    by_cut = {}
    saves, rates, actions = [], [], []
    for text in b["steps"]:
        s = text.split("\t")
        if s[0] == "item":
            assert len(s) == 8 and s[7] == "True" and 1 <= int(s[1]) <= len(records)
            items = by_cut.setdefault(int(s[1]), {})
            assert s[2] not in items
            items[s[2]] = tuple(s[3:7])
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
    if b["index"] < 2:
        assert len(saves) == b["rows"][-1]["saves"] == len(b["strategies"]) == 1
        assert saves[0][2:] == ["True", "True", "1", "True"]
        assert unique(records, "login")["utc"] < int(saves[0][1]) < unique(records, "logout")["utc"]
        assert b["nativeLogout"] and b["pair"]["files"] == 21 and b["pair"]["sequence"] == b["index"] + 1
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
        assert actions[0][2:] == [str(login["id"]), "20", "20", "20", "False", "100000000"]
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
            assert 1 <= f-focus <= 4 and (1 <= m-med <= 4 if i >= 2 else m == med)
            prior, med, focus = total, m, f
        assert (med, focus) == (login["med"], login["focus"])
    else:
        assert not actions and not rates
    return by_cut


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
    assert (login["str"], login["dex"], login["int"], login["hits"]) == (60, 10, 10, 120)
    assert locks(login) == ("Up",)*5
    assert locks(leave) == ("Up", "Down", "Locked", "Locked", "Up")
    assert locks(unique(second, "disconnect")) == ("Up", "Locked", "Up", "Up", "Up")
    assert all(r["base"] == 1000+r["med"]+r["focus"] == login["base"] for r in first+second if r["slots"])
    print("Login, one body and bag, move and locks verified. Initial Meditation and Focus (tenths)",
          login["med"], login["focus"], "Mobile.Items counts", [
              (r["phase"], r["worn"]) for r in [login, leave, cold, back, second[-1]]])
    if not data["success"]:
        return False
    assert len(boots) == 3
    final = inspect(boots[2], False)
    assert boots[1]["previous"] == boots[2]["previous"] == boots[0]["pair"]
    items = [details(b, v) for b, v in zip(boots, (first, second, final))]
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
    assert fixed, "Bank identity changed after load, contents and cause unverified"
    assert all(all(final[0][k] == r[k] for k in fields[2:]) for r in final)
    return True


if __name__ == "__main__":
    sys.exit(0 if all([check(read(file)) for file in sys.argv[1:]]) else 1)
