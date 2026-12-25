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
    return True


if __name__ == "__main__":
    sys.exit(0 if all([check(read(file)) for file in sys.argv[1:]]) else 1)
