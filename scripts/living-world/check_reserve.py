"""Independent whole-footprint test on a sterile boot. All names and plots come from public definitions."""
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
import re
import sys
from xml.etree import ElementTree

from check_scale import read
import check_machine

root = Path(__file__).resolve().parents[2]
paths = ("System/XML/Regions.xml", "Scripts/System/Misc/World.cs", "Shardfolk/Settlements.cfg",
         "Shardfolk/BuilderPlots.cfg", "Scripts/Items/Houses/Houses.cs", "Scripts/Items/Houses/HousePlacementTool.cs",
         "Scripts/Custom/Shardfolk/BuilderWork.cs", "Scripts/Custom/Shardfolk/TrailMark.cs")


def expected():
    files = [root / "Data" / p for p in paths]
    sources = {p: sha256(f.read_bytes()).hexdigest() for p, f in zip(paths, files)}
    world, cfg, plots = [f.read_text("utf-8-sig") for f in files[1:4]]
    method = world.split("public static bool IsSeaTown(")[1].split("return true;")[0]
    sea = set(re.findall(r'IsPartOf\("([^"]+)"', re.sub("//.*", "", method)))
    facets = ElementTree.parse(files[0]).getroot().findall("Facet")
    names = [f.get("name") for f in facets]
    assert names == "Lodor Sosaria Underworld SerpentIsland IslesDread SavagedEmpire Atlantis".split()
    towns = {(names[int(v[1])], v[2]) for v in (l.split("|") for l in cfg.splitlines()) if v[0] == "town"}
    assert len(towns) == 34 and len(sea) == 7
    additional = set("VillageRegion TownRegion BardTownRegion DawnRegion LunaRegion UmbraRegion".split())
    regions = {}
    for f in facets:
        for node in f.iter("region"):
            site = facet, cls, name = f.get("name"), node.get("type"), node.get("name")
            if cls not in additional and (facet, name) not in towns and name not in sea:
                continue
            assert site not in regions
            areas = regions[site] = []
            for rect in node.findall("rect"):
                x, y, w, h = [int(rect.get(k)) for k in ("x", "y", "width", "height")]
                assert w > 0 and h > 0
                areas.append((x, y, x+w, y+h))
            assert areas
    assert towns <= {(f, n) for f, _, n in regions} and sea <= {n for _, _, n in regions}
    assert len(regions) == 46 and sum(map(len, regions.values())) == 148
    configured = {(names[f], x, y, z) for f, x, y, z in
                  (map(int, l.split("|")) for l in plots.splitlines() if l.strip() and not l.strip().startswith("#"))}
    return sources, regions, configured


def distance(area, x, y):
    # Enumerate 64 occupied cells. Clamp each to an actual tile of this rectangle.
    x0, y0, ex, ey = area
    return min(max(abs(p-min(ex-1, max(x0, p))), abs(q-min(ey-1, max(y0, q))))
               for p, q in product(range(x-3, x+5), range(y-3, y+5)))


def covered(rect, x, y):
    # Intersect the footprint with the rectangle expanded on every side by 200 tiles.
    x0, y0, ex, ey = rect
    return x+4 >= x0-200 and x-3 < ex+200 and y+4 >= y0-200 and y-3 < ey+200


def check(data):
    assert data["success"] and data["args"]["world"] == "empty" and data["args"]["probe"] == "Reserve"
    assert check_machine.check(data)
    boot, = data["boots"]
    assert boot["forceCompile"] and not boot.get("forced") and not boot["save"]
    assert all(x["clients"] == x["accounts"] == 0 for x in boot["rows"])
    digest, expected_areas, plots = expected()
    assert data["geometry"] == digest
    rows = [l.split("\t") for l in boot["reserve"]]
    assert {v[0] for v in rows} == {"region", "area", "test", "plot", "footprint", "cost"}
    assert [v[1:] for v in rows if v[0] == "footprint"] == [["-3", "-3", "5", "5"]]
    entries = [tuple(map(int, v[1:])) for v in rows if v[0] == "cost"]
    assert [v for v in entries if v[0] == 0x64] == [(0x64, 30000, 0, 4, 0)]
    names, rectangles = {}, {}
    for record, *v in rows:
        if record == "region":
            z = int(v[0])
            assert z not in names and len(v) == 4
            names[z] = tuple(v[1:])
        if record == "area":
            j, z, *rect = map(int, v)
            assert j not in rectangles and z in names
            rectangles[j] = (z, tuple(rect))
    assert set(names) == set(range(46)) and set(names.values()) == set(expected_areas)
    assert Counter((names[z], r) for z, r in rectangles.values()) == Counter(
        (k, r) for k, areas in expected_areas.items() for r in areas)
    tested, blocked, outside = Counter(), Counter(), Counter()
    for record, *v in rows:
        if record != "test":
            continue
        j, dx, dy, gap, n, x, y, z, measured, owner, marker = map(int, v)
        tested[j, dx, dy, gap, n] += 1
        index, rect = rectangles[j]
        facet = names[index][0]
        assert measured == gap == distance(rect, x, y)
        assert z == (-96 if dx == 0 else 87)
        for sign, coord, a, b in ((dx, x, rect[0], rect[2]), (dy, y, rect[1], rect[3])):
            if sign:
                assert (coord+4 == a-gap if sign < 0 else coord-3 == b-1+gap)
            else:
                assert coord == (a, (a+b-1)//2, b-1)[n]
        # A 201-tile pass against the source rectangle can still hit another part of this town or a neighbor.
        hits = {i for i, other in rectangles.values() if names[i][0] == facet and covered(other, x, y)}
        assert owner == min(hits, default=-1) and marker == int(bool(hits))
        blocked[gap, bool(hits)] += 1
        if gap == 201 and hits:
            outside["same region" if index in hits else "neighbor only"] += 1
    required = Counter((j, dx, dy, g, a) for j in rectangles for dx, dy in product((-1, 0, 1), repeat=2)
                       if dx or dy for g in range(199, 202) for a in range(1 if dx and dy else 3))
    assert required == tested and sum(tested.values()) == 7104
    assert blocked[199, True] == blocked[200, True] == 2368
    assert blocked[201, True] and blocked[201, False]
    for record, *v in rows:
        if record != "plot":
            continue
        facet = v[0]
        x, y, z, owner = map(int, v[1:5])
        plots.remove((facet, x, y, z))
        nearest = min((distance(r, x, y), names[i][2]) for i, r in rectangles.values() if names[i][0] == facet)
        print("configured", facet, "nearest", nearest, "ground and re-mark", v[5:])
        assert nearest[0] > 200 and owner == -1 and v[5:] == ["True", "duplicate"]
    assert not plots
    print("towns 34, sea 7, protected", len(names), "rectangles", len(rectangles), "checks",
          sum(tested.values()), "blocked", dict(blocked), "201 overlaps", dict(outside))
    print("small old house catalogue", entries)


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
