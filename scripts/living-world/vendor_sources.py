"""Reconcile all vendor-family symbols with catalog construction sites and explicit unresolved expressions."""
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys

public = "Server.Mobiles.BaseVendor"
dispatch = ("InitSBInfo", "IsActiveVendor", "IsActiveSeller", "IsActiveBuyer", "GetBuyInfo", "GetSellInfo",
            "RestockDelay", "RestockDelayFull", "Restock", "VendorBuy", "VendorSell", "OnBuyItems", "OnSellItems",
            "CheckVendorAccess", "GetPriceScalar", "Serialize", "Deserialize")
roles = ("public", "personal", "shoppe", "catalog", "retail", "purchase", "vendor", "listing", "purchasing", "retailer")
columns = ("file line column owner member family catalog kind target item price amount condition detail").split()


def table(path):
    metadata = json.loads(Path(path).read_bytes())
    loc = metadata["vendors"]
    assert re.fullmatch("inv[0-9]+-vendors.tsv.gz", loc["file"])
    raw = gzip.decompress((Path(path).parent / loc["file"]).read_bytes())
    assert hashlib.sha256(raw).hexdigest() == loc["sha256"]
    driver = csv.DictReader(io.StringIO(raw.decode()), delimiter="\t", quoting=csv.QUOTE_NONE)
    assert driver.fieldnames == columns
    data = list(driver)
    assert len(data) == loc["rows"]
    for v in data:
        assert all(v.values()) and set(v.keys()) == set(columns) and v["file"].startswith("Data/Scripts/")
        assert int(v["line"]) > 0 and int(v["column"]) > 0
    return data


def compiled(rows):
    classes, members = {}, defaultdict(lambda: defaultdict(list))
    sites, attaches = defaultdict(list), defaultdict(list)
    used, browsed, catalog_refs = defaultdict(list), defaultdict(list), defaultdict(list)
    unresolved = []
    allocations = dict()
    for v in rows:
        who, member, kind, target = (v[k] for k in ("owner", "member", "kind", "target"))
        if kind == "type" and v["family"] in roles:
            record = v["family"], target, v["detail"]
            assert classes.setdefault(who, record) == record
        if kind == "member":
            members[who][member].append(v)
        if kind.startswith("new/") or kind == "reference":
            sites[target].append(v)
        if kind == "attach":
            attaches[who, member].append(v)
        if kind == "new/catalog":
            used[who, member].append(v)
            catalog_refs[target].append(v)
        if kind in ("retailLine", "purchaseLine"):
            identity = tuple(v[k] for k in ("file", "line", "column"))
            assert identity not in allocations
            allocations[identity] = v
            browsed[v["catalog"]].append(v)
            if v["catalog"] == "-" or v["item"] == "-" or v["price"] == "-" or (
                    kind == "retailLine" and v["amount"] == "-"):
                unresolved.append(v)

    def resolve(who, member):
        chain = set()
        while who in classes:
            assert who not in chain
            chain.add(who)
            if member in members[who]:
                return who
            who = classes[who][1]
        return None

    chained = {r['owner'] for r in rows if r['kind'] == 'call' and r['detail'] == 'InitSBInfo'}
    vendors = {}
    for who, (group, parent, status) in sorted(classes.items()):
        if group != "public":
            continue
        owners = {name: resolve(who, name) for name in dispatch}
        if status == "concrete":
            assert all(owners.values()), (who, owners)
        init = owners["InitSBInfo"]
        built = used[init, "InitSBInfo"]
        insertions = attaches[init, "InitSBInfo"]
        candidates = [v["target"] for v in built]
        assert all(n in classes for n in candidates)
        vendors[who] = dict(status=status, parent=parent, role=group, owners=owners,
                            creationOrTypeSites=len(sites[who]), potential=candidates,
                            attachSites=len(insertions), conditions=sum(v["condition"] != "-" for v in built),
                            reviewComposition=bool(len(insertions) != len(built) or not built or
                                                   init in chained))
    return dict(classes=classes, vendors=vendors, sites=sites, catalogs=catalog_refs, lines=browsed,
                members=members, unresolved=unresolved, allocations=allocations)


def describe(rows, report):
    print("rows", len(rows), Counter(v["kind"] for v in rows))
    print("classes", Counter((f, g) for f, _, g in report["classes"].values()))
    vendors = report["vendors"]
    print("public", len(vendors), "with possible variants", sum(bool(v["conditions"]) for v in vendors.values()),
          "need review", sum(v["reviewComposition"] for v in vendors.values()))
    print("unresolved", Counter((v["kind"], v["catalog"] == "-", v["item"] == "-", v["price"] == "-",
                                 v["amount"] == "-") for v in report["unresolved"]))
    for kind in ("retailLine", "purchaseLine"):
        lines = [v for v in rows if v["kind"] == kind]
        print(kind, len(lines), len({v["catalog"] for v in lines}), "unique direct types",
              len({v["item"] for v in lines}-{"-"}), "conditional", sum(v["condition"] != "-" for v in lines))
    print("override groups", {n: len({v["owners"][n] for v in vendors.values()}) for n in dispatch})


if __name__ == "__main__":
    assert __debug__
    for item in sys.argv[1:]:
        data = table(item)
        facts = compiled(data)
        describe(data, facts)
