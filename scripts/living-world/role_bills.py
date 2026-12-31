"""Reconcile one commerce snapshot at a time, including the native two-hour detail fold."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
import sys

import check_save_town
import crowd
import launch_routes
import route_service

KINDS = {"Grant", "Purchase", "Sale", "Listing", "Deed", "Practice", "Deposit", "Withdrawal", "Meal",
         "Spoils", "Expedition", "Training", "Recovery"}


def snapshot(lines, roster):
    # Operates on a previously verified save_bills export for one fresh town roster.
    # No removals, supplemental grants or pre-existing transactions are expected in these runs.
    counts, gold, tax = Counter(), Counter(), Counter()
    detail, by_actor, grants = Counter(), defaultdict(Counter), set()
    history = Counter()
    signatures = set()
    for line in lines:
        fields = line.split("\t")
        if fields[0] != "bill":
            continue
        tag, who, kind, status, units, value, fee, pin = fields
        serial, units, value, fee = map(int, (who, units, value, fee))
        assert kind in KINDS and units > 0 and value > 0 and 0 <= fee <= value
        assert not fee or kind == "Listing"
        assert pin not in signatures
        signatures.add(pin)
        if serial == 0:
            # TradeBook.Fold increments Quantity once per row. This is not a stack size.
            assert status == "Total" and kind != "Grant"
            history[kind] += units
            counts[kind] += units
        else:
            assert status == "Settled" and serial in roster
            if kind == "Grant":
                assert serial not in grants and (units, value) == (1, 1000)
                grants.add(serial)
            else:
                assert serial in grants
                by_actor[serial][kind] += 1
                by_actor[serial][kind+"Gold"] += value
                detail[serial] += 1
            counts[kind] += 1
        gold[kind] += value
        tax[kind] += fee
    assert grants == set(roster) and counts["Grant"] == len(grants)
    assert max(detail.values(), default=0) <= 64 and sum(detail.values()) <= 8192
    roles = defaultdict(Counter)
    for serial, row in roster.items():
        total = roles[row["role"]]
        total["members"] += 1
        total["at64"] += detail[serial] == 64
        total["withoutDetail"] += detail[serial] == 0
        total["sellers"] += by_actor[serial]["Sale"] > 0
        total["listingBuyers"] += by_actor[serial]["Listing"] > 0
        total.update(by_actor[serial])
    for k, v in counts.items():
        if k != "Grant":
            assert v == history[k] + sum(row[k] for row in roles.values())
    return dict(receipts=dict(counts), gold=dict(gold), tax=dict(+tax), folded=dict(history),
                detail=sum(detail.values()), atLimit=sum(v == 64 for v in detail.values()),
                peakDetail=max(detail.values(), default=0),
                # Archive totals lack the owner in the retained, anonymous receipt projection.
                retainedByRole=dict(roles))


def change(before, after):
    new = {}
    for k in ("receipts", "gold", "tax", "folded"):
        totals = Counter(after[k])
        totals.subtract(before[k])
        assert all(n >= 0 for n in totals.values())
        new[k] = dict(+totals)
    assert not new["receipts"].get("Grant")
    for k in KINDS:
        n = new["receipts"].get(k, 0)
        gross = new["gold"].get(k, 0)
        assert (n == 0) == (gross == 0) and n <= gross and new["tax"].get(k, 0) <= gross
    return new


def campaign(number):
    raw = gzip.decompress((route_service.ROOT / ("lw%d.json.gz" % number)).read_bytes())
    arm = json.loads(raw)
    assert arm["args"]["label"] == "lw%d" % number and arm["success"]
    if number == 431:
        people = route_service.read(arm)[0]
    else:
        assert sha256(raw).hexdigest() == route_service.PRIOR[number]
        people = launch_routes.analyze(crowd.verify(arm)[0])
    roster = {int(r["actor"]):r for r in people}
    fixed = check_save_town.people(arm["boots"][0], "last", 400)
    assert len(roster) == len(people) == 400 and set(fixed) == set(roster)
    movement = defaultdict(Counter)
    for serial, actor in roster.items():
        job, trade = fixed[serial][8:10]
        assert actor["role"] == (job if trade == "-" else trade)
        row = movement[actor["role"]]
        row["steps"] += actor["steps"]
        row["movers"] += actor["steps"] > 0
        row["arrivals"] += actor["arrive"]
        row["quiet"] += actor["quiet"]
        row["actorSeconds"] += actor["exposure"]
    final = snapshot(arm["cutBills"], roster)
    out = dict(hash=sha256(raw).hexdigest(), throughEnd=dict(movement), G31=final)
    if number == 431:
        old = snapshot(arm["restoredBills"], roster)
        out.update(G25=old, increment=change(old, final))
    else:
        assert not final["folded"]
    return out


def controls():
    def line(n, owner, kind, qty, cash, tax=0, state="Settled"):
        return "\t".join(map(str, ("bill", owner, kind, state, qty, cash, tax, "%064X" % n)))
    members = {7:{"role":"Merchant"}, 9:{"role":"Blacksmith"}}
    original = [line(1,7,"Grant",1,1000), line(2,7,"Listing",40,30,2), line(3,7,"Listing",5,5),
                line(4,9,"Grant",1,1000)]
    later = [original[0],line(5,7,"Sale",40,48),original[3],line(6,0,"Listing",2,35,2,"Total")]
    a,b = snapshot(original,members),snapshot(later,members)
    assert a["receipts"]["Listing"] == 2 and b["retainedByRole"]["Merchant"]["listingBuyers"] == 0
    assert change(a,b) == dict(receipts={"Sale":1},gold={"Sale":48},tax={},folded={"Listing":2})
    def reject(method,*args):
        try:
            method(*args)
        except AssertionError:
            return
        raise AssertionError("Malformed commerce snapshot passed")
    for invalid in (original[:-1], original + [original[1]], later + [line(7,7,"Grant",1,1000)],
                    original + [line(7,0,"Sale",1,7)], original + [line(7,8,"Sale",1,7)],
                    later + [line(7,9,"Purchase",1,5,1)],later+[line(7,9,"Sale",1,8,0,"Total")],
                    original + [line(n+10,9,"Sale",1,10) for n in range(65)]):
        reject(snapshot, invalid, members)
    reject(change,b,a)
    for units,amount in ((1,35),(2,34),(2,36),(3,35)):
        reject(change,a,snapshot(later[:-1]+[line(6,0,"Listing",units,amount,2,"Total")],members))
    return dict(exclusions=13,oldDetail=a["detail"],newDetail=b["detail"])


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]==["--controls"]:
        print(controls())
    else:
        assert sys.argv[1:] in (["--earlier"],["--closed"])
        numbers = (427,428,430) if sys.argv[1]=="--earlier" else (431,)
        print(json.dumps({i:campaign(i) for i in numbers}, indent=2))
