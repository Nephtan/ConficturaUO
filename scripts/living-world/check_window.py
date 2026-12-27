"""Separate an actual batch veto from an offer merely seen while the pack contained ingots."""
from collections import Counter
import json
import math
import struct
import sys

from check_cycle import read, work_blocks
from check_town import row
from check_offers import batch, contact, examine
from check_work_pair import audit_path
from work_pair import paths


def orders(boot, enhanced):
    active, calls, other, refresh, unknown = {}, [], [], [], []
    first = boot.get("work_first", False)
    if first:
        import work_first_town
        assert work_first_town.observed(boot, not boot.get("forced"))
    # Receipt formats before the second witness recorded quotes only for one held unit.
    covered = boot.get("termsHeld", 1)
    assert "termsHeld" not in boot or (covered == 2 and "paid_unit" in boot)
    if covered == 2:
        from iron_inputs import observed
        assert observed(boot, not boot.get("forced"))
    prior = None
    for line in boot.get("town", []):
        v = line.split("\t")
        ms, tag = int(v[0]), v[1]
        if tag == "terms-mode":
            assert covered == 2
        item, prior = prior, None
        if tag == "batchstep" and v[3] == "settlement":
            assert enhanced and len(v) == 8
            if item:
                assert [str(item[k]) for k in ("buyer", "product", "units", "gold")] == [v[2], *v[4:7]]
                assert (item["decision"]["preferred"] == "True") == (v[7] == "1")
                item["caller"] = "settlement"
            else:
                assert v[7] == "0"  # early SupplyOrder denial
            continue
        if tag == "contact" and v[6] in ("order", "noorder"):
            result = row(contact, v)
            if item:
                assert all(result[k] == item[k] for k in ("buyer", "owner", "opened", "product", "units", "gold"))
                assert (result["stage"] == "order") == (item["decision"]["preferred"] == "True")
                item["caller"] = "valuation"
            else:
                assert result["stage"] == "noorder"  # early SupplyOrder denial
            continue
        if tag == "refresh":
            assert enhanced
            _, _, actor, shop, kind, earlier, later = v
            before, after = int(earlier), int(later)
            assert 0 < before <= after
            refresh.append(dict(ms=ms, actor=int(actor), shop=int(shop), kind=kind,
                                before=before, after=after, changed=after != before))
        if tag == "contact" and v[6] == "compare":
            item = row(contact, v)
            actor = item["buyer"]
            assert actor not in active
            elapsed = item["clock"] - item["opened"]
            active[actor] = dict(**item, protected=elapsed < 60*10**7,
                                 inWindow=60*10**7 <= elapsed < 300*10**7, steps=[])
        if tag == "batchstep":
            phases = ("begin", "basic", "unmixed", "valued") if boot.get("remnant") else ("begin", "basic", "unmixed")
            assert enhanced and len(v) == 8 and v[3] in phases
            actor, step, product, units, gold, value = int(v[2]), v[3], v[4], *map(int, v[5:])
            if actor not in active:
                # Other ForParcel/BestBatch callers are not a street price comparison.
                assert step != "begin"
                other.append((ms, actor, step, product, units, gold, value))
                continue
            item = active[actor]
            assert (product, units, gold) == (item["product"], item["units"], item["gold"])
            assert len(item["steps"]) < len(phases) and step == phases[len(item["steps"])]
            if step == "valued":
                assert product == "IronIngot" and item["steps"][-1][1] > 0 and value > 0
            item["steps"].append((step, value))
        if tag == "batchterms":
            assert enhanced and "paid_unit" in boot and boot["remnant"] and len(v) == 12
            actor, available, cost = map(int, v[2:5])
            product = v[5]
            used, shop, bid, bits, replacement, uses = map(int, v[6:])
            chance, = struct.unpack(">d", struct.pack(">q", bits))
            assert math.isfinite(chance) and chance > 0 and 1 < used <= available + (9 if first else 0)
            if product == "WoodenKiteShield":
                assert used == 8  # The explicit losing-bid witness in DefBlacksmithy.
            assert min(cost, replacement, uses) > 0 and 0 <= bid <= 60000 and (bid > 0) == (shop > 0)
            if actor not in active:
                # Vendor or other non-street consideration, kept only in the raw ledger.
                continue
            item = active[actor]
            gates = dict(item["steps"])
            assert (item["product"], item["units"], item["gold"]) == ("IronIngot", available, cost)
            held = gates["unmixed"]
            assert 1 <= held <= (9 if first else covered) and held < used
            assert gates["valued"] > 0 and gates["valued"] % held == 0 and used <= available + (held if first else 0)
            draw = max(0, used-available) if first else held
            gain = min(chance, 1.0) * bid - cost - draw * (gates["valued"] // held) - replacement/uses
            item.setdefault("terms", []).append(dict(ms=ms, recipe=product, units=used, shop=shop, bid=bid,
                                                     chance=chance, replacement=replacement, uses=uses, gain=gain))
        if tag == "batch":
            end = row(batch, v)
            item = active.pop(end["buyer"])
            assert all(end[k] == item[k] for k in ("product", "units", "gold"))
            assert end["ms"] >= item["ms"]
            item["decision"] = end
            # Older settlement comparisons have no caller marker. A comparison never proves payment.
            item["caller"] = None
            prior = item
            if enhanced:
                values = dict(item["steps"])
                assert len(values) >= 2 and values["begin"] == end["buyers"]
                if values["basic"] < 0 or (values["basic"] == 0 and not first):
                    result = "noOrder" if values["basic"] == -1 else "noShortage"
                    assert len(values) == 2
                elif len(values) == 2:
                    result = "earlyGuard"
                elif "valued" in values and end["recipe"] == "-":
                    result = "noPlanAfterOwnStock"
                elif values["unmixed"] > 0 and "valued" not in values:
                    result = "alreadyHeld"
                elif end["recipe"] == "-":
                    result = "noPlanAfterEmpty"
                else:
                    result = "chosen" if end["preferred"] == "True" else "competingShelf"
                if result not in ("chosen", "competingShelf"):
                    assert end["recipe"] == "-" and end["preferred"] == "False"
                elif "paid_unit" in boot and "valued" in values and 1 <= values["unmixed"] <= (9 if first else covered):
                    # Qualified bids can still fail Plan. Only score the actual recipe.
                    assert any(t["recipe"] == end["recipe"] and t["gain"] > 0 for t in item.get("terms", []))
            else:
                assert not item["steps"]
                result = ("unknownVeto" if end["recipe"] == "-" else
                          "chosen" if end["preferred"] == "True" else "competingShelf")
            item["result"] = result
            calls.append(item)
    unknown.extend(active.values())
    if enhanced:
        unknown.extend(x for x in calls if not x["caller"])
    if not boot.get("forced"):
        assert not unknown, "Unpaired street calls"
    return dict(boot=boot["index"], calls=calls, otherSteps=other, unknown=unknown,
                counts=Counter(x["result"] for x in calls),
                windowCounts=Counter(x["result"] for x in calls if x["inWindow"]),
                refreshes=refresh, changedClock=[x for x in refresh if x["changed"]])


def inspect(data):
    if "workPair" in data:
        # Repeated openings after restoration do not follow the other sibling in time.
        return dict(common=data["args"]["common"], arms={k: inspect(v) for k, v in paths(data)})
    enhanced = bool(data.get("continuity"))
    boots = [orders(b, enhanced) for b in data["boots"]]
    result = dict(boots=boots, ended=data["success"], stop=data.get("stop"), lifecycle=list(examine(data)))
    if enhanced:
        assert data["args"]["periods"] * data["args"]["seconds"] == 960
        from market_window import manual_cut
        result["exposure"] = ("cumulative cold segments" if data["args"]["periods"] > 1 else
                              "historical single process without configured save proof")
        assert data["args"]["periods"] > 1 or "configuration" not in data, "Unsupported configured Town span"
        if data["success"]:
            assert all(manual_cut(b) for b in data["boots"]), "Unreconciled Town save or rotation"
            blocks = work_blocks(data)
            assert len(boots) == data["args"]["periods"] * blocks + 2
            result["windows"] = blocks
            result["audit"] = audit_path(data)
    return result


if __name__ == "__main__":
    passed = True
    for path in sys.argv[1:]:
        receipt = read(path)
        result = inspect(receipt)
        print(json.dumps(result, indent=2, default=str))
        passed &= receipt["success"] and not result.get("audit", {}).get("gaps")
    sys.exit(0 if passed else 1)
