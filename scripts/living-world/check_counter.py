"""Compare two predetermined native Sell requests per customer, including unserved cases."""
from collections import namedtuple
import json
import sys
from check_scale import read
from market_window import manual_cut

IDS = (63821, 64983)
SECOND = 10000000
State = namedtuple("State", ("who alive purse item units facet x y z kind local utc origin last normal public "
                             "lines stock max iron shadow other"))


def decode(values):
    return tuple((int(v) if v.lstrip("-").isdigit() else True if v == "True" else False if v == "False" else v)
                 for v in values)


def parse(row):
    s = State(*row)
    assert s.who > 0 and s.alive is True and s.purse > 0 and s.item >= 0 and s.units in (0, 3)
    assert bool(s.item) == bool(s.units) and s.facet == 1
    assert s.kind == s.origin == "Local" and 0 < s.last <= s.local and s.utc > 0
    assert (s.normal, s.public) == (7200*SECOND, 900*SECOND)
    assert 0 <= s.stock <= s.max and s.lines == 1 and s.iron in (0, 1) and s.shadow in (0, 1) and not s.other
    return s


def owned(s):
    return s.who, s.purse, s.item, s.units


def shelf(s):
    return s.last, s.lines, s.stock, s.max


def flags(s):
    return s.iron, s.shadow


def catalog(s):
    return shelf(s) + flags(s)


def split(data):
    a = data["args"]
    assert data["success"] and data["configuration"] and not data.get("edits")
    assert a["probe"] == "CounterSale" and a["world"] == "frozen" and a["slots"] and a["cold"]
    assert a["seconds"] == 480 and a["periods"] == 2 and not a["people"]
    assert a["cpu"] == "dual" and a["arch"] == "x86" and len(data["logical"]) == 6
    assert [b["save"] for b in data["boots"]] == [True, True, False]
    assert [b["pair"]["sequence"] for b in data["boots"] if b["save"]] == [1, 2]
    grouped = {shop: [] for shop in IDS}
    for index, boot in enumerate(data["boots"]):
        assert boot["index"] == index and manual_cut(boot) and boot["forceCompile"] and not boot["badCounter"]
        assert all(r["accounts"] == boot["locked"] == 1488 and r["healthy"] == "True" and
                   not (r["clients"] or r["residents"] or r["bodies"] or r["carry"]) for r in boot["rows"])
        parts = {k: [] for k in IDS}
        for line in boot["counter"]:
            number, tag, *rest = line.split("\t")
            assert int(number) in parts
            parts[int(number)].append((tag, *decode(rest)))
        for key, rows in parts.items():
            assert rows[0][:2] == ("state", "open") and rows[-2][:2] == ("state", "end")
            assert rows[-1] == ("cut", "end", index) and (index == 1 or len(rows) == 3)
            grouped[key].append(rows)
    return grouped


def transition(before, after):
    assert min(before, after) >= 0
    if not before:
        return "new" if after else "unchanged refusal"
    return "withdrawn" if not after else "retained" if before == after else "changed price"


def each(shop, boots):
    starts = [parse(b[0][2:]) for b in boots]
    ends = [parse(b[-2][2:]) for b in boots]
    actor = starts[0].who
    first = starts[0].purse
    assert 100 <= first <= 150 and not starts[0].item
    assert owned(starts[0]) == owned(ends[0]) == owned(starts[1])
    assert owned(ends[1]) == owned(starts[2]) == owned(ends[2])
    assert catalog(starts[0]) == catalog(ends[0]) and catalog(starts[2]) == catalog(ends[2])
    assert all(shelf(ends[k]) == shelf(starts[k+1]) for k in (0, 1))
    ordered = [parse(r[2:]) for b in boots for r in b if r[0] == "state"]
    assert all(s.who == actor for s in ordered)
    assert all(t.local >= s.local and t.utc >= s.utc and t.last >= s.last for s, t in zip(ordered, ordered[1:]))
    rows = boots[1][1:-2]
    stops = [r[1:] for r in rows if r[0] == "stop"]
    record = dict(shop=shop, actor=actor, initial=first, final=ends[2].purse, held=ends[2].units, stops=stops,
                  cold=[(flags(ends[k]), flags(starts[k+1])) for k in (0, 1)],
                  shifts=sorted({round((s.local-s.utc)/SECOND/3600, 3) for s in ordered}))
    failures = [r for r in stops if r not in {("control", "controlHeld"), ("control", "notListed"),
                                             ("due", "notListed")}]
    if failures:
        # An earlier interrupted exchange never qualifies as an observed paired refusal.
        record.update(outcome="unresolved", firstFailure=failures[0], partialEvents=len(rows))
        return record

    queue = iter(rows)

    def take(*prefix):
        row = next(queue, None)
        assert row is not None and row[:len(prefix)] == prefix, (shop, prefix, row)
        return row[len(prefix):]

    def access(label):
        values = take("access", label)
        assert len(values) == 11 and all(v is True for v in values[5:]) and values[0] == 1
        return values[:5]

    def present(label):
        s = parse(take("state", label))
        assert s.facet == stand[0] and abs(stand[1]-s.x) <= 2 and abs(stand[2]-s.y) <= 2
        assert abs(stand[3]-s.z) <= 16
        return s

    def refresh(label, start, due):
        pre, post = [take("refresh", label, k) for k in ("before", "after")]
        for now, last, public, age in (pre, post):
            assert public is True and now-last == age and 0 <= age < start.normal
        assert start.local <= pre[0] <= post[0] and pre[1] == start.last
        assert (pre[3] > start.public) == due
        if due:
            assert pre[0] <= post[1] <= post[0] and post[1] > pre[1]
        else:
            assert post[1] == pre[1] and post[3] < start.public
        return pre[3]/SECOND, post[1], post[0]

    stand = access("purchase")
    purchase = present("purchase")
    assert owned(purchase) == owned(starts[1]) and catalog(purchase) == catalog(starts[1])
    age, stamp, right = refresh("purchase", purchase, False)
    serial, price, available, total = take("retail")
    assert serial > 0 and price > 0 and available == purchase.stock >= 3 and total >= 1
    accepted, paidFrom, paidTo, old, new, lot, units = take("buy")
    assert accepted is True and paidFrom == first and first-paidTo == 3*price
    assert lot > 0 and lot != serial and units == 3 and old == available and new == available-3
    bought = present("bought")
    assert bought.local >= right and bought.last == stamp
    assert owned(bought) == (actor, paidTo, lot, 3) and catalog(bought) == catalog(purchase._replace(stock=new))
    record.update(stand=stand, lot=lot, retail=price, purchaseAge=age, stock=[old, new])

    def offer(label, side):
        v = take("offer", label, side)
        assert v[:2] == (lot, 3) and len(v) == 9
        assert all(f is True for f in v[2:-2]) and v[-2] is False and v[-1] >= 0
        return v[-1]

    prior = bought
    for label, due in (("control", False), ("due", True)):
        assert access(label) == stand
        start = present(label)
        assert owned(start) == owned(bought) and catalog(start) == catalog(prior)
        before = offer(label, "before")
        age, stamp, right = refresh(label, start, due)
        listed, bid, item = take("listed", label)
        assert item == lot and bid >= 0 and listed is (bid > 0)
        current = present(label + "Listed")
        after = offer(label, "after")
        assert current.local >= right and current.last == stamp and owned(current) == owned(bought)
        assert after == 3*bid and bool(before) == bool(start.iron) and bool(after) == bool(current.iron)
        if not due:
            assert catalog(current) == catalog(start) and before == after
            assert not take("stop", label, "controlHeld" if bid else "notListed")
            control = after
        else:
            assert before == control
        record[label] = dict(age=age, pre=before, post=after, unit=bid,
                             stock=[current.stock, current.max], catalog=flags(current))
        prior = current

    record.update(outcome=transition(before, after), paid=0, replenished=0)
    if not bid:
        assert not take("stop", "due", "notListed")
        assert owned(ends[1]) == owned(prior) and catalog(ends[1]) == catalog(prior)
    else:
        assert access("checkout") == stand
        sold, unit, initial, final, item, deleted, held = take("sell")
        checkout = present("checkout")
        assert item == lot and initial == paidTo and unit == bid and final == checkout.purse
        assert owned(ends[1]) == owned(checkout) and catalog(ends[1]) == catalog(checkout)
        if sold is True:
            assert deleted is True and held is False and not checkout.item and final-initial == after
            refill = checkout.stock-current.stock
            assert 0 <= refill <= min(3, current.max-current.stock)
            assert catalog(checkout) == catalog(current._replace(stock=checkout.stock))
            record.update(paid=final-initial, replenished=refill)
        else:
            assert sold is False and deleted is False and held is True
            assert owned(checkout) == owned(current) and catalog(checkout) == catalog(current)
            record.update(checkout="refused")
    assert not list(queue) and record["final"] == first-3*price+record["paid"]
    return record


def study(data):
    records = [each(shop, boots) for shop, boots in split(data).items()]
    assert len({r["actor"] for r in records}) == len(IDS)
    lots = [r["lot"] for r in records if "lot" in r]
    assert len(set(lots)) == len(lots)
    return records


def stop(data):
    """Retain the failed zero-resident start. No eligible seconds or closed transaction."""
    assert not data["success"] and data["args"]["probe"] == "CounterSale"
    assert data["stop"] == "Growth of queue" and len(data["boots"]) == 1
    b, = data["boots"]
    assert b["forced"] and b["index"] == 0 and b["save"] and not b["badCounter"]
    assert "pair" not in b and not b["cuts"]
    states = {}
    for raw in b["counter"]:
        id_, tag, phase, *v = raw.split("\t")
        assert (tag, phase) == ("state", "open") and int(id_) not in states
        states[int(id_)] = parse(decode(v))
    assert tuple(states) == IDS and len({s.who for s in states.values()}) == len(IDS)
    assert all(not s.item and 100 <= s.purse <= 150 for s in states.values())
    rows = b["rows"]
    assert all(not (r["clients"] or r["bodies"] or r["residents"] or r["carry"] or r["saves"]) and
               r["accounts"] == 1488 and r["peak"] < r["breakCount"] for r in rows)
    alarms = []
    for field in ("queue", "handles"):
        for stride in (1, 3):
            for end in range(4*stride, len(rows)):
                interval = rows[end-4*stride:end+1:stride]
                values = [sample[field] for sample in interval]
                if values == sorted(set(values)):
                    alarms.append((end, stride, field, [r["ms"] for r in interval], values))
    assert alarms and all(a[0] == len(rows)-1 and a[2] == "queue" for a in alarms)
    return dict(alarms=alarms, loops=sum(r["loops"] for r in rows), arrivals=sum(r["incoming"] for r in rows),
                maxBatch=max(r["peak"] for r in rows), started=len(states), eligible=0, paid=0,
                outcome="interrupted before contact", unknown="last in-flight dispatch")


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        data = read(filename)
        print(json.dumps((study if data["success"] else stop)(data), indent=2))
