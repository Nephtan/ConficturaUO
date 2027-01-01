"""Offline M4-208. Reconcile current native entry points, AI assignments and trade books."""
from collections import Counter
import gzip
import json
import re
import sys

import candidate_image as image
import check_actors as actors
import check_ai_boundaries as ai
import lab
import release_discovery as survey
import release_methods as methods
import vendor_sources as vendors

BUILD = image.RECOVERY
STORE = "Data/Scripts/Mobiles/Base/StoreSalesList.cs"
CANDIDATE = "inv08.json"
SUMMARY = "inv08-review.json"
EVIDENCE = survey.EVIDENCE
SOURCES = [CANDIDATE, "inv08-actors.tsv.gz", "inv08-vendors.tsv.gz", "inv08-sites-delta.tsv.gz",
           methods.NAME]


def subtract(before, after, ignored=("line", "column")):
    def project(rows):
        return Counter(tuple((k,v) for k,v in r.items() if k not in ignored) for r in rows)
    left, right = project(before), project(after)
    return [[dict(r) for r in delta.elements()] for delta in (left-right, right-left)]


def ai_review(meta, rows):
    old, earlier = actors.read(EVIDENCE/"inv06.json")
    survey.same_driver(meta, old, "actorDriver", "AISurvey.cs")
    profiles = actors.analyze(meta, rows, source_check=True)
    previous = actors.analyze(old, earlier)
    before = ai.classify(previous, earlier)
    assert gzip.decompress(actors.encode(before)) == gzip.decompress((EVIDENCE/"inv06-decisions.tsv.gz").read_bytes())
    after = ai.classify(profiles, rows, recovery=True)
    decisions = lambda cases: {r["owner"]: r["choice"] for r in cases if r["scope"]=="type"}
    assert decisions(before) == decisions(after)
    removed, added = subtract(earlier, rows)
    assert (len(earlier), len(rows), len(removed), len(added)) == (7055,7054,6,5)
    left, right = subtract(previous, profiles, ("sites",))
    assert len(left) == len(right) == 1 and left[0]["owner"].endswith(".CharacterClone")
    assert right[0] == dict(left[0], flags=left[0]["flags"]+",live-shell-site")
    assert all(r["owner"].endswith((".CharacterClone",".OmniAI")) for delta in
               subtract(before, after, ("location",)) for r in delta)
    kept = sorted(k for k,v in decisions(after).items() if v == "existing-only")
    assert set(kept) == set(actors.active)
    return (dict(classes=len(profiles), choices=Counter(decisions(after).values()), current=kept,
                 boundaryRows=len(after), removed=removed, added=added),
            {"inv08-families.tsv.gz":actors.encode(profiles), "inv08-decisions.tsv.gz":actors.encode(after)})


def common_stock(rows, source):
    # Bind with both catalog and type. Pickaxe and hammer prices depend on the shop.
    pattern = (r"internal static readonly CommonStock (\w+)\s*=\s*new CommonStock\(typeof\((\w+)\), "
               r"typeof\((\w+)\), ([\w.]+), (0x[\dA-Fa-f]+), ([\w.]+)\);")
    lines = re.findall(pattern, source)
    assert len(lines) == source.count("new CommonStock(") == 16
    prices = dict(re.findall(r"internal const int (IronPrice|IronBid|Sewing|Fletching) = (\d+);", source))
    assert prices == dict(IronPrice="5", IronBid="2", Sewing="9", Fletching="11")
    def value(s):
        return int(prices[s.split(".")[1]] if "." in s else s)
    result = []
    for key, catalog, item, retail, art, bid in lines:
        matches = [r for r in rows if r["catalog"]=="Server.Mobiles."+catalog and r["item"]=="Server.Items."+item]
        def count(kind, price):
            items = [r for r in matches if r["kind"]==kind]
            assert items and all(int(r["price"]) == value(price) for r in items)
            return len(items)
        supply = count("retailLine", retail)
        purchase = count("purchaseLine", bid)
        assert supply == source.count("CommonStock."+key+".Stock(") + source.count("CommonStock."+key+".Optional(")
        assert purchase == source.count("CommonStock."+key+".Offer(")
        result.append(dict(catalog=catalog, type=item, price=value(retail), bid=value(bid),
                           priorRetail=supply, priorBid=purchase, factory=key))
    assert sum(r["priorRetail"]+r["priorBid"] for r in result)==34
    assert len({(r["catalog"],r["type"]) for r in result})==len(result)
    return result


def vendor_review(meta, path):
    old_path = EVIDENCE/"inv04.json"
    old = json.loads(old_path.read_bytes())
    survey.same_driver(meta, old, "vendorDriver", "VendorSurvey.cs")
    before, after = vendors.table(old_path), vendors.table(path)
    old_info, info = vendors.compiled(before), vendors.compiled(after)
    assert len(info["classes"]) == 537 and info["classes"] == old_info["classes"]
    shops = info["vendors"]
    assert set(shops) == set(old_info["vendors"]) and len(shops) == 143
    references = {}
    for who, row in shops.items():
        prev = old_info["vendors"][who]
        assert row == dict(prev, creationOrTypeSites=row["creationOrTypeSites"])
        if row != prev:
            references[who] = [prev["creationOrTypeSites"],row["creationOrTypeSites"]]
    assert len(references)==10
    special = sorted(name for name,s in shops.items() if s["reviewComposition"] and s["status"]=="concrete")
    assert len(special)==8 and sum(s["reviewComposition"] for s in shops.values())==15
    removed, added = subtract(before, after)
    assert (len(before),len(after),len(removed),len(added)) == (23524,23612,4995,5083)
    changed = sorted({row["file"] for row in removed+added})
    delta = image.source.git("diff","--name-only","-z",old["source"],BUILD.commit,"--","Data").decode().split("\0")
    assert len(changed) == 35 and set(changed).issubset(delta)
    def alias(row):
        if row["file"] == STORE and row["kind"]=="call" and row["target"]=="Server.Utility":
            return dict(row,target="Server.Mobiles.StockRoll")
        return row
    minus, plus = subtract([alias(row) for row in before], after)
    assert len(removed)-len(minus) == len(added)-len(plus) == 4904
    merchandise = lambda rows:[r for r in rows if r["kind"] in ("retailLine","purchaseLine")]
    gone, new = merchandise(minus), merchandise(plus)
    assert len(gone)==42 and len(new)==13
    # The large RSIngotsMain row stays direct. Only its smaller alternate moves into CommonStock.
    def fixed_row(r):
        name = r["item"].split(".")[-1]
        return (name in ("FletcherTools","StandardTailoringStudyBook","SewingKit","Scissors")
                or (name=="IronIngot" and r["amount"]=="Utility.Random(160,950)"))
    fixed = [r for r in gone if fixed_row(r)]
    stock = common_stock([r for r in gone if not fixed_row(r)],
                         image.source.git("show",BUILD.commit+":"+STORE).decode("utf-8-sig"))
    direct = [r for r in new if r["catalog"]!="-"]
    assert len(direct)==len(fixed)==8
    def key(r):
        return r["catalog"].split(".")[-1],r["item"].split(".")[-1]
    assert Counter(map(key,direct)) == Counter(map(key,fixed))
    assert all(r["kind"]=="retailLine" for r in fixed+direct)
    pairs = sorted((key(r), r["price"], next(s["price"] for s in direct if key(s)==key(r))) for r in fixed)
    assert Counter((r[1],r[2]) for r in pairs) == {("7500","7500"):1, ("11","11"):1, ("5","IronPrice"):1,
                                                    ("3","SupplyPrices.Sewing"):4, ("2","SupplyPrices.Fletching"):1}
    unresolved = info["unresolved"]
    assert len(unresolved) == 13
    old_dynamic = old_info["unresolved"]
    lost, extra = subtract(old_dynamic, unresolved)
    assert not lost and Counter(r["member"] for r in extra) == {
        "Read":1, "OptionalStock":1, "Stock":1, "Offer":1, ".ctor":1}
    assert subtract(extra, [r for r in new if r["catalog"]=="-"]) == [[],[]]
    return dict(types=len(info["classes"]), allPublic=len(shops), concreteExceptions=special,
                creationOrTypeChanges=references, sitesBefore=len(before), sitesAfter=len(after),
                removed=len(removed), added=len(added), changedFiles=changed, stockRollMatches=4904,
                factories=stock, directRetail=pairs, dynamic=unresolved,
                lines=Counter(r["kind"] for r in merchandise(after)))


def review(folder):
    path = folder/CANDIDATE
    meta, rows = actors.read(path)
    record = json.loads(BUILD.record.read_bytes())
    assert meta["source"] == record["commit"] == BUILD.commit and meta["data"] == record["data"] == BUILD.tree
    assert meta["package"] == record["zip"] == BUILD.archive and meta["exe"] == record["exe"] == image.SHA
    assert lab.git("rev-parse", BUILD.commit+":Data") == lab.git("rev-parse","HEAD:Data") == BUILD.tree
    assert not lab.git("status","--porcelain","--","Data")
    assert image.digest(path.read_bytes().replace(b"\r\n", b"\n")) == (
        "28ab26305a4f8fe8a84cc7a6feff15d361b1d6aa972dca818126b7f78a1cf772")
    assert meta["truth"] == dict(duplicates=0, missing=[], project=6770, runtime=6770, unlisted=[])
    assert meta["files"] == meta["representedFiles"] == dict(core=120, script=6770, upstream=45)
    for name in ("inv04.json","inv06.json","inv07.json"):
        prior = json.loads((EVIDENCE/name).read_bytes())
        assert meta["reference"] == prior["reference"] and meta["referenceJoin"] == prior["referenceJoin"]
    assert meta["referenceJoin"]["original"] == meta["referenceJoin"]["rebuilt"] == 4064
    assert meta["referenceJoin"]["missing"] == meta["referenceJoin"]["added"] == 0
    delta = gzip.decompress((folder/"inv08-sites-delta.tsv.gz").read_bytes())
    assert image.digest(delta) == "966c9a933f9f104dedc21a967e561caaecf4cfb872909007882d225bdcff7e36"
    assert delta.startswith(survey.HEADER.encode())
    changes = Counter(row.split("\t")[0] for row in delta.decode().splitlines()[1:])
    assert changes == dict(added=486,removed=74)
    details = methods.summary(gzip.decompress((folder/methods.NAME).read_bytes()))
    assert len(details["relativeToEarlier"]) == 19 and details["different"] == 147
    coverage, derived = ai_review(meta, rows)
    commerce = vendor_review(meta, path)
    report = dict(source=meta["source"], data=meta["data"], package=meta["package"],
                  native=dict(before=46288,after=46288+changes["added"]-changes["removed"], **changes),
                  methods=details, ai=coverage, vendors=commerce, files={})
    for name, raw in {**{n:(folder/n).read_bytes() for n in SOURCES}, **derived}.items():
        payload = gzip.decompress(raw) if name.endswith(".gz") else raw.replace(b"\r\n", b"\n")
        report["files"][name] = image.digest(payload)
    return image.encoded(report), derived


def main():
    assert __debug__ and sys.argv[1:] in ([],["--emit"])
    folder = lab.scratch if sys.argv[1:] else EVIDENCE
    result, derived = review(folder)
    if folder == lab.scratch:
        for name in [*derived, SUMMARY]:
            assert not (folder/name).exists()
        for name, raw in {**derived, SUMMARY:result}.items():
            with (folder/name).open("xb") as out:
                out.write(raw)
    assert (folder/SUMMARY).read_bytes().replace(b"\r\n", b"\n") == result
    for name, raw in derived.items():
        assert gzip.decompress((folder/name).read_bytes()) == gzip.decompress(raw)
    print("M4-208 verified", image.digest(result))


if __name__ == "__main__":
    main()
