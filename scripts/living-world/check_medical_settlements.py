"""Offline event controls for H47. These are never gameplay observations."""
from copy import deepcopy
from check_request import notices, tick


def history(bid_first, pickup=False, temporary=False):
    standing = 101 if bid_first else 202
    acting = 303 - standing
    data = []

    def push(*args):
        data.append(list(map(str, args)))

    def offer(owner, stage, now):
        opened = tick if owner == standing else 62*tick
        push(now*1000, "listing", owner, opened, opened+300*tick, now*tick, 0 if owner == 101 else 701,
             "Bandage", 4, 12 if owner == 101 else 10, owner == 101, stage, 0)

    def market(actor, owner, stage, now=62):
        push(now*1000, "market", actor, stage, owner, owner == 101, 4, 12 if owner == 101 else 10,
             "-" if owner == 101 else "Bandage", 0 if owner == 101 else 701)

    price = 12 if bid_first else 10
    push(0, "stamp", "opening", 0)
    push(0, "state", 101, "opening", "lw-a", "Merchant" if pickup else "Adventurer")
    push(0, "state", 202, "opening", "lw-b", "Crafter")
    offer(standing, "published", 1)
    market(standing, standing, "posted", 1)
    if temporary:
        for phase in ("answer", "together", "benefit"):
            push(62000, "contact", acting, standing, tick, 62*tick, phase, 200, "Bandage", 4, price)
    if not pickup:
        offer(acting, "published", 62)
        if not temporary:
            market(acting, acting, "posted")
    offer(standing, "mature", 62)
    push(62000, "direct", 101, 202, 701, "Bandage", 4, price, "before", False, True, 100, 30)
    push(62001, "direct", 101, 202, 701, "Bandage", 4, price, "paid", True, False, 100-price, 30+price)
    if not pickup:
        offer(101, "withdrawn", 62)
    offer(202, "withdrawn", 62)
    market(acting, standing, "carrying" if pickup else "settled")
    if pickup:
        market(acting, standing, "missed")
    push(63000, "stamp", "end", 63*tick)
    push(63000, "bill", 101, 3, "Listing", "Settled", 202, 701, 4, price, 0, 62*tick)
    push(63000, "bill", 202, 4, "Recovery" if bid_first else "Sale", "Settled", 101, 701, 4, price, 0, 62*tick)
    return data


def check():
    for bid_first in (False, True):
        for temporary in (False, True):
            rows = history(bid_first, temporary=temporary)
            listings, deals, gaps = notices(rows, False)
            assert not gaps and len(deals) == 1 and len(listings) == 2
            assert {r["exchange"] for r in listings} == {1} and all(r["settled"] for r in listings)
            assert sum(r["announced"] for r in listings) == 2-int(temporary)
            assert deals[0]["kind"] == "customer" and deals[0]["ageSeconds"] == 61
            assert deals[0]["price"] == (12 if bid_first else 10)
            assert deals[0]["reply"] == ("temporary" if temporary else "advertised")
    listings, deals, gaps = notices(history(False, pickup=True), False)
    assert not gaps and len(deals) == len(listings) == 1 and listings[0]["end"] == "settled"
    assert deals[0]["kind"] == "pickup" and deals[0]["missedDeparture"] and deals[0]["bid"] is None
    data = history(False)
    withdrawn = data[:5] + [x for x in data if x[1] == "listing" and x[2] == "202" and x[11] == "withdrawn"]
    listings, deals, gaps = notices(withdrawn, False)
    assert not deals and not gaps and len(listings) == 1 and listings[0]["end"] == "withdrawn"
    cases = [data[:-1], data + [data[-1]], data[:next(i for i, v in enumerate(data) if v[1] == "market"
             and v[3] == "settled")], [v for v in data if v[1] != "direct" or v[8] != "before"]]
    for index, value in ((-1, "41"), (9, "False"), (4, "702"), (7, "12")):
        broken = deepcopy(data)
        next(v for v in broken if v[1] == "direct" and v[8] == "paid")[index] = value
        cases.append(broken)
    short = deepcopy(data)
    for x in short[-2:]:
        x[-1] = str(tick*60)
    cases.append(short)
    cases.extend([data[:3] + data[4:], data[:4] + data[3:]])
    for broken in cases:
        listings, deals, gaps = notices(broken, True)
        assert gaps and not deals and all(r["end"] == "unresolved" for r in listings)
    print("Four responder paths, merchant pickup with missed departure, unpaid withdrawal and",
          len(cases), "incomplete or disputed joins checked")


if __name__ == "__main__":
    check()
