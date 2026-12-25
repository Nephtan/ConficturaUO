"""Observe existing catalog fields only. The public stock ledger and buyback roster have different keys."""
from collections import Counter
from dataclasses import dataclass, field
import hashlib
import re
import sys
from check_scale import read

kind = "public personal shoppe catalog retail purchase vendor listing purchasing retailer".split()
width = dict(start=6, type=3, count=3, shop=14, **{"class": 5, "list": 7}, retail=15, bid=5, absent=5, end=5)
token = re.compile(r"[A-Za-z_][A-Za-z_0-9.+\x60]{0,240}")
number = re.compile(r"-?[0-9]{1,20}")
key = re.compile(r"[a-zA-Z0-9+/]{43}=(?:\.[1-9][0-9]*)?")


def keep(value, reason):
    if not value:
        raise ValueError("Vendor census " + reason)


def fields(line):
    r = line.split("\t")
    k = r[0]
    keep(width.get(k) == len(r), "arity")
    for i in range(1, len(r)):
        text = r[i]
        if k == "type" and i == 2:
            keep(token.fullmatch(text), "type")
        elif i == 2 and k in ("class", "start"):
            keep(text in (kind if k == "class" else ("end", "started")), "role")
        elif k in ("absent", "retail") and i == len(r)-1:
            keep(key.fullmatch(text), "key")
        else:
            keep(number.fullmatch(text), "numeric")
            r[i] = int(text)
    return r


@dataclass
class Shop:
    name: str
    facet: int
    ticks: int
    clock: int
    lists: int
    sale: int
    buy: int
    carried: int
    limit: int
    active: int
    seller: int
    buyer: int
    catalogs: list = field(default_factory=list)
    asks: dict = field(default_factory=dict)
    bids: dict = field(default_factory=dict)
    absent: dict = field(default_factory=dict)

    def validate(self):
        keep(self.limit in (250, 500) and all(x in (0, 1) for x in (self.active, self.seller, self.buyer)), "roles")
        keep(self.lists == self.buy == len(self.catalogs), "list count")
        keep(self.sale == len(self.asks) and self.carried == len(self.absent), "shelf count")
        keep(self.asks.keys().isdisjoint(self.absent.keys()), "duplicate saved quantity")
        a = Counter(v[0] for v in self.asks.values())
        b = Counter(k[0] for k in self.bids)
        for i, (_, retail, _, purchase) in enumerate(self.catalogs):
            keep(retail == a[i] and purchase >= -1 and max(0, purchase) == b[i], "line count")


def parse(lines, index, phase=None):
    if phase is None:
        keep(index in (0, 1), "inventory index")
        phase = "end" if index == 0 else "started"
    names, classes, counts, shops = {0: None}, {}, {}, {}
    current = None
    for no, line in enumerate(lines, 1):
        v = fields(line)
        tag, who = v[0:2]
        if tag == "start":
            keep(no == 1 and who == index and v[2] == phase, "cut")
            opened = v[3:]
        elif tag == "type":
            keep(who == len(names), "type index")
            names[who] = v[2]
        elif tag == "class":
            name = names[who]
            keep(name and name not in classes and v[4] in (0, 1), "duplicate class")
            classes[name] = v[2], names[v[3]], v[4]
        elif tag == "count":
            name = names[who]
            keep(name and name not in counts and v[2] > 0, "instance count")
            counts[name] = v[2]
        elif tag == "shop":
            keep(who not in shops and who > 0 and classes[names[v[2]]][0] in ("public", "vendor"), "merchant")
            current = who
            shops[who] = shop = Shop(names[v[2]], *v[3:])
            keep(0 <= shop.ticks <= 3155378975999999999 and shop.clock in (0, 1, 2), "clock")
        elif tag == "end":
            keep(who == no == len(lines) and v[2] == len(names)-1 and v[3] >= 0 and v[4] > 0, "footer")
            ms = 1000*v[3]/v[4]
        else:
            keep(current is not None and who == current, "misplaced line")
            if tag == "list":
                keep(v[2] == len(shop.catalogs), "list ordinal")
                shop.catalogs.append((names[v[3]], v[4], names[v[5]], v[6]))
            elif tag == "retail":
                keep(v[2] == len(shop.catalogs)-1 and v[3] == len(shop.asks) and v[14] not in shop.asks, "retail")
                keep(v[10] >= 0 and v[11] >= 0 and 0 <= v[12] <= v[13], "stock range")
                shop.asks[v[14]] = (v[2], names[v[4]], names[v[5]], *v[6:14])
            elif tag == "bid":
                k = v[2], names[v[3]]
                keep(v[2] == len(shop.catalogs)-1 and k not in shop.bids, "bid")
                shop.bids[k] = v[4]
            else:
                keep(tag == "absent" and v[4] not in shop.absent and
                     ((v[2] == -1 and v[3] > 0) or 0 <= v[3] <= v[2]), "carryover")
                shop.absent[v[4]] = (v[3], v[2])
    keep(lines and lines[0].startswith("start\t") and lines[-1].startswith("end\t") and shops, "truncated")
    keep(len(set(names.values())) == len(names), "duplicate types")
    for shop in shops.values():
        shop.validate()
    keep(Counter(s.name for s in shops.values()) ==
         Counter({name: n for name, n in counts.items() if classes[name][0] == "public"}), "instance coverage")
    return dict(classes=classes, counts=counts, shops=shops, opened=opened, ms=ms)


def collect(boot, file, phase=None):
    keep(0 < file.stat().st_size < 128*1024*1024, "file size")
    lines = file.read_text("utf-8-sig").splitlines()
    keep(0 < len(lines) <= 1000000, "lines")
    parse(lines, boot["index"], phase)
    boot["vendors"] = lines
    boot["catalogHash"] = hashlib.sha256(("\n".join(lines)+"\n").encode()).hexdigest()


def offers(s):
    return Counter((s.catalogs[i][0], product, base) for (i, product), base in s.bids.items())


def changes(a, b):
    before, after = a["shops"], b["shops"]
    events = Counter()
    for serial in before.keys() | after.keys():
        if serial not in before or serial not in after:
            events["added" if serial in after else "missing"] += 1
            continue
        l, r = before[serial], after[serial]
        if l.name != r.name:
            events["replaced"] += 1
            continue
        events["sameType"] += 1
        events["differentClock"] += l.ticks != r.ticks
        events["differentKind"] += l.clock != r.clock
        events["differentMap"] += l.facet != r.facet
        events["differentRoles"] += (l.active, l.seller, l.buyer) != (r.active, r.seller, r.buyer)
        events["differentPurchasing"] += offers(l) != offers(r)
        events["differentActiveRetail"] += l.asks.keys() != r.asks.keys()
        events["differentRetailOrder"] += list(l.asks) != list(r.asks)
        events["differentPurchasingOrder"] += list(l.bids.items()) != list(r.bids.items())
        events["differentCatalogs"] += [c[0] for c in l.catalogs] != [c[0] for c in r.catalogs]
        events["leftActive"] += len(l.asks.keys()-r.asks.keys())
        events["enteredActive"] += len(r.asks.keys()-l.asks.keys())
        prior = l.absent | {k: v[-2:] for k, v in l.asks.items()}
        loaded = r.absent | {k: v[-2:] for k, v in r.asks.items()}
        for k, value in prior.items():
            if k not in loaded:
                events["unmatched"] += 1
            elif value[1] == -1 and k in r.asks:
                events["deficitApplied"] += 1
                keep(loaded[k][1]-loaded[k][0] == value[0], "deficit")
            elif loaded[k] != value:
                events["quantityDifference"] += 1
        events["newKeys"] += len(loaded.keys()-prior.keys())
        events["newQuantities"] += sum(loaded[k][0] for k in loaded.keys()-prior.keys() if k in r.asks)
        for k in l.asks.keys() & r.asks.keys():
            events["differentBase"] += l.asks[k][5] != r.asks[k][5]
            events["differentScalar"] += l.asks[k][6] != r.asks[k][6]
    return events


def check(data):
    a = data["args"]
    keep(data["success"] and a["probe"] == "VendorCensus" and a["slots"] and not a["people"] and
         a["world"] == "frozen" and a["cold"] and not data["edits"] and a["arch"] == "x86" and
         a["cpu"] == "dual" and a["seconds"] == 8 and a["periods"] == 1, "bounds")
    keep([b["save"] for b in data["boots"]] == [True, False], "bad save")
    cuts = []
    for boot in data["boots"]:
        lines = boot["vendors"]
        keep(hashlib.sha256(("\n".join(lines)+"\n").encode()).hexdigest() == boot["catalogHash"], "hash")
        rec = parse(lines, boot["index"])
        keep(boot["rows"] and all(not any(r[k] for k in ("clients", "carry", "residents", "bodies"))
                                  for r in boot["rows"]), "activity")
        cuts.append(rec)
    keep(cuts[0]["classes"] == cuts[1]["classes"], "runtime population")
    return cuts


if __name__ == "__main__":
    for path in sys.argv[1:]:
        cuts = check(read(path))
        for cut in cuts:
            shops = list(cut["shops"].values())
            print("observer ms", round(cut["ms"], 3), "vendors", len(shops),
                  "vendor types", len(set(s.name for s in shops)),
                  "lists, retail, bid, absent", *(sum(len(getattr(s, field)) for s in shops)
                  for field in ("catalogs", "asks", "bids", "absent")))
            print("classes", Counter(v[0] for v in cut["classes"].values()))
        print("cold difference", changes(*cuts))
