"""Charge the inputs of a smelt once, including any individually observed two-piece combinations."""
from fractions import Fraction

from check_cycle import cash, made, row, swing, samples
from stock import ore

tiny = 0x19B7


def extraction(data, actor, grade="Iron"):
    """Follow a single worker through the saved prefix, never across siblings."""
    mineral, refined = grade + "Ore", grade + "Ingot"
    lots, instruments, ingots, raw_sales = {}, {}, {}, {}
    gaps, pairs, unresolved, custody = [], [], [], []

    def balance(index, stamp):
        actual = {k: (int(a[4]), int(a[5])) for k, a in stamp["assets"].items()
                  if a[0] == str(actor) and a[3] == mineral}
        expected = {k: (v["n"], v["art"]) for k, v in lots.items()}
        if actual != expected:
            gaps.append((index, stamp["mark"], "raw "+grade.lower()+" custody", actual, expected))
            # Keep an explicit gap and stop carrying the old charge for a changed or absent lot.
            for k in list(lots):
                if actual.get(k) != expected[k]:
                    del lots[k]
        custody.append((index, stamp["mark"], actual))

    for boot in data["boots"]:
        idx = boot["index"]
        rows = [x.split("\t") for x in boot.get("town", [])]
        if not rows:
            gaps.append((idx, "missing observation"))
            continue
        frames = list(samples(rows)) if any(v[1] == "stamp" for v in rows) else []
        if frames:
            balance(idx, frames[0])
        elif data["args"].get("cycle"):
            gaps.append((idx, "missing asset census"))
        harvest = []
        issued = set()
        offer = None
        smelt = None
        for ordinal, v in enumerate(rows):
            tag, ms = v[1], int(v[0])
            if tag not in ("cash", "made", "swing", "combine", "use") or int(v[2]) != actor:
                continue
            if tag == "cash" and v[3] == "before":
                offer = row(cash, v)
            elif tag == "cash" and v[3] == "after":
                x = row(cash, v)
                if x["kind"] in ("Purchase", "Practice", "Training") and x["uses"] > 0:
                    instruments[x["item"]] = Fraction(x["gold"], x["uses"])
                elif x["kind"] == "Sale" and offer and offer["product"] == mineral:
                    # A deleted item can be '-' after payment. Match the before image and
                    # debit its one original harvest once. Never treat raw sale as a smelt.
                    item = x["item"]
                    raw = lots.pop(item, None)
                    if not (grade == "Iron" and boot.get("outlet") and raw and not smelt and
                            raw["art"] == 0x19B9 and not raw["loss"] and len(raw["charged"]) == 1 and
                            raw["n"] == offer["amount"] == offer["units"] == x["units"] and
                            offer["kind"] == "Sale" and offer["item"] == item and
                            offer["held"] == "True" and x["held"] == "False" and
                            offer["gold"] == x["gold"] > 0 and x["counterparty"] == offer["counterparty"]):
                        gaps.append((idx, ms, "untraced ore sale", item))
                    else:
                        raw_sales[idx, ordinal] = dict(item=item, product=mineral, units=raw["n"],
                                                       charged=raw["charged"], art=raw["art"])
                offer = None
            elif tag == "made":
                x = row(made, v)
                if x["source"] == "Gather":
                    harvest.append(x)
                elif x["source"] == "Smelt" and x["product"] == refined:
                    if smelt is None:
                        gaps.append((idx, ms, "unpaired ingot output", x["item"]))
                    else:
                        smelt["results"].append((ordinal, x))
            elif tag == "swing":
                x = row(swing, v)
                if x["skill"] == "Mining":
                    if x["start"] - x["end"] == 1 and len(harvest) == 1 and x["miss"] == "False":
                        raw = harvest[0]
                        if raw["product"] == mineral:
                            key, tool = raw["item"], x["tool"]
                            assert key not in lots and raw["units"] > 0 and raw["packed"] == "True"
                            lots[key] = dict(n=raw["units"], art=raw["art"], ore=[key], tools=[tool],
                                             wear=instruments.get(tool), loss=0)
                            lots[key]["charged"] = [(idx, ordinal, tool, key)]
                    elif harvest or x["miss"] != "True":
                        gaps.append((idx, ms, "unmatched yield", len(harvest)))
                harvest.clear()
            elif tag == "combine" and v[5] == mineral:
                keep, donor = int(v[3]), int(v[4])
                assert keep != donor and v[6:] == [mineral, str(tiny), str(tiny), "2", "True", "True"]
                a, b = lots.get(keep), lots.pop(donor, None)
                if not a or not b or any(x["n"] != 1 or x["art"] != tiny for x in (a, b)):
                    gaps.append((idx, ms, "untracked combination", keep, donor))
                    lots.pop(keep, None)
                    continue
                # Across restarts an old, consumed donor serial may be issued again.
                assert not set(a["charged"]).intersection(b["charged"])
                a["charged"].extend(b["charged"])
                a.update(n=2, ore=a["ore"]+b["ore"], tools=a["tools"]+b["tools"], loss=a["loss"]+b["loss"],
                         wear=None if a["wear"] is None or b["wear"] is None else a["wear"] + b["wear"])
                pairs.append((idx, ms, keep, donor))
            elif tag == "use" and v[3] == "ore" and v[6] == mineral:
                item, n, art = int(v[5]), int(v[7]), int(v[8])
                if v[4] == "before":
                    assert smelt is None
                    smelt = dict(item=item, size=ore(art, n), results=[])
                    raw = lots.get(item)
                    if not raw or (raw["n"], raw["art"]) != (n, art):
                        if art == tiny and n == 2:
                            possible = sorted(k for k, f in lots.items()
                                              if k != item and f["art"] == tiny and f["n"] == 1)
                            unresolved.append((idx, ms, item, possible))
                        gaps.append((idx, ms, "unobserved ore inputs", item))
                        lots.pop(item, None)
                else:
                    assert smelt and v[4] == "after" and item == smelt["item"]
                    raw = lots.get(item)
                    out = smelt["results"]
                    lost = smelt["size"] - ore(art, n) - 2 * sum(y["units"] for _, y in out)
                    assert lost >= 0
                    if out:
                        if raw and len(out) == 1 and n == 0 and lost == 0:
                            birth, product = out[0]
                            # Serial.NewItem checks live items. A later boot can reuse a consumed serial.
                            key = (idx, birth)
                            assert key not in ingots and product["item"] not in issued and product["packed"] == "True"
                            issued.add(product["item"])
                            ingots[key] = dict(units=product["units"], assembledMs=ms, boot=idx, birth=birth,
                                               charged=raw["charged"], item=product["item"], product=refined,
                                               ore=raw["ore"], tools=raw["tools"], wear=raw["wear"],
                                               lostHalfIngots=raw["loss"])
                        else:
                            gaps.append((idx, ms, "uncertain smelt", item))
                            lots.pop(item, None)
                    elif raw:
                        raw.update(n=n, art=art, loss=raw["loss"] + lost)
                    if not n:
                        lots.pop(item, None)
                    smelt = None
        if harvest or smelt:
            gaps.append((idx, "unfinished gather or smelt"))
        if frames and frames[-1]["mark"] == "end":
            balance(idx, frames[-1])
        elif frames:
            gaps.append((idx, "missing closing observation"))
    return dict(ingots=ingots, combinations=pairs, missingLinks=unresolved, checks=custody, assetCensus=bool(custody),
                remainingOre=lots, rawSales=raw_sales, gaps=gaps)
