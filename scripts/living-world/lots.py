"""Count every observed craft output, including unsold, and follow cold custody and counter calls by serial."""
from collections import Counter
import json
import sys

from check_scale import read
from check_town import row, bill
from check_chain import made, cash, leg
from check_cycle import samples

quote = "ms tag id shop vendor item product units amount gate".split()


def retired(boots, prior, actor, item):
    """A cold serial can name a new object. Prove full disposal and absence on both sides of each cut."""
    sale = prior["sale"]
    if not sale or not sale["saved"] or sale["units"] != prior["creation"]["units"]:
        return False
    path = [b for b in boots if b["index"] >= sale["boot"]]
    if len(path) < 2 or path[0]["index"] != sale["boot"]:
        return False
    previous = None
    before = after = None
    for i, b in enumerate(path):
        if b["index"] != sale["boot"] + i:
            return False
        events = [s.split("\t") for s in b.get("town", [])]
        frames = list(samples(events))
        if not frames or frames[0]["mark"] != "opening":
            return False
        if previous is None:
            for v in events:
                if v[1] != "cash" or int(v[2]) != actor or int(v[6]) != item:
                    continue
                x = row(cash, v)
                if x["phase"] == "before":
                    before = x
                if x["phase"] == "after" and x["ms"] == sale["ms"]:
                    after = x
                    break
            if not (before and after and leg(before) == leg(after) and
                    before["product"] == prior["creation"]["product"] and
                    before["held"] == "True" and before["amount"] == sale["units"] and
                    after["held"] == "False" and after["amount"] == 0 and
                    after["pack"] + after["bank"] - before["pack"] - before["bank"] == sale["gold"] > 0):
                return False
            if not any(leg(row(bill, v)) == leg(after) for v in events if v[1] == "bill" and v[5] == "Settled"):
                return False
        else:
            if item in frames[0]["assets"] or item in frames[0]["lots"]:
                return False
            if b.get("pair") and b["pair"]["sequence"] != previous + 1:
                return False
            if b is path[-1]:
                return True
        previous = b.get("pair", {}).get("sequence")
        if not previous or frames[-1]["mark"] != "end" or item in frames[-1]["assets"] or item in frames[-1]["lots"]:
            return False
    return False


def deliveries(data):
    assert data["args"]["cycle"]
    catalog, outputs, gaps, reuse = {}, [], [], []
    for index, b in enumerate(data["boots"]):
        boot = b["index"]
        rows = [x.split("\t") for x in b.get("town", [])]
        for v in rows:
            ms, tag = int(v[0]), v[1]
            if tag == "made":
                r = row(made, v)
                key = (r["id"], r["item"])
                if key in catalog:
                    origin = catalog[key]
                    if not retired(data["boots"][:index+1], origin, *key):
                        gaps.append((boot, ms, "unproved serial reuse", key))
                        continue
                    reuse.append((key, origin["boot"], origin["creation"]["product"], boot, ms, r["product"]))
                    del catalog[key]
                if r["source"] not in ("Craft", "Sample"):
                    continue
                catalog[key] = dict(creation=r, boot=boot, custody=[], routes=[], quotes=[], bank=[], sale=None)
                outputs.append(catalog[key])
            elif tag == "asset":
                key = int(v[2]), int(v[4])
                if key in catalog:
                    current = catalog[key]
                    r = current["creation"]
                    if (v[5], int(v[6]), int(v[7])) != (r["product"], r["units"], r["art"]):
                        gaps.append((boot, ms, "changed stack or appearance", key))
                    path = current["custody"]
                    if not path or path[-1][0] != boot or path[-1][3] != v[3]:
                        path.append([boot, ms, ms, v[3]])
                    else:
                        path[-1][2] = ms
            elif tag in ("reason", "route") and v[3] in ("bound", "arrived", "no-route", "interrupted"):
                for (who, item), r in catalog.items():
                    if who == int(v[2]) and not r["sale"]:
                        r["routes"].append((boot, ms, v[3], v[4]))
            elif tag == "bid":
                x = row(quote, v)
                key = x["id"], x["item"]
                if key in catalog:
                    catalog[key]["quotes"].append((boot, ms, x["shop"], x["amount"], x["gate"]))
            elif tag == "custody":
                key = int(v[2]), int(v[4])
                if key in catalog:
                    catalog[key]["bank"].append((boot, ms, *v[3:]))
            elif tag == "cash" and v[3] == "after" and v[4] in ("Recovery", "Sale"):
                x = row(cash, v)
                key = x["id"], x["item"]
                if key not in catalog:
                    continue
                current = catalog[key]
                if current["sale"]:
                    gaps.append((boot, ms, "additional sale", key))
                current["sale"] = dict(boot=boot, ms=ms, shop=x["counterparty"], units=x["units"],
                                       kind=x["kind"], gold=x["gold"], saved=bool(b.get("pair")))
    totals = Counter()
    for r in outputs:
        stored = any(x[3] == "bank" for x in r["custody"])
        totals[("stored" if stored else "noBankSample") + "/" + (r["sale"]["kind"] if r["sale"] else "open")] += 1
        r["stored"] = stored
        r["zero"] = sum(x[3] == 0 for x in r["quotes"])
        r["positive"] = [x for x in r["quotes"] if x[3] > 0]
        del r["quotes"]
    return dict(totals=totals, outputs=outputs, reuse=reuse, gaps=gaps)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(deliveries(read(name)), indent=2))
