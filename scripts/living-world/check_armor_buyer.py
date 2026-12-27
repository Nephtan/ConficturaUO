"""Follow the actual shield outlet without using a prior price as live demand."""
from hashlib import sha256
from pathlib import Path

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


if __name__ == "__main__":
    assert __debug__
    old(Path("docs/living-world/evidence"))
