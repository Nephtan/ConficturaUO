"""Cross-check semantic sites against the actual assembly and both cuts. Emit no player records."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys
import vendor_sources as source
import vendor_census as view

excluded = {"Server.Mobiles.BaseGuildmaster", "Server.Mobiles.PlayerBarkeeper",
            "Server.Factions.BaseFactionVendor", "Server.Mobiles.CustomHairstylist"}
families = {"public", "personal", "shoppe", "listing", "vendor"}
pilots = ("IronIngot ShadowIronIngot DullCopperIngot Pickaxe Tongs SmithHammer Dagger Log Board Hatchet "
          "Saw Club Bandage Cloth BoltOfCloth SewingKit Scissors TinkersTools Spellbook").split()


def canonical(name):
    return "object" if name == "System.Object" else name.replace("+", ".")


def ancestry(info, name):
    result = set()
    while name in info["classes"]:
        assert name not in result
        result.add(name)
        name = info["classes"][name][1]
    return result


def member(info, name, field, lists):
    owner = info["vendors"][name]["owners"][field]
    body, = info["members"][owner][field]
    code = body["detail"]
    if "returntrue;" in code:
        return 1
    if "returnfalse;" in code:
        return 0
    if "return(m_SBInfos.Count>0);" in code:
        return int(lists > 0)
    assert "returnIsActiveVendor;" in code and field != "IsActiveVendor", code
    return member(info, name, "IsActiveVendor", lists)


def verify(info, cut):
    expected = {canonical(name): (role, canonical(parent), "abstract" if abstract else "concrete")
                for name, (role, parent, abstract) in cut["classes"].items()}
    assert expected == info["classes"]
    assert all(expected[canonical(k)][0] in families and expected[canonical(k)][2] == "concrete"
               for k in cut["counts"])
    for shop in cut["shops"].values():
        name = canonical(shop.name)
        assert (shop.active, shop.seller, shop.buyer) == tuple(
            member(info, name, x, shop.lists) for x in ("IsActiveVendor", "IsActiveSeller", "IsActiveBuyer"))
        assert shop.limit == (500 if "Server.Mobiles.Sage" in ancestry(info, name) else 250)
        variants = info["vendors"][name]["potential"]
        for catalog, _, table, size in shop.catalogs:
            assert canonical(catalog) in variants
            if size < 0:
                assert catalog == "Server.Custom.Confictura.Shardfolk.IronCounter+CounterBook"
            else:
                assert table and expected[canonical(table)][0] == "purchase"
        for val in shop.asks.values():
            assert canonical(val[1]) in expected and expected[canonical(val[1])][0] == "retail" and val[2]


def ordinary(info, shop):
    return shop.active and not ancestry(info, shop.name).intersection(excluded)


def visible(shop):
    # Same positive-row limit as BaseVendor.VendorBuy and TownTrade.Listed. No stock, route or access probe.
    left = shop.limit
    for value in shop.asks.values():
        if value[-2] <= 0:
            continue
        if left == 0:
            break
        left -= 1
        yield value


def scope(info, cut):
    screen, plain, table = defaultdict(set), defaultdict(set), defaultdict(set)
    for uid, shop in cut["shops"].items():
        common = ordinary(info, shop)
        if shop.seller:
            for row in visible(shop):
                screen[row[2]].add(uid)
                if common and row[1] == "Server.Mobiles.GenericBuyInfo" and row[7] == row[8] == 0:
                    plain[row[2]].add(uid)
        if common and shop.buyer:
            for _, t in shop.bids:
                table[t].add(uid)
    return screen, plain, table


def recount(boot):
    # Independent raw join by serial, catalog slot and active key. No Shop, changes or offers helpers.
    names, clocks, catalogs = {}, {}, {}
    shelves, allkeys, bids = defaultdict(dict), defaultdict(dict), defaultdict(Counter)
    for raw in boot["vendors"]:
        f = raw.split("\t")
        if f[0] == "type":
            names[f[1]] = f[2]
        if f[0] == "shop":
            clocks[f[1]] = names[f[2]], f[4], f[5]
        if f[0] == "list":
            catalogs[f[1], f[2]] = names[f[3]]
        if f[0] == "bid":
            bids[f[1]][catalogs[f[1], f[2]], names[f[3]], f[4]] += 1
        if f[0] in ("retail", "absent"):
            parent = f[1]
            key = f[-1]
            assert key not in allkeys[parent]
            if f[0] == "retail":
                shelves[parent][key] = int(f[-3]), int(f[-2])
                allkeys[parent][key] = shelves[parent][key]
            else:
                allkeys[parent][key] = int(f[3]), int(f[2])
    return clocks, shelves, allkeys, bids


def independent(data, delta):
    times, active, allkeys, bids = recount(data["boots"][0])
    times2, active2, allkeys2, bids2 = recount(data["boots"][1])
    assert times == times2 and len(times) == delta["sameType"]
    assert sum(bids[i] != bids2[i] for i in times) == delta["differentPurchasing"]
    assert sum(set(active[i]) != set(active2[i]) for i in times) == delta["differentActiveRetail"]
    counts = Counter()
    for uid in times:
        for k, size in allkeys[uid].items():
            if k not in allkeys2[uid]:
                counts["lost"] += 1
            elif size != allkeys2[uid][k]:
                counts["changed"] += 1
            if k in active[uid] and k not in active2[uid]:
                counts["left"] += 1
                counts["withdrawnUnits"] += size[0]
                counts["leftBelowLimit"] += size[0] < size[1]
                counts["leftEmpty"] += size[0] == 0
        for k in set(allkeys2[uid])-set(allkeys[uid]):
            counts["new"] += 1
            counts["newUnits"] += allkeys2[uid][k][0]
    for a, b in (("lost", "unmatched"), ("changed", "quantityDifference"), ("new", "newKeys"),
                 ("newUnits", "newQuantities"), ("left", "leftActive")):
        assert counts[a] == delta[b], (a, b)
    return counts


def transition(left, right):
    return len(left), len(right), len(left-right), len(right-left)


def compare(info, cuts, data):
    delta = view.changes(*cuts)
    witness = independent(data, delta)
    print("raw independent", witness)
    start, end = (scope(info, cut) for cut in cuts)
    print("Changed product sets by shop. Positive window, regular plain window, regular purchasing")
    print(*(len(set().union(*(l[t] ^ r[t] for t in set(l) | set(r)))) for l, r in zip(start, end)))
    print("before after lost gained for plain window and regular purchasing")
    for t in pilots:
        key = "Server.Items."+t
        print(t, *(transition(l[key], r[key]) for l, r in zip(start[1:], end[1:])))
    for cut in cuts:
        stores = list(cut["shops"].values())
        print("roles", Counter((s.active, s.seller, s.buyer) for s in stores),
              "facets", Counter(s.facet for s in stores))
        print("catalog types", len({c[0] for s in stores for c in s.catalogs}),
              "total units", sum(v[-2] for s in stores for v in s.asks.values()),
              "empty, full flags", Counter((v[-2] == 0, v[-2] == v[-1]) for s in stores for v in s.asks.values()))
        print("eligible family before individual gates", sum(ordinary(info, s) for s in stores),
              "beyond shelf limit", sum(sum(v[-2]>0 for v in s.asks.values())>s.limit for s in stores))


def path(info, who, family):
    if family != "public":
        return family
    bases = ancestry(info, who)
    specials = {b.split(".")[-1] for b in bases & excluded}
    if specials:
        return "+".join(sorted(specials))
    if who in ("Server.Custom.Confictura.Shardfolk.DeedOffice", "Server.Custom.Confictura.Shardfolk.IronCounter"):
        return who.split(".")[-1]
    if not member(info, who, "IsActiveVendor", 1):
        return "inactive"
    if not info["vendors"][who]["potential"]:
        return "empty"
    return "catalog"


def declarations(info, revision):
    # Match Build.cs and SpawnGenerator.Parse at the pinned revision. Preserve every alternate and stopped entry.
    assert re.fullmatch("[0-9a-f]{40}", revision)

    def contents(path):
        data = subprocess.check_output(["git", "show", revision+":"+path])
        return data.decode("utf-8-sig", errors="replace")

    maps = re.findall(r'SpawnGenerator\.Parse\(e\.Mobile, "([a-zA-Z]+\.map)"\)',
                      contents("Data/Scripts/System/Misc/Build.cs"))
    assert set(maps) == {"animals.map", "dangers.map", "land.map", "pirates.map", "scary.map", "spread.map",
                         "towns.map", "world.map", "Spawns.map"} and len(maps) == 9
    names = {}
    for name, (family, _, state) in info["classes"].items():
        if family in families:
            key = name.split(".")[-1].lower()
            assert key not in names
            names[key] = name
    found, total = defaultdict(list), Counter()
    for label in maps:
        path = ("Info/Custom/" if label == "Spawns.map" else "Data/Spawns/")+label
        for no, line in enumerate(contents(path).splitlines(), 1):
            values = line.split("|")
            if len(values) < 19 or values[0].lower() == "##":
                continue
            assert values[0].lower() in ("*", "stopped") and len(values) >= 22
            for col in range(1, 7):
                for spec in values[col].split(":"):
                    words = spec.strip().lower().split()
                    if not words or words[0] not in names:
                        continue
                    name = names[words[0]]
                    assert info["classes"][name][2] == "concrete"
                    assert len(words) == 1 or words[1:] == ["localspawn"]
                    kind = "running" if values[0] == "*" else "stopped"
                    total[kind, col] += 1
                    found[name].append((label, no, col, kind, values[col+15]))
    print("Map class specifications by command, column and distinct types", total, len(found))
    return found


def manifest(rows, info, cuts, decl):
    origins = {r["owner"]: r["file"]+"#L"+r["line"] for r in rows
               if r["kind"] == "type" and r["family"] in families}
    # The two ResidentMobile declarations are one type.
    header = ("family class path source creationOrTypeSites mapSpecs stoppedSpecs active seller buyer InitSBInfo potentialCatalogs "
              "VendorBuy VendorSell OnBuyItems OnSellItems CheckVendorAccess before after "
              "retailBefore retailAfter purchasingBefore purchasingAfter").split()
    out = ["\t".join(header)]
    for who, (role, _, state) in sorted(info["classes"].items()):
        if role not in families or state != "concrete":
            continue
        row = [role, who, path(info, who, role), origins[who], len(info["sites"][who]), len(decl[who]),
               sum(spec[3] == "stopped" for spec in decl[who])]
        if role == "public":
            entry = info["vendors"][who]
            for method in ("IsActiveVendor", "IsActiveSeller", "IsActiveBuyer"):
                a, b = (member(info, who, method, i) for i in (0, 1))
                row.append(a if a == b else "list")
            row.extend([entry["owners"]["InitSBInfo"], ",".join(entry["potential"]) or "-"])
            row.extend(entry["owners"][m] for m in ("VendorBuy", "VendorSell", "OnBuyItems",
                                                     "OnSellItems", "CheckVendorAccess"))
        else:
            row.extend(["-"]*10)
        row.extend(cut["counts"].get(who, 0) for cut in cuts)
        for which in ("asks", "bids"):
            row.extend(sum(len(getattr(s, which)) for s in cut["shops"].values() if s.name == who)
                       if role == "public" else "-" for cut in cuts)
        assert len(row) == len(header)
        out.append("\t".join(map(str, row)))
    return "\n".join(out)+"\n"


def run(metadata, receipt):
    data = view.read(receipt)
    meta = json.loads(Path(metadata).read_bytes())
    assert meta["truth"] == data["truth"]
    for commit in (meta["source"], data["source"]):
        assert re.fullmatch("[0-9a-f]{40}", commit)
        assert subprocess.check_output(["git", "rev-parse", commit+":Data"], text=True).strip() == data["dataTree"]
    rows = source.table(metadata)
    info = source.compiled(rows)
    cuts = view.check(data)
    for cut in cuts:
        verify(info, cut)
    compare(info, cuts, data)
    return manifest(rows, info, cuts, declarations(info, meta["source"]))


if __name__ == "__main__":
    assert __debug__
    result = run(*sys.argv[1:3])
    if len(sys.argv) == 4:
        assert Path(sys.argv[3]).read_text(encoding="utf8") == result
    print("source, role, class and inventory rows verified", len(result.splitlines())-1)
