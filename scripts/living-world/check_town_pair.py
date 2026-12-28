"""Compare the 34 registered settlement footprints against nonprivate historic NPC evidence.

Run from the LivingWorld root with no arguments. Never touches a world, a save or a server.
"""
from collections import Counter
import csv
import gzip
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
from xml.etree.ElementTree import parse

if len(sys.argv) != 1:
    raise SystemExit("No arguments. Run from the repository root.")

from check_market import geography, markets
from check_terrain import blocks
from vendor_census import parse as read_vendors

EVIDENCE = Path("docs/living-world/evidence")
PRIOR = Path(r"D:\ConficturaUOTestTools\Research\Shardfolk\Evidence")
GOODS = ("IronIngot Log Board Cloth UncutCloth BoltOfCloth Leather Bandage Pickaxe Shovel "
         "Hatchet Tongs SmithHammer TinkerTools TinkersTools SewingKit Scissors Saw Hammer FletcherTools").split()
ESSENTIALS = set(("Armorer Blacksmith Bowyer Carpenter Healer Herbalist Mage Miner Provisioner "
                  "Tailor Tinker Weaponsmith Weaver IronWorker LeatherWorker Tanner").split())
PAIRS = list(combinations(range(len(geography)), 2))
assert len(PAIRS) == 561
digests = {}


def read(path, zipped=True):
    data = path.read_bytes()
    digests[path.name] = sha256(data).hexdigest()
    return gzip.decompress(data) if zipped else data


def boots(n):
    return json.loads(read(EVIDENCE / ("lw%d.json.gz" % n)))["boots"]


def footprints():
    facets = parse("Data/System/XML/Regions.xml").findall("Facet")
    for name, facet, x, y in geography:
        reg, = (w for w in facets[facet].iter("region") if w.get("name") == name)
        boxes = [tuple(int(r.get(k)) for k in ("x", "y", "width", "height")) for r in reg.findall("rect")]
        assert boxes and any(a <= x < a+w and b <= y < b+h for a, b, w, h in boxes)
        yield facet, boxes


def inside(i, site, radius=None):
    _, m, x, y, _ = site
    facet, boxes = regions[i]
    cx, cy = geography[i][2:]
    return m == facet and (radius is None or max(abs(x-cx), abs(y-cy)) <= radius) and any(
        a <= x < a+w and b <= y < b+h for a, b, w, h in boxes)


def group(rows, radius=None):
    return [{site[0] for site in rows if inside(i, site, radius)} for i in towns]


def visible(books, keys):
    result = Counter()
    for key in keys:
        shop = books[int(key)]
        if not shop.active or not shop.seller:
            continue
        left = shop.limit
        # Match the occupied-row order in TownTrade.Listed, including ineligible rows.
        for _, kind, product, art, hue, base, scalar, slots, args, amount, maximum in shop.asks.values():
            if amount <= 0:
                continue
            if not left:
                break
            left -= 1
            if kind == "Server.Mobiles.GenericBuyInfo" and slots == args == 0 and base > 0 and product:
                result[product.split(".")[-1]] += amount
    return {kind: result[kind] for kind in GOODS}


def public(boot):
    return read_vendors(boot["vendors"], boot["index"])["shops"]


def census():
    database = [public(b) for b in boots(140)]
    types = {(s.name.split(".")[-1], s.facet) for s in database[0].values()}
    names = {t for t, _ in types}
    source = read(PRIOR/"04/sites-bx8/approaches.tsv.gz").decode("utf-8-sig").splitlines()
    rows = []
    available = []
    for r in csv.DictReader(source, delimiter="\t"):
        kind = r["type"].split(".")[-1]
        if kind in names:
            position = (kind, *(int(r[k]) for k in ("map", "x", "y", "z")))
            rows.append(position)
            if r["result"] == "approach":
                available.append(position)
    # Cross-file join by typed population and facet. Approach rows have no vendor serial.
    assert len(names) == 115 and len(rows) == 1168
    for db in database:
        assert Counter((s.name.split(".")[-1], s.facet) for s in db.values()) == Counter(r[:2] for r in rows)
    all_roles, ready = group(rows), group(available)
    shops, _ = markets("open", boots(19)[0]["market"])
    regular = {key: z[:5] for key, z in shops.items()}
    for db in database:
        assert all((db[int(k)].name.split(".")[-1], db[int(k)].facet) == z[:2] for k, z in regular.items())
    ordinary = group(regular.values())
    common = {r[0] for r in regular.values()}
    assert len(common) == 83 and len(regular) == 988
    assert all(ordinary[i] <= all_roles[i] for i in towns)
    # Reconstruct the separate regular-only result across opening and closing positions.
    for number in (18, 19):
        for b in boots(number):
            for phase in ("open", "close"):
                arm = group([v[:5] for v in markets(phase, b["market"])[0].values()])
                assert max((len(arm[a] | arm[c]), a, c) for a, c in PAIRS) == (47, 1, 16)
    def rank(g):
        return sorted(((len(g[a] | g[b]), len(ordinary[a] | ordinary[b]), a, b)
                       for a, b in PAIRS), reverse=True)
    top = rank(all_roles)
    ties = [x for x in top if x[0] == top[0][0]]
    assert ties == [(54, 46, 13, 16), (54, 44, 6, 16), (54, 42, 16, 20)]
    assert rank(ready)[:3] == ties
    _, _, other, main = top[0]
    pair = (main, other)
    assert ESSENTIALS <= ordinary[main]
    # Reverse check by role membership before applying a regular-service tiebreak.
    by_role = {kind: {i for i in towns if kind in all_roles[i]} for kind in names}
    assert all(sum(a in x or b in x for x in by_role.values()) == total for total, _, a, b in top)
    terrain = []
    for b in boots(135):
        tally = Counter()
        for r in blocks(b):
            tally[r[0]-1, r[3]] += sum(r[-3:])
        terrain.append([[tally[i, j] for j in range(4)] for i in pair])
    assert terrain[0] == terrain[1] == [[31, 23, 1, 1], [0, 142, 5, 3]]
    bank = json.loads(read(PRIOR/"05/bank-census-fp486.json", False).decode("utf-8-sig"))
    sample = [r.split("\t") for r in boots(127)[0]["districts"]]
    details = []
    for j, i in enumerate(pair):
        town, facet, x, y = geography[i]
        keys = sorted(k for k, z in regular.items() if inside(i, z))
        assert not (Counter(regular[k] for k in keys) - Counter(available))
        counts = [sum(inside(i, z) for z in records) for records in (rows, available)]
        assert counts[0] == counts[1] and ready[i] == all_roles[i]
        walks = [r for r in sample if int(r[0]) == i+1 and r[1] == "walk"]
        assert len(walks) == 4
        details.append(dict(town=town, facet=facet, center=[x, y], vendors=counts[0],
                            ordinary=len(keys), types=sorted(all_roles[i]), regular=sorted(ordinary[i]),
                            regularWithin48=sorted(group(regular.values(), 48)[i]),
                            beforeAndCold=[visible(db, keys) for db in database],
                            bankReturns=sum(r["towns"][town].get("returned", 0) for r in bank["runs"]),
                            historicalWalks=walks, mountainTreeForgeAnvil=terrain[0][j],
                            counters=[[int(k), *regular[k], max(abs(x-regular[k][2]), abs(y-regular[k][3]))]
                                      for k in keys if regular[k][0] in ESSENTIALS]))
    covered = all_roles[main] | all_roles[other]
    registered = set.union(*all_roles)
    return dict(inputs=digests, pairs=len(top), top=ties, ordinaryAlternative=[47, 1, 16],
                placed=len(names), inTown=len(registered), ordinaryInTown=len(set.union(*ordinary)),
                withApproach=len(set.union(*ready)), essential=sorted(ESSENTIALS), selected=details,
                missingHere=sorted(registered-covered), elsewhere=sorted(names-registered),
                pairRoles=sorted(covered), pairedOrdinary=sorted(ordinary[main] | ordinary[other]))


regions = list(footprints())
towns = range(len(regions))
if __name__ == "__main__":
    print(json.dumps(census(), indent=2, sort_keys=True))
