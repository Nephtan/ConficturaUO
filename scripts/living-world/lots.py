"""Count every observed craft output, including unsold, and follow cold custody and counter calls by serial."""
from collections import Counter
import json
import sys

from check_scale import read
from check_town import row
from check_chain import made, cash

quote = "ms tag id shop vendor item product units amount gate".split()


def deliveries(data):
    assert data["args"]["cycle"]
    catalog, gaps = {}, []
    for b in data["boots"]:
        boot = b["index"]
        rows = [x.split("\t") for x in b.get("town", [])]
        for v in rows:
            ms, tag = int(v[0]), v[1]
            if tag == "made" and v[7] in ("Craft", "Sample"):
                r = row(made, v)
                key = (r["id"], r["item"])
                assert key not in catalog
                catalog[key] = dict(creation=r, boot=boot, custody=[], routes=[], quotes=[], bank=[], sale=None)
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
    for r in catalog.values():
        stored = any(x[3] == "bank" for x in r["custody"])
        totals[("stored" if stored else "noBankSample") + "/" + (r["sale"]["kind"] if r["sale"] else "open")] += 1
        r["stored"] = stored
        r["zero"] = sum(x[3] == 0 for x in r["quotes"])
        r["positive"] = [x for x in r["quotes"] if x[3] > 0]
        del r["quotes"]
    return dict(totals=totals, outputs=list(catalog.values()), gaps=gaps)


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(deliveries(read(name)), indent=2))
