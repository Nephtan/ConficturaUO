"""Follow the actual shield outlet without using a prior price as live demand."""
from hashlib import sha256
from pathlib import Path
import sys

from check_scale import read
from vendor_census import parse


ROLE = "Server.Mobiles.Armorer"
SHIELD = "Server.Items.WoodenKiteShield"


def armor(cut):
    shops = {k: s for k, s in cut["shops"].items() if s.name == ROLE}
    assert len(shops) == 20 and 65609 in shops
    assert all(s.catalogs[3][0] == "Server.Mobiles.SBMetalShields" for s in shops.values())
    return dict(shops=shops)


def shield(raw, cut):
    # Cross-check the parsed table independently, resolving type numbers anew at each opening.
    names = {}
    vendors, bids = set(), {}
    for line in raw:
        v = line.split("\t")
        if v[0] == "type":
            names[v[1]] = v[2]
        if v[0] == "shop" and names[v[2]] == ROLE:
            vendors.add(int(v[1]))
        if v[0] == "bid" and names[v[3]] == SHIELD and int(v[1]) in vendors:
            uid = int(v[1])
            assert uid not in bids and int(v[2]) == 3
            bids[uid] = int(v[4])
    assert vendors == cut["shops"].keys()
    assert bids == {i: s.bids[3, SHIELD] for i, s in cut["shops"].items() if (3, SHIELD) in s.bids}
    return set(bids)


def old(folder):
    for n, expected in ((140, (6, 5, 6, 3)), (142, (4, 5, 5, 6))):
        data = read(folder / ("lw%d.json.gz" % n))
        a, b = data["boots"]
        assert data["success"] and a["save"] and not b["save"]
        before, after = check_pair(a, b)
        assert before == expected and after == (True, False)
        print(n, before, after)


def check_pair(a, b):
    cuts, memberships = [], []
    for boot in (a, b):
        raw = boot["vendors"]
        assert sha256(("\n".join(raw)+"\n").encode()).hexdigest() == boot["catalogHash"]
        cut = armor(parse(raw, boot["index"], "end" if boot["save"] else "started"))
        cuts.append(cut)
        memberships.append(shield(raw, cut))
    l, r = memberships
    assert cuts[0]["shops"].keys() == cuts[1]["shops"].keys()
    assert all(s.ticks == cuts[1]["shops"][i].ticks for i, s in cuts[0]["shops"].items())
    flags = len(l & r), len(l - r), len(r - l), 20 - len(l | r)
    return flags, (65609 in l, 65609 in r)


def paired(data):
    from catalog_pair import sample, views
    from catalog_checks import roles, measurements, difference
    assert data["armorerCatalog"] == "e6057ffcfae3a65e9ee9f62278fbb3ccc7d815ef95489ce81d742fdda653713a"
    prior, imports = sample(data["boots"][0], "parent", roles(data))
    assert imports == {1: 107}
    first = armor(prior)
    print(data["args"]["label"], measurements(first))
    # The legacy position numbers encode a book then a row within the book.
    # Reconstruct them from the flat first snapshot, independently of sample().
    cuts = data["boots"][0]
    recovered = set()
    for uid, shop in prior["shops"].items():
        for n in range(shop.lists):
            group = [item for item in shop.asks.values() if item[0] == n]
            for row, item in enumerate(group):
                remaining, maximum = item[-2:]
                if remaining != maximum:
                    recovered.add((uid, 1+n+row*shop.lists, maximum-remaining))
    recorded = [tuple(map(int, v.split("\t")[1:])) for v in cuts["catalogEvents"] if v.startswith("position\t")]
    assert sorted(recovered) == sorted(recorded)
    print("positions", sorted(recovered))
    for name, branch in views(data):
        _, saved, opened = branch["boots"]
        before, _ = sample(saved, name, roles(data))
        after, versions = sample(opened, name, roles(data))
        assert not difference(prior, before)
        assert versions == ({4: 87, 3: 20} if name == "v3" else {4: 107})
        a, b = armor(before), armor(after)
        change = difference(a, b)
        assert name == "v3" or not change
        flags, outlet = check_pair(saved, opened)
        print(name, dict(change), "kept lost new neither", flags, "local", outlet)
        for uid in (65609, 65610, 65633):
            shop = after["shops"][uid]
            print(uid, [(shop.catalogs[i][0].split(".")[-1], price) for (i, kind), price in shop.bids.items()
                        if kind == SHIELD])
    return prior


def trials(data):
    from catalog_pair import sample, views
    from challenge_catalog import reject
    from catalog_checks import roles
    # Shift one real deficit, invent one on the Armorer and change a sole role-specific write.
    first = data["boots"][0]
    witness = first["catalogEvents"]
    index = next(i for i, v in enumerate(witness) if v.startswith("position\t65610\t"))
    previous = witness[index]
    witness[index] = previous.rsplit("\t", 1)[0] + "\t2"
    n = reject(lambda: sample(first, "parent", roles(data)))
    witness.pop(index)
    n += reject(lambda: sample(first, "parent", roles(data)))
    witness.insert(index, previous)
    at = witness.index("read\t65609\t1") + 1
    witness.insert(at, "position\t65609\t1\t1")
    n += reject(lambda: sample(first, "parent", roles(data)))
    witness.pop(at)
    for mode, branch in views(data):
        event = branch["boots"][1]
        records = event["catalogEvents"]
        for shop in (65609, 65610):
            at = next(i for i, v in enumerate(records) if v.startswith("write\t%d\t" % shop))
            previous = records[at]
            records[at] = previous[:-1] + ("3" if previous[-1] == "4" else "4")
            n += reject(lambda: sample(event, mode, roles(data)))
            records[at] = previous
        sample(event, mode, roles(data))
    assert n == 7
    print("Additional wrong writes and address mutations rejected", n)


if __name__ == "__main__":
    assert __debug__
    old(Path("docs/living-world/evidence"))
    for filename in sys.argv[1:]:
        data = read(filename)
        paired(data)
        trials(data)
