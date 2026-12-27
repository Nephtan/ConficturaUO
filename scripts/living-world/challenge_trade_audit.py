"""Independent raw comparison with the witnessed parent. No saved claims from open quotes."""
from collections import Counter, defaultdict
import json
import sys

from check_scale import read


def ledger(parent):
    assert parent["success"] and parent["args"]["probe"] == "CatalogPair"
    names, rosters, shelves, declared = {}, {}, {}, {}
    for line in parent["boots"][0]["vendors"]:
        v = line.split("\t")
        if v[0] == "type":
            names[v[1]] = v[2].split(".")[-1]
        elif v[0] == "shop":
            assert v[1] not in rosters
            rosters[v[1]] = (names[v[2]], int(v[6]))
            declared[v[1]] = int(v[7])
        elif v[0] == "list":
            uid, owner = v[1], int(v[2])
            count = int(v[4])
            position = 0
        elif v[0] == "retail":
            assert v[1] == uid and int(v[2]) == owner and position < count
            address = (uid, 1 + owner + rosters[uid][1]*position)
            assert address not in shelves
            shelves[address] = (names[v[5]], int(v[12]), int(v[13]), count)
            position += 1
    expected = {"Miner": 16, "Blacksmith": 33, "IronWorker": 6}
    if parent["dataTree"] != "32d8a4ccb8216d60beb8b097c9f376842e522862":
        expected["Weaponsmith"] = 32
    if "armorerCatalog" in parent:
        expected["Armorer"] = 20
    assert Counter(name for name, _ in rosters.values()) == expected
    assert Counter(uid for uid, _ in shelves) == Counter(declared)
    assert sum(n for uid, n in declared.items() if rosters[uid][0] not in ("Weaponsmith", "Armorer")) == 2583
    essential = dict(Miner={"Shovel"}, Blacksmith={"SmithHammer", "IronIngot"}, IronWorker={"Tongs", "IronIngot"})
    if "Weaponsmith" in expected:
        # This profession may carry a pick. It has no unconditional digging tool guarantee.
        essential["Weaponsmith"] = set()
    if "Armorer" in expected:
        essential["Armorer"] = set()  # A buyer of finished goods, never a guaranteed bid.
    products = defaultdict(Counter)
    for (uid, _), (name, available, maximum, _) in shelves.items():
        assert 0 <= available <= maximum
        if available:
            products[uid][name] += available
    result = {}
    for role, tools in essential.items():
        ids = [uid for uid, (kind, _) in rosters.items() if kind == role]
        result[role] = {key: sum(products[i][key] > 0 for i in ids) for key in sorted(tools | {"Pickaxe", "Tongs"})}
        result[role]["missing"] = [i for i in ids if not tools.issubset(products[i])]
    return rosters, shelves, result


def independent(data, parent):
    assert data["success"] and data["args"]["trade_audit"]
    assert data["dataTree"] == parent["dataTree"]
    rosters, shelves, service = ledger(parent)
    deficits = {k: (v[0], v[2]-v[1], v[1]) for k, v in shelves.items() if v[1] < v[2]}
    debits, gaps = {}, []
    actions = Counter()
    turn, balance, paid, declines, coverage = [], Counter(), [], [], []
    reference = {}
    previous = {}
    for number, boot in enumerate(data["boots"]):
        log = [r.split("\t") for r in boot["town"]]
        actors = {v[2]: tuple(map(int, v[8:11])) for v in log if v[1:2] == ["state"] and v[3] == "opening"}
        if not number:
            home = actors
        assert home.keys() == actors.keys() and len(home) == 4
        seen, current, catalogs = set(), {}, {}
        for n, v in enumerate(log):
            act = v[1]
            if act == "opened":
                uid = v[2]
                assert uid in rosters and v[3] == rosters[uid][0] and uid not in seen
                if number:
                    assert v[5] == reference[uid]
                reference[uid] = v[5]
                seen.add(uid)
            elif act == "position":
                uid = v[2]
                key = uid, int(v[3])
                assert not number and key not in debits
                assert int(v[5]) == rosters[uid][1] and uid not in seen
                if key not in shelves:
                    gaps.append(("missing shelf", key, int(v[4])))
                    continue
                product, left, capacity, lines = shelves[key]
                assert v[9] == product and int(v[8]) == lines and int(v[10]) == capacity
                debits[key] = product, int(v[4]), left
                assert log[n+1][1:] == ["debit", uid, product, str(left)]
            elif act == "refresh":
                uid, start, end = v[3], v[-2], v[-1]
                if uid in rosters:
                    assert reference[uid] == start
                    reference[uid] = end
                # Recover the caller backwards, including the region test when it actually ran.
                k = n-1
                if log[k][1] == "counter" and log[k][5] == "public":
                    assert log[k][2:5] == v[2:5]
                    k -= 1
                caller = log[k]
                assert caller[1] == "counter" and caller[2:5] == v[2:5] and caller[16] == start
                assert caller[5] in ("buy", "sell", "browse")
                actions[caller[5]+("/changed" if start != end else "/steady")] += 1
                turn.append((number, v[2], uid, caller[5], int(caller[-1])-int(start)))
            elif act == "stamp":
                mark = v[2]
            elif act == "shop":
                uid = v[2]
                if uid in rosters:
                    assert reference[uid] == v[11]
                assert uid not in catalogs.setdefault(mark, {})
                catalogs[mark][uid] = (v[3], tuple(map(int, v[4:7])), v[11], [])
            elif act == "retail":
                catalogs[mark][v[2]][3].append((v[3], int(v[4]), int(v[5])))
            elif act == "cash":
                if v[3] == "before":
                    assert not current
                    current = v
                    continue
                assert current[4:7]+current[8:11] == v[4:7]+v[8:11] and current[2] == v[2]
                if v[16] != "-":
                    start = sum(map(int, current[11:13]))
                    end = sum(map(int, v[11:13]))
                    outgoing = v[4] in ("Sale", "Recovery")
                    expected = (1 if outgoing else -1)*int(v[9])
                    deal = (number, v[2], v[5], v[4], current[7], int(v[8]), int(v[9]), v[6])
                    if v[3] == "after":
                        assert end-start == expected
                        if outgoing:
                            assert current[14] == "True"
                            assert int(current[13])-(int(v[13]) if v[14] == "True" else 0) == int(v[8])
                        else:
                            assert v[14] == "True"
                        if boot["save"]:
                            balance[v[2]] += expected
                        paid.append(deal)
                    else:
                        assert v[3] == "refused" and start == end and current[13:16] == v[13:16]
                        declines.append(deal)
                current = {}
        assert seen == rosters.keys() and not current
        before, after = catalogs["opening"], catalogs["end"]
        shared = before.keys() & previous.keys()
        for uid in shared & rosters.keys():
            assert previous[uid][2:] == before[uid][2:]
        changed = [k for k in shared if previous[k][3] != before[k][3]]
        available = {}
        for i, (facet, x, y) in home.items():
            lines = []
            for uid, (role, site, timestamp, stock) in before.items():
                if facet != site[0]:
                    continue
                radius = max(abs(site[1]-x), abs(site[2]-y))
                for name, count, price in stock:
                    if name in ("Pickaxe", "Shovel", "Tongs", "SmithHammer", "SledgeHammer", "SewingKit", "Bandage"):
                        lines.append((radius, uid, name, count, price))
            available[i] = sorted(lines)
        coverage.append(dict(index=number, stock=available, coldChanged=sorted(changed),
                             matchedPilot=sorted(shared & rosters.keys())))
        previous = after
    if deficits != debits:
        gaps.append(("different witnessed deficits", sorted(deficits.items()), sorted(debits.items())))
    return dict(service=service, deficits=sorted(debits.items()), gaps=gaps, actions=actions, turns=turn,
                paid=paid, refused=declines, savedShopBalance=balance, coverage=coverage)


def challenge(data, parent):
    from check_trade_audit import audit
    original = independent(data, parent)
    assert not original["gaps"]
    expected = audit(data)
    observed = Counter()
    for stage in expected["stages"]:
        for contact in stage["contacts"]:
            observed[contact["action"]+("/changed" if contact["changed"] else "/steady")] += 1
    assert observed == original["actions"]
    count = 0
    for tag, stage, col, value in (
            ("position", None, 4, "800"), ("debit", None, 4, "-1"), ("opened", None, 4, "2"),
            ("opened", None, 5, "1"), ("counter", "buy", 12, "100"), ("counter", "public", 6, "2"),
            ("counter", "selected", 6, "12345"), ("counter", "sell", 3, "1"), ("refresh", None, 5, "1"),
            ("cash", "refused", 11, "0"), ("cash", "after", 11, "-1"), ("flush", None, 2, "1")):
        for b in data["boots"]:
            lines = b["town"]
            key = 5 if tag == "counter" else 3
            match = next((i for i, r in enumerate(lines) if r.split("\t")[1] == tag and
                          (stage is None or r.split("\t")[key] == stage)), None)
            if match is None:
                continue
            saved = lines[match]
            tokens = saved.split("\t")
            assert tokens[col] != value
            tokens[col] = value
            lines[match] = "\t".join(tokens)
            try:
                result = audit(data)
                if result["unplaced"] or independent(data, parent)["gaps"]:
                    count += 1
                else:
                    raise RuntimeError(("Accepted corrupt witness", tag, stage, col))
            except (AssertionError, KeyError, ValueError):
                count += 1
            finally:
                lines[match] = saved
            break
    assert expected == audit(data)
    return count


if __name__ == "__main__":
    assert __debug__
    ref = read(sys.argv[1])
    for path in sys.argv[2:]:
        data = read(path)
        result = independent(data, ref)
        result["mutations"] = challenge(data, ref)
        print(json.dumps(result))
        assert not result["gaps"]
