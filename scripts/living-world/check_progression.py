"""Independently recompute the receiving and donor stat outcomes, origins and saved skill/lock vectors."""
from collections import Counter
from itertools import product
import sys

from check_scale import read, row

keys = ("tag cut slot body job trade origin bonus ether cap total stats str dex int "
        "strLock dexLock intLock pack").split()
jobs = [("Adventurer", "-"), ("Mage", "-"), ("Merchant", "-"), ("Miner", "-"),
        ("Miner", "Lumberjacking"), ("Socialite", "-")] + [
        ("Crafter", k) for k in ("Blacksmith", "Carpentry", "Bowcraft", "Tailoring", "Tinkering")]


def matrix(rows):
    cases = set(product([-1, 0], [250, 300], range(3), [-1, 0, 1], [-1, 0, 1], range(3), range(6), [0, 1]))
    n = len(cases)
    totals = Counter()
    for r in rows:
        actor, tier, x, goal, total, lock, mask, force, *observed = map(int, r[1:])
        cap = {250: 150, 300: 175}[tier]
        cases.remove((actor, tier, x, goal-cap, total-tier, lock, mask, force))
        other = [a for a in range(3) if a != x]
        a, b = other
        expected = [0]*3
        expected[x] = goal
        expected[a] = {4: 10, 5: 80}.get(mask, 40)
        expected[b] = total - goal - expected[a]
        donors = [i for i in {0: [], 1: [a], 2: [b], 3: other, 4: [a], 5: other}[mask] if expected[i] > 10]
        # With room, an optional donor can still be taken by an ordinary atrophy roll.
        # Never treat a locked or capped recipient as a valid reason for a loss.
        eligible = lock == 0 and goal < cap and total <= tier and (total < tier or donors)
        outcome = "unchanged"
        if eligible:
            expected[x] += 1
            outcome = "gain"
            if donors and (force or total == tier):
                expected[min(donors, key=lambda i: (expected[i], -i))] -= 1
                outcome = "exchange"
        assert observed == expected, (r, expected)
        totals[actor, outcome] += 1
    assert not cases and all(totals[-1, k] == totals[0, k] > 0 for k in ("gain", "exchange", "unchanged"))
    print("Stat matrix", n, totals)


def skills(data, entry, measured):
    matrix([x for x in data if x[0] == "matrix"])
    assert [r[1] for r in data if r[0] == "rejected"] == ["Savage", "Fugitive", "Alien"]
    assert [int(r[1]) for r in data if r[0] == "admit"] == list(range(12))
    legacy = [tuple(map(int, x[1:])) for x in data if x[0] == "cooldown"]
    if measured:
        import check_practice
        assert not legacy
        check_practice.immediate(data, entry)
    else:
        assert len(legacy) == 12 and not any(x[0] == "attempt" for x in data)
        assert set(legacy) == set(product([-1, 0], [250, 300], range(3), [81], [81]))
    for actor in [-1, 0]:
        trials = [list(map(int, r[2:])) for r in data if r[0] == "gain" and int(r[1]) == actor]
        assert [v[:3] for v in trials] == [[i, s, d] for i, (s, d) in enumerate(
            [(541, 50), (541, 50), (542, 49), (542, 49), (542, 49)])], trials
        amount = trials[0][-2]
        assert [v[-2:] for v in trials] == [[amount, cap] for cap in [10000, amount, amount, amount-1, 10000]]
    assert [x[1:] for x in data if x[0] == "scroll"] == [
        ["wrongShrine", "False", "1000"], ["wrongPack", "False", "1000"],
        ["owned", "True", "1150"], ["lower", "False", "1150"]]
    lesson = [list(map(int, x[1:])) for x in data if x[0] == "lesson"]
    assert [x[:3] for x in lesson] == [[i, n, value] for i, (n, value) in enumerate(
        [(0, 542), (7, 549), (2, 551), (0, 551), (1, 1150), (0, 1150)])]
    assert all(x[-1] == (x[-2] if x[0] in (2, 3) else 10000) for x in lesson)


def frames(rows):
    cuts = {}
    for x in rows:
        if x[0] == "record":
            d = row(keys, x)
            group = cuts.setdefault(d.pop("cut"), {})
            slot = d.pop("slot")
            assert slot not in group
            group[slot] = d
        elif x[0] == "skills":
            d = cuts[x[1]][int(x[2])]
            assert "vector" not in d
            d["vector"] = [tuple(map(int, s.split(","))) for s in x[3].split(";")]
    for group in cuts.values():
        assert set(group) == set(range(-1, 12))
        for key in ("body", "pack"):
            assert len({x[key] for x in group.values()}) == len(group)
        for d in group.values():
            assert sum(t[0] for t in d["vector"]) == d["total"]
            assert all(0 <= value <= cap and lock in range(3) for value, cap, lock in d["vector"])
    return cuts


def reconcile_rates(rows, groups):
    def bases(cut, n):
        return [groups[cut][n]["vector"][j][0] for j in (46, 50)]

    expected = {n: bases("started", n) for n in (-1, 0)}
    deltas = Counter()
    for r in rows:
        if r[0] == "rate":
            n = int(r[1])
            assert list(map(int, r[10:12])) == expected[n]
            after = list(map(int, r[12:14]))
            for skill, x, y in zip((46, 50), expected[n], after):
                assert y >= x
                deltas[n, skill] += y-x
            expected[n] = after
        elif r[0] == "record" and r[1] != "entry" and int(r[2]) in expected:
            n = int(r[2])
            assert bases(r[1], n) == expected[n], (r[1], n, expected[n], bases(r[1], n))
    return deltas


def check(data):
    assert data["success"] and data["args"]["world"] == "empty" and len(data["boots"]) == 3
    count = 0
    prior = None
    changes = []
    rates = Counter()
    explained = Counter()
    locked = data["args"].get("skill_locks")
    for i, b in enumerate(data["boots"]):
        assert b["index"] == i and b["forceCompile"] and b["save"] == (i < 2) and b["audited"]
        assert all(not s["clients"] and not s["accounts"] and s["residents"] == s["bodies"] == 12 and
                   s["healthy"] == "True" for s in b["rows"])
        assert (i == 2 and "pair" not in b) or (i < 2 and b["pair"]["sequence"] == i + 1)
        rows = [r.split("\t") for r in b["progression"]]
        for r in rows:
            if r[0] != "rate":
                continue
            assert len(r) == 14 and r[1] in ("-1", "0") and r[2] in ("True", "False") and int(r[7]) > 0
            key = (int(r[1]), "mana" if r[2] == "True" else "stamina")
            rates[key] += 1
            if locked:
                assert r[8:10] == ["Locked", "Locked"] and r[10:12] == r[12:14]
            elif r[10:12] != r[12:14]:
                rates[key + ("changed",)] += 1
        groups = frames(rows)
        if any(r[0] == "rate" for r in rows):
            explained.update(reconcile_rates(rows, groups))
        count += len(groups)
        cuts = [r["kind"] for r in b["rows"]]
        assert list(groups) == (["entry"] if i < 2 else []) + cuts
        entry = groups.get("entry")
        start = groups["started"]
        if locked:
            for n in (-1, 0):
                assert all(start[n]["vector"][j][2] == 2 for j in (46, 50))
        if i == 0:
            skills(rows, entry, "gainSite" in data["probes"])
            for n, x in entry.items():
                assert (x["origin"], x["bonus"], x["ether"], x["cap"], x["stats"]) == (10000, 0, 0, 10000, 250)
                assert [s[1] for s in x["vector"]] == [1000]*len(entry[-1]["vector"])
                if n != -1:
                    assert (x["job"], x["trade"]) in (jobs if n == 11 else [jobs[n]]), (n, x["job"], x["trade"])
                    assert (x["str"], x["dex"], x["int"]) == (70, 55, 50)
                if n > 0:
                    assert x == start[n]
                else:
                    t = start[n]
                    assert (t["str"], t["dex"], t["int"], t["strLock"], t["dexLock"], t["intLock"]) == (
                        150, 49, 51, "Up", "Down", "Locked")
                    assert sum(s[1] == 1150 for s in t["vector"]) == int(n == 0)
            print(len(entry[-1]["vector"]), "skills each, 11 designated and 1 local career")
        elif i == 1:
            assert entry == prior
            original = [7000, 8999, 10000, 11000, 13000, 40000, 15000, 16000, 18000, 45000, 11000]
            for n, x in entry.items():
                if n > 0:
                    x = dict(x, origin=11000 if n == 11 else 0, cap=original[n-1],
                             stats=225 if n <= 2 else 300 if 7 <= n <= 10 else 250)
                assert start[n] == x
        else:
            for n, x in prior.items():
                if n == 1:
                    x = dict(x, origin=10000, cap=10000, stats=250)
                if 3 <= n <= 10:
                    ether = 5000 if n >= 7 else 0
                    x = dict(x, ether=ether, origin=x["cap"]-ether)
                assert start[n] == x, (n, [k for k in x if start[n][k] != x[k]])
        for name in cuts:
            for n, last in groups[name].items():
                fields = [k for k in last if last[k] != start[n][k]]
                if fields:
                    cells = [(j, left, right) for j, (left, right) in
                             enumerate(zip(start[n]["vector"], last["vector"])) if left != right]
                    changes.append((i, name, n, fields, cells))
        if b["save"]:
            assert groups["end"] == groups["saved"]
        prior = groups[cuts[-1]]
    print("Cuts including entry", count, "PlayerMobile and 12 registered residents",
          "gain, donor, lock, scroll, lesson and cold restoration agree")
    if "gainSite" not in data["probes"]:
        print("Back-to-back calls only, elapsed time and cached delay unverified")
    if locked:
        assert all(rates[n, kind] for n in (-1, 0) for kind in ("mana", "stamina"))
    if rates:
        print("Native rate calls", rates)
        print("Explained fixed-point changes", explained)
    if changes:
        for change in changes:
            print("Within-boot delta", change)
        raise AssertionError("Within-boot values changed")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
