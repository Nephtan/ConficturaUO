"""Independently evaluate the strict native gain gate. Direct controls require room and locked donors."""
from collections import Counter
import contextlib
import copy
import io
from itertools import product
import sys
from check_scale import read, row

gate = ("kind slot phase target id cap str dex int strLock dexLock intLock pet owner last hits now "
        "delay cached backing result afterStr afterDex afterInt").split()
body = ("kind cut slot now id type player alive map x y z strLock dexLock intLock str dex int cap last "
        "lastDex lastInt skill lock followers owner pet order near far swinging item limit backing paused").split()
uses = ("kind phase start stop dummy x px reach skill before after busy swing prior backing "
        "last stamp dexStamp intStamp").split()
calls = "kind phase now id skill low high before after last result outcome".split()
roster = ("kind cut now input player playerMap pet petMap stored active master order custodian slots member "
          "automatic pending linked follows cost capacity bills rate debt due cash bank str stamp").split()
minute = 600000000
week = 7*24*60*minute


def evaluate(r, master=-1):
    assert r["hits"] == 1 and r["delay"] == r["cached"] >= 0 and r["now"] > 0
    assert r["target"] in range(3) and r["cap"] in (250, 300)
    assert (r["pet"], r["owner"]) == (str(master > 0), master)
    stats = ("str", "dex", "int")
    before = [r[k] for k in stats]
    assert sum(before) < r["cap"] and 80 <= before[r["target"]] <= 90
    for i, key in enumerate(stats):
        assert r[key+"Lock"] == ("Up" if i == r["target"] else "Locked")
        if i != r["target"]:
            assert r[key] == 55
    allowed = r["now"] > r["last"] + r["delay"]
    before[r["target"]] += int(allowed)
    assert before == [r["after"+k.title()] for k in stats], r
    if allowed:
        assert r["now"] <= r["result"] <= r["now"] + minute
    else:
        assert r["last"] == r["result"]
    return allowed


def immediate(rows, actors):
    attempts = [row(gate, x) for x in rows if x[0] == "attempt"]
    wanted = list(product((-1, 0), (250, 300), range(3), ("first", "immediate")))
    assert [(a["slot"], a["cap"], a["target"], a["phase"]) for a in attempts] == wanted
    counts = Counter()
    for a, b in zip(attempts[::2], attempts[1::2]):
        assert a["id"] == b["id"] == actors[a["slot"]]["body"]
        assert a["last"] == 0 and evaluate(a) and a["result"] == b["last"]
        assert a["delay"] == b["delay"] and a["backing"] == b["backing"]
        assert a["result"] <= b["now"] < a["result"]+minute
        assert [a["after"+k.title()] for k in ("str", "dex", "int")] == [b[k] for k in ("str", "dex", "int")]
        assert a[("str", "dex", "int")[a["target"]]] == 80
        counts[b["cached"], "same" if b["now"] == b["last"] else "advanced", evaluate(b)] += 1
    print("Immediate calls by delay ticks, wall reading and outcome", counts)


def station(lines, states, user):
    actions = [row(uses, t) for t in lines if t[0] == "use"]
    checks = [row(calls, t) for t in lines if t[0] == "check"]
    assert [s["phase"] for s in actions] == ["capped", "distant", "eligible", "busy", "again"]
    assert [s["phase"] for s in checks] == ["eligible", "again"]
    assert states["before"]["limit"] == 25
    for i, a in enumerate(actions):
        assert a["dummy"] == states["entry"]["far" if i == 1 else "near"]
        assert a["before"] == (250 if not i else 100 if i < 3 else actions[i-1]["after"])
        assert a["start"] <= a["stop"] and (i == 0 or a["start"] >= actions[i-1]["stop"])
        assert a["prior"] == 5*minute*(i >= 3) and a["backing"] == 5*minute*(i >= 2)
        assert (a["busy"], a["swing"]) == (str(i == 3), str(i >= 2))
        assert a["skill"] == "FistFighting" and a["reach"] == 1 and a["px"] == states["entry"]["x"]
        assert (abs(a["x"]-a["px"]) <= a["reach"]) == (i != 1)
        if i not in (2, 4):
            assert a["before"] == a["after"] and a["last"] == a["stamp"]
            continue
        c = checks[int(i == 4)]
        assert c["id"] == user and (c["low"], c["high"]) == (-25, 25)
        assert a["start"] <= c["now"] <= a["stop"] and c["outcome"] in ("True", "False")
        assert all(a[k] == c[k] for k in ("skill", "before", "after")) and c["result"] == a["stamp"]
        # ResetStatGain subtracts 60.01 minutes for the first cycle. Its reset is not an elapsed wait.
        for stamp in [c["last"], a["dexStamp"], a["intStamp"]]:
            assert a["start"] <= stamp + 36006000000 <= c["now"]
        assert 0 <= a["after"]-a["before"] <= (4 if a["before"] <= 100 else 1)
        print(c["phase"], "check returned", c["outcome"], "skill tenths", a["before"], a["after"])
    assert states["trained"]["swinging"] == states["swing"]["swinging"] == "True"
    assert states["ready"]["swinging"] == states["end"]["swinging"] == "False"
    assert states["swing"]["item"] == 4213 and states["ready"]["item"] == 4212
    assert states["end"]["skill"] == actions[-1]["after"]
    assert states["trained"]["skill"] == actions[2]["after"]
    assert states["before"]["last"] == actions[0]["last"] == actions[1]["last"] == actions[2]["last"]
    assert states["trained"]["last"] == actions[2]["stamp"] == actions[3]["stamp"]


def stable(data, ids):
    histories = [[row(roster, line.split("\t")) for line in b["practice"] if line.startswith("stable\t")]
                 for b in data["boots"]]
    if not any(histories):
        return False
    assert all(histories)
    start, child = histories
    phases = "entry started startup other claim beforeStore stored early due repeat unfunded end saved".split()
    assert [x["cut"] for x in start if x["cut"] != "pulse"] == phases
    assert [x["cut"] for x in child if x["cut"] != "pulse"] == ["entry", "started", "end"]
    opened = {x["cut"]: x for x in start}
    restored = {x["cut"]: x for x in child}
    for i, records in enumerate(histories):
        assert all(a["now"] <= b["now"] for a, b in zip(records, records[1:]))
        for x in records:
            cut = x["cut"]
            assert (x["player"], x["pet"]) == (ids[-1], ids[1])
            assert (x["cash"], x["bank"], x["capacity"]) == (0, "False", 1)
            assert x["playerMap"] == (127 if i else 1)
            awake = i == 0 and cut in ("entry", "started", "claim", "beforeStore")
            assert x["petMap"] == (1 if awake else 127)
            assert x["master"] == (ids[-1] if awake else -1)
            assert x["active"] == x["follows"] == str(awake)
            assert x["cost"] == x["linked"] == int(awake)
            assert x["stored"] == x["member"] == x["pending"] == str(not awake)
            assert x["automatic"] == x["slots"] == x["bills"] == int(not awake)
            if awake:
                assert x["custodian"] == x["due"] == x["rate"] == x["debt"] == -1
                assert x["order"] == ("Stay" if cut in ("entry", "started") else "Follow")
            else:
                assert x["rate"] == 30 and x["order"] == "None"
                # This reference is rebuilt by Reconcile, not written in the native pet payload.
                assert x["custodian"] in ((-1, ids[-1]) if i and cut in ("entry", "started") else (ids[-1],))
                after_due = i or cut in ("due", "repeat", "unfunded", "pulse", "end", "saved")
                assert x["debt"] == 30*int(bool(after_due))
                if after_due:
                    assert x["due"] == opened["stored"]["due"] + week
                elif cut != "early":
                    assert 0 <= x["now"] + week - x["due"] < minute
            if cut not in ("entry",) or i:
                assert x["str"] == 81 and x["stamp"] > 0
    assert opened["other"]["input"] == opened["unfunded"]["input"] == 0
    assert opened["early"]["input"]+1 == opened["early"]["due"] == opened["stored"]["due"]
    assert opened["due"]["input"] == opened["repeat"]["input"] == opened["stored"]["due"]
    assert all(opened["other"][k] == opened["startup"][k] for k in roster if k not in ("now", "cut"))
    assert len({r["stamp"] for r in start[1:]}) == len({r["stamp"] for r in child}) == 1
    assert restored["end"]["custodian"] == ids[-1]
    print("Controlled, stored, returned, stored with debt, reloaded. Custodian on cold cuts",
          [(s["cut"], s["custodian"]) for s in child])
    return True


def validate(data):
    assert data["args"]["probe"] == "Practice" and data["args"]["world"] == "empty" and data["success"]
    assert len(data["boots"]) == 2 and data["boots"][0]["pair"]["sequence"] == 1
    saved, ids = {}, {}
    active = []
    for index, b in enumerate(data["boots"]):
        assert b["index"] == index and b["forceCompile"] and b["audited"] and b["save"] == (index == 0)
        assert b["rows"][-1]["saves"] == int(not index)
        assert all(t["accounts"] == t["clients"] == t["carry"] == 0 and t["bodies"] == t["residents"] == 1
                   and t["healthy"] == "True" for t in b["rows"])
        cfg = b["configuration"]
        assert cfg["loaded"]["S_StatGainDelay"] == 0 and cfg["loaded"]["S_PetStatGainDelay"] == 5
        assert cfg["loaded"]["S_TrainMulti"] == 1 and not cfg["mutations"]["started"]
        assert cfg["mutations"]["end"] == ({} if index else {"S_StatGainDelay": 5})
        events = [s.split("\t") for s in b["practice"]]
        snapshots = [row(body, s) for s in events if s[0] == "body"]
        attempts = [row(gate, s) for s in events if s[0] == "attempt"]
        assert [s["slot"] for s in snapshots] == [-1, 0, 1]*(len(snapshots)//3)
        for n, role in [(-1, "PlayerMobile"), (0, "ResidentMobile"), (1, "Dog")]:
            states = [s for s in snapshots if s["slot"] == n]
            assert [s["cut"] for s in states if s["cut"] in ("started", "end", "saved", "pulse")] == [
                s["kind"] for s in b["rows"]]
            cuts = {s["cut"]: s for s in states}
            start = cuts["entry"]
            assert start == states[0] and start["type"] == role and start["player"] == str(n == -1)
            ids.setdefault(n, start["id"])
            assert all(s["id"] == ids[n] and s["alive"] == s["paused"] == "True" and
                       s["type"] == role and s["near"] == start["near"] != s["far"] == start["far"]
                       and s["cap"] == 250 and s["int"] == s["dex"] == 55 for s in states)
            assert all(v["now"] <= w["now"] for v, w in zip(states, states[1:]))
            if index:
                assert not any(s[0] in ("use", "check") for s in events)
                for k in ("str", "dex", "int", "strLock", "dexLock", "intLock", "cap", "skill", "lock",
                          "near", "far", "item", "limit"):
                    assert start[k] == saved[n][k]
                # Delta-time saves shift the recorded clock, so compare gain age around the physical cut.
                assert saved[n]["now"]-saved[n]["last"] <= start["now"]-start["last"] <= start["now"]-saved[n]["last"]
            else:
                assert start["last"] == 0 and start["str"] == 80
                saved[n] = cuts["end"]
                assert all(cuts["saved"][k] == saved[n][k] for k in saved[n] if k not in ("cut", "now"))
                if n < 0:
                    station(events, cuts, start["id"])
            sequence = [s for s in attempts if s["slot"] == n]
            if index and any(t[0] == "stable" for t in events) and n != 0:
                assert not sequence and start["map"] == 127
                assert all(s["str"] == start["str"] and s["last"] == start["last"] for s in states)
                continue
            assert [s["phase"] for s in sequence] == (["cold"] if index else ["first", "immediate", "elapsed", "after"])
            for t in sequence:
                label = t["phase"]
                before = dict(first="entry", elapsed="started", after="trained", cold="entry").get(label)
                after = dict(immediate="started", elapsed="before", after="swing", cold="started").get(label)
                assert t["id"] == start["id"] and t["target"] == 0 and t["cap"] == 250
                if before:
                    prior = cuts[before]
                    assert prior["last"] == t["last"] and prior["str"] == t["str"] and prior["now"] <= t["now"]
                    assert prior["backing"] == t["backing"]
                else:
                    assert t["last"] == sequence[0]["result"] and t["str"] == sequence[0]["afterStr"]
                if after:
                    result = cuts[after]
                    assert result["last"] == t["result"] and result["str"] == t["afterStr"]
                    assert result["now"] >= t["result"] and result["now"] >= t["now"]
                controlled = n == 1 and t["pet"] == "True"
                assert t["delay"] == (5*minute if controlled else 0)
                allowed = evaluate(t, ids[-1] if controlled else -1)
                interval = t["now"] - t["last"]
                if label in ("elapsed", "after") and not (n < 0 and label == "after"):
                    assert 0 < interval < minute
                if label == "elapsed":
                    assert 0 < t["now"] - sequence[0]["result"] < minute
                if n == 1:
                    active.append((label, controlled))
                print(role, label, "since previous stamp ms", round(interval/10000, 4) if t["last"] else "-",
                      "delay min", t["delay"]/minute, t["str"], t["afterStr"], "allowed", allowed)
    assert len(set(ids.values())) == len(ids) == 3
    print("Dog controlled by original at the comparison", active)
    return stable(data, ids) and all(linked for phase, linked in active if phase in ("elapsed", "after"))


def challenge(data):
    errors = [("attempt\t-1\tfirst", gate, "hits", "0"), ("attempt\t0\tfirst", gate, "result", "0"),
              ("attempt\t0\timmediate", gate, "afterStr", "72"), ("attempt\t-1\telapsed", gate, "cached", "1"),
              ("attempt\t0\telapsed", gate, "now", "0"), ("attempt\t0\tafter", gate, "backing", "0"),
              ("attempt\t1\tfirst", gate, "owner", "-1"), ("attempt\t1\tfirst", gate, "delay", "0"),
              ("attempt\t1\tfirst", gate, "intLock", "Down"), ("attempt\t0\tfirst", gate, "dex", "54"),
              ("use\tbusy", uses, "swing", "False"), ("use\tcapped", uses, "before", "249"),
              ("use\tdistant", uses, "dummy", "-1"), ("use\tagain", uses, "busy", "True"),
              ("check\teligible", calls, "last", "0"), ("check\tagain", calls, "id", "-1"),
              ("body\tready\t-1", body, "swinging", "True"), ("body\tentry\t0", body, "paused", "False")]
    if any(s.startswith("stable\t") for s in data["boots"][0]["practice"]):
        errors.extend([("stable\tstartup", roster, "master", "1"), ("stable\tclaim", roster, "petMap", "127"),
                       ("stable\tother", roster, "input", "1"), ("stable\tstored", roster, "bills", "2"),
                       ("stable\tearly", roster, "debt", "30"), ("stable\trepeat", roster, "debt", "60"),
                       ("stable\tunfunded", roster, "input", "1"), ("stable\tsaved", roster, "due", "1")])
    for pattern, fields, key, value in errors:
        clone = copy.deepcopy(data)
        lines = clone["boots"][0]["practice"]
        index, = [i for i, s in enumerate(lines) if s.startswith(pattern+"\t")]
        cells = lines[index].split("\t")
        assert cells[fields.index(key)] != value
        cells[fields.index(key)] = value
        lines[index] = "\t".join(cells)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                validate(clone)
        except AssertionError:
            continue
        raise AssertionError((pattern, key))
    print("Corrupt receipts rejected", len(errors))


if __name__ == "__main__":
    results = []
    for file in sys.argv[1:]:
        sample = read(file)
        results.append(validate(sample))
        challenge(sample)
    if not all(results):
        print("INCOMPLETE controlled pet exposure. Direct checks out of control do not qualify.")
        sys.exit(1)
