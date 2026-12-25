"""Read only event receipts. A controlled mock visitor has no connected client."""
import contextlib
import copy
import io
import sys
from check_scale import read, row
from check_leases import point, distance, unique

fields = ("kind at phase amount after id x y z stam cap mana hits frozen pending map alive hidden access traveling "
          "claims routine clock busy request turn visitor vx vy vz vstam vmap valive connected crowd shared beyond "
          "reserved paused epoch free").split()
start = (2682, 3268, 0)
lane = (2683, 3268, 0)
exit_tile = (2684, 3268, 0)
goal = (2686, 3268, 0)
cut = lambda rows, tag: unique(rows, "phase", tag)
millis = lambda a, b: round((b["at"] - a["at"])/10000, 4)


def parse(boot, baker=False):
    assert boot["forceCompile"] and boot["audited"] > 0 and not boot.get("forced")
    assert boot["environment"][3:] == ["1", "0", "0", "True"]
    assert all(t["bodies"] == t["residents"] == 1 and t["healthy"] == "True" and
               not t["clients"] and not t["accounts"] and not t["carry"] for t in boot["rows"])
    rows = [row(fields, line.split("\t")) for line in boot["passing"]]
    if baker:
        npc = cut(rows, "baker")
        assert npc["after"] == 1 and npc["amount"] > 0
    else:
        assert not any(r["phase"] == "baker" for r in rows)
    reads = [r for r in rows if r["kind"] == "read"]
    assert [r["phase"] for r in reads] == [s["kind"] for s in boot["rows"]]
    assert [[r["amount"], r["after"], r["claims"]] for r in reads] == [v[1:] for v in boot["queues"]]
    standing = False
    prior = rows[0]
    for r in rows:
        assert r["id"] == prior["id"] and r["at"] >= prior["at"]
        assert r["alive"] == r["routine"] == r["clock"] == "True" and r["map"] == 1
        assert r["access"] == "Player" and r["turn"] == r["hidden"] == r["frozen"] == r["free"] == "False"
        assert r["connected"] == "False" and 0 <= r["claims"] <= 1
        if r["visitor"] > 0:
            assert r["visitor"] != r["id"] and r["vmap"] == 1 and point(r, "v") == lane
            assert r["valive"] == "True" and r["vstam"] == (npc["amount"] if baker else 120)
            assert not standing or r["visitor"] == prior["visitor"]
            standing = True
        else:
            assert not standing
        assert (r["shared"] == "True") == (standing and point(r) == lane)
        if r["kind"] == "act":
            assert r["amount"] == 0 and r["busy"] == "True"
        if r["kind"] == "route" and r["phase"] in ("unobserved", "visible"):
            assert r["busy"] == r["traveling"] == "True" and r["request"] == "Travel"
            assert distance(point(prior), point(r)) == 1
        else:
            assert point(r) == point(prior)
        prior = r
    return rows


def validate(data):
    mode = data["args"]["passage"]
    print(data["args"]["label"], mode, "completed", data["success"], data.get("stop", ""))
    restore = mode in ("reload", "baker")
    assert data["args"]["probe"] == "Passing" and data["success"] and len(data["boots"]) == 1+restore
    boot = data["boots"][0]
    rows = parse(boot, mode == "baker")
    origin = cut(rows, "origin")
    assert point(origin) == start and origin["stam"] == origin["cap"] - 20*(mode == "tired")
    block = cut(rows, "obstacle")
    assert point(block) == start and block["beyond"] == block["reserved"] == "False"
    waits = [r for r in rows if r["phase"] == "crowded"]
    assert waits and waits[0]["at"] >= block["at"] and point(waits[0]) == start
    assert [r["amount"] for r in waits] == list(range(1, len(waits)+1))
    for wait in waits:
        action = next(r for r in rows[rows.index(wait)+1:] if r["kind"] in ("act", "route")
                      and r["phase"] != "detoured")
        assert action["kind"] == "act" and action["phase"] == "wait" and action["request"] == "Travel"
        assert point(action) == point(wait)
    passes = [r for r in rows if r["phase"] == "pass-step"]
    if mode == "tired":
        assert all(r["stam"] < r["cap"] for r in waits)
        assert len(waits) == 3 and cut(rows, "detoured")["at"] >= waits[-1]["at"]
        assert point(cut(rows, "settled")) == goal
        assert not passes and not any(r["shared"] == "True" for r in rows)
        assert not any(r["phase"].startswith("pass-") for r in rows)
        assert all(r["stam"] >= origin["stam"] for r in rows)
        print("below full, refused rushed passage", len(waits), "waits", point(rows[-1]), "target reached", point(rows[-1]) == goal)
        return
    assert len(passes) == 1
    paid, entry = passes[0], cut(rows, "entry")
    assert waits[0]["at"] < paid["at"] <= entry["at"]
    assert waits[0]["stam"] == paid["cap"]
    assert len(waits) == 1
    assert paid["request"] == "Travel" and paid["busy"] == paid["shared"] == "True"
    assert paid["amount"] == paid["cap"] == 110 and paid["after"] == paid["stam"] == 100
    assert entry["pending"] == entry["shared"] == "True" and entry["claims"] == 1
    assert paid["beyond"] == paid["reserved"] == "False"
    print("yield ms", millis(waits[0], paid), "native stamina", paid["amount"], paid["after"])
    if restore:
        saved = cut(rows, "saved")
        assert boot["save"] and boot["pair"]["sequence"] == 1 and boot["rows"][-1]["saves"] == 1
        assert saved["traveling"] == saved["shared"] == "True" and saved["claims"] == 1
        assert point(saved) == lane and saved["stam"] == entry["stam"]
        boot = data["boots"][1]
        assert not boot["save"] and not boot["rows"][-1]["saves"]
        rows = parse(boot, mode == "baker")
        reloaded = cut(rows, "restore")
        assert all(saved[k] == reloaded[k] for k in ("id", "visitor", "x", "y", "z", "stam", "shared",
                                                    "pending", "vmap", "vstam"))
        assert reloaded["traveling"] == "False" and not reloaded["claims"]
        assert not any(r["kind"] == "native" for r in rows)
        print("cold restore to full observation s", millis(saved, reloaded)/1000)
        entry = reloaded
    done = cut(rows, "settled")
    assert done["traveling"] == done["shared"] == "False" and done["at"] > entry["at"]
    following = rows[rows.index(entry)+1:]
    clear = next(r for r in following if point(r) != lane)
    assert clear["kind"] == "route" and clear["phase"] == "unobserved" and distance(point(clear), lane) == 1
    assert clear["stam"] >= 100 and not any(point(r) == lane for r in rows[rows.index(clear):])
    print("first clear", point(clear), "ms", millis(entry, clear), "stamina", clear["stam"],
          "settled", point(done), "goal", point(done) == goal)
    if mode in ("ordinary", "changed", "ring"):
        tag = "pass-aside" if mode == "changed" else "pass-clear"
        assert point(cut(rows, tag)) == point(clear) == (start if mode == "changed" else exit_tile)
        if mode == "changed":
            assert cut(rows, "changed")["beyond"] == "True" and clear["crowd"] == 1
        if mode == "ring":
            closed = cut(rows, "ring")
            reopened = cut(rows, "reopened")
            exits, check = cut(rows, "exits"), cut(rows, "closed")
            assert 0 < exits["amount"] == exits["after"] == reopened["after"] <= 255
            assert closed["crowd"] == exits["amount"].bit_count() and check["after"] == 8 and not check["amount"]
            assert closed["beyond"] == "True" and reopened["crowd"] == 0
            print("accessible heading mask", format(exits["amount"], "08b"), "stationary extras", closed["crowd"])
            assert reopened["amount"] >= 3 and reopened["at"] <= clear["at"]
            turns = [r for r in rows[rows.index(closed):rows.index(reopened)] if r["kind"] == "act"]
            assert len(turns) == reopened["amount"] and all(
                t["phase"] == "wait" and t["request"] == "Travel" and t["claims"] == 1 and
                t["shared"] == t["beyond"] == t["traveling"] == "True" and t["crowd"] == closed["crowd"]
                for t in turns)
            print("forced waits", len(turns), "reopen to clear ms", millis(reopened, clear))
        assert point(done) == goal
    elif mode in ("lost", "cancel"):
        assert not cut(rows, mode)["claims"]
        assert cut(rows, mode)["traveling"] == str(mode == "lost")
        assert cut(rows, "interrupted")["at"] <= clear["at"]
    else:
        assert restore
    assert not rows[-1]["claims"] and rows[-1]["paused"] == "True"


def challenge(data):
    tag = data["args"]["passage"]
    cases = [(0, "obstacle", "vx", 0), (0, "obstacle", "vstam", 119),
             (0, "wait", "amount", 1), (0, "crowded", "phase", "missing")]
    if tag != "tired":
        cases.extend([(0, "pass-step", "amount", 109), (0, "pass-step", "after", 101),
                      (0, "pass-step", "request", "Work"), (0, "pass-step", "busy", "False"),
                      (0, "pass-step", "beyond", "True"), (0, "pass-step", "reserved", "True"),
                      (0, "entry", "shared", "False"), (0, "unobserved", "x", 2689),
                      (0, "entry", "pending", "False"), (0, "entry", "claims", 0),
                      (0, "crowded", "stam", 90)])
    if tag in ("reload", "baker"):
        cases.extend([(1, "restore", "visitor", 987654), (1, "restore", "traveling", "True"),
                      (1, "restore", "stam", 110), (1, "restore", "pending", "False")])
    if tag == "ring":
        cases.extend([(0, "reopened", "amount", 2), (0, "closed", "amount", 2),
                      (0, "reopened", "after", 0), (0, "exits", "after", 0),
                      (0, "ring", "crowd", 0), (0, "ring", "beyond", "False")])
    if tag in ("lost", "cancel"):
        cases.append((0, tag, "claims", 1))
    for index, phase, key, value in cases:
        damaged = copy.deepcopy(data)
        rows = damaged["boots"][index]["passing"]
        i = next(i for i, line in enumerate(rows) if line.split("\t")[2] == phase)
        parts = rows[i].split("\t")
        col = fields.index(key)
        assert parts[col] != str(value)
        parts[col] = str(value)
        rows[i] = "\t".join(parts)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                validate(damaged)
        except AssertionError:
            continue
        raise AssertionError((tag, phase, key))
    print("damaged copies rejected", len(cases))


if __name__ == "__main__":
    for f in sys.argv[1:]:
        receipt = read(f)
        validate(receipt)
        challenge(receipt)
