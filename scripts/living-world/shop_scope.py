"""Opening and closing shelf snapshots relative to EACH synthetic admission, never a route or a bid."""
from collections import Counter, defaultdict
import json
import sys
from check_scale import read
from check_town import row, state

# WorkshopOrders.Kits and Errands.FieldTools. Not an assertion that a particular item can be equipped.
kits = {"Blacksmith": {"SmithHammer", "SledgeHammer", "Tongs"},
        "Tailoring": {"SewingKit"},
        "Carpentry": set("Saw DovetailSaw Hammer DrawKnife Froe Inshave JointingPlane MouldingPlane Nails Scorp SmoothingPlane".split()),
        "Bowcraft": {"FletcherTools"}, "Tinkering": {"TinkerTools", "TinkersTools"},
        "Miner": {"Pickaxe", "Shovel"}, "Lumberjacking": {"Hatchet", "Axe"}}
shop = "ms kind id trade facet x y z minimum buyer seller restock".split()
line = "ms kind id product quantity price".split()


def census(data):
    assert data["args"]["cycle"] and data["args"]["probe"] == "Town"
    homes = {}
    report = []
    for b in data["boots"]:
        shops, stock = {}, defaultdict(list)
        mark, primary, checked, visits = None, Counter(), defaultdict(set), defaultdict(list)
        for v in (s.split("\t") for s in b.get("town", [])):
            if v[1] == "stamp":
                mark = v[2]
            if v[1] == "state" and mark == "opening" and b["index"] == 0:
                x = row(state, v)
                assert x["id"] not in homes
                homes[x["id"]] = x
            if v[1] == "primary":
                worker = int(v[2])
                if v[3] == "search" and v[7] == "tool":
                    checked[worker].add(int(v[4]))
                    primary[worker, "checked"] += 1
                    primary[worker, "matched"] += int(v[9] != "-")
                if v[3] == "visit":
                    visits[worker].append((int(v[0]), int(v[4]), v[7], v[9], int(v[10])))
            if v[1] == "shop":
                assert mark in ("opening", "end")
                x = row(shop, v)
                distances = {i: max(abs(p["x"] - x["x"]), abs(p["y"] - x["y"]))
                             for i, p in homes.items() if p["facet"] == x["facet"]}
                assert distances and x["minimum"] == min(distances.values()), "Home or roster moved"
                assert (mark, x["id"]) not in shops
                shops[mark, x["id"]] = (x, distances)
            if v[1] == "retail":
                item = row(line, v)
                assert shops[mark, item["id"]][0]["seller"] == "True"
                stock[mark, item["id"]].append(item)
        for actor, home in homes.items():
            job = home["specialty"] if home["specialty"] != "-" else home["job"]
            if job not in kits:
                continue
            info = dict(boot=b["index"], actor=actor, job=job, examined=primary[actor, "checked"],
                        vendors=len(checked[actor]), matched=primary[actor, "matched"], visits=visits[actor])
            for mark in ("opening", "end"):
                lines = []
                for (phase, host), (x, distances) in shops.items():
                    if phase != mark or actor not in distances:
                        continue
                    for item in stock[mark, host]:
                        if item["product"] in kits[job]:
                            lines.append((host, x["trade"], x["minimum"], distances[actor], item["product"],
                                          item["quantity"], item["price"], host in checked[actor]))
                info[mark] = sorted(lines, key=lambda q: q[3]) if any(k[0] == mark for k in shops) else None
            report.append(info)
    return report


if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(json.dumps(census(read(path)), indent=2))
