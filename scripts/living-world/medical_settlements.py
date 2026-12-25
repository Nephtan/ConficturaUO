"""Reconcile two resident lines against one native bandage exchange in a single boot."""
from check_chain import direct
from check_town import bill, row

tick = 10**7


def join(events, records):
    transfers, gaps, consumed = [], [], set()
    ledger = [(i, row(bill, v)) for i, v in enumerate(events) if v[1] == "bill"]
    jobs = {int(v[2]): v[5] for v in events if v[1] == "state"}
    pending = None

    def reject(pos, reason, sides):
        gaps.append((pos, reason))
        for r in sides:
            r["unresolved"] = True

    def reconcile(before, after):
        i, a, sides = before
        j, x = after
        if not a or not all(a[k] == x[k] for k in ("buyer", "seller", "item", "units", "gold")):
            return reject(j, "unpaired payment", sides)
        buyer, seller, item, units, gold = (a[k] for k in ("buyer", "seller", "item", "units", "gold"))
        if (buyer == seller or not (0 < units <= 10 and gold > 0) or
                (a["bought"], a["sold"], x["bought"], x["sold"]) != ("False", "True", "True", "False") or
                a["left"] - x["left"] != gold or x["right"] - a["right"] != gold):
            return reject(j, "custody or cash", sides)
        bids = [r for r in sides if r["start"]["buying"] == "True" and r["start"]["owner"] == buyer]
        asks = [r for r in sides if r["start"]["buying"] == "False" and r["start"]["owner"] == seller]
        if (len(asks) != 1 or len(bids) > 1 or len(sides) != len(asks) + len(bids) or
                asks[0]["start"]["item"] != item or any(r["start"]["units"] != units for r in sides)):
            return reject(j, "ambiguous active offer", sides)
        if any(r.get("unresolved") or r.get("exchange") or not r["closeAt"] or not j < r["closeAt"]
               for r in sides):
            return reject(j, "missing or reused withdrawal", sides)
        outcome = [(r, k, stage, actor) for r in sides for k, stage, actor in r["markers"]
                   if stage in ("settled", "carrying") and k > j]
        if len(outcome) != 1:
            return reject(j, "missing or ambiguous closure", sides)
        standing, k, marker, actor = outcome[0]
        ask = asks[0]["start"]
        other = standing["start"]
        if (actor != (buyer if standing is asks[0] else seller) or other["gold"] != gold or
                any(r["closeAt"] >= k for r in sides) or
                any(v[1] in ("direct", "market") for v in events[j+1:k])):
            return reject(j, "standing party, quote or order", sides)
        if marker == "carrying":
            if bids or jobs.get(buyer) != "Merchant" or jobs.get(seller) != "Crafter":
                return reject(j, "pickup roles", sides)
        elif (not bids or jobs.get(buyer) != "Adventurer" or ask["gold"] > bids[0]["start"]["gold"] or
              bids[0]["closeAt"] >= asks[0]["closeAt"]):
            return reject(j, "unmatched limit or role", sides)

        def bills(owner, other, kinds):
            return [x for n, x in ledger if n > j and x["id"] == owner and x["counterparty"] == other and
                    x["state"] == "Settled" and x["kind"] in kinds and x["item"] == item and
                    x["units"] == units and x["gold"] == gold and x["tax"] == 0]

        debit = bills(buyer, seller, ("Listing",))
        credit = bills(seller, buyer, ("Sale", "Recovery"))
        pairs = [(d, c) for d in debit for c in credit if d["utc"] == c["utc"] and
                 all(r["start"]["opened"] <= d["utc"] < r["start"]["expires"] for r in sides)]
        if len(pairs) != 1:
            return reject(j, "missing or ambiguous receipts", sides)
        d, c = pairs[0]
        keys = {(z["id"], z["index"]) for z in (d, c)}
        if consumed & keys:
            return reject(j, "receipt reused", sides)
        age = d["utc"] - other["opened"]
        if (age < 60*tick or not any(standing["publishedAt"] < n < i and stamp <= d["utc"]
                                    for n, stamp in standing["maturity"])):
            return reject(j, "standing maturity", sides)
        if not any(n < i and name == "posted" for n, name, who in standing["markers"]):
            return reject(j, "unconfirmed standing offer", sides)
        responding = next((r for r in sides if r is not standing), None)
        reply = None
        if responding:
            if any(n < i and name == "posted" for n, name, who in responding["markers"]):
                reply = "advertised"
            elif any(who == actor and n < responding["publishedAt"] for n, who in standing["answers"]):
                reply = "temporary"
            else:
                return reject(j, "unknown reply provenance", sides)
        consumed.update(keys)
        number = len(transfers)+1
        for r in sides:
            r["exchange"] = number
            r["participation"] = "standing" if r is standing else reply
        missed = marker == "carrying" and any(n > k and stage == "missed" and who == actor
                                              for n, stage, who in standing["markers"])
        transfers.append(dict(number=number, buyer=buyer, seller=seller, item=item, units=units, price=gold,
                              paidMs=x["ms"], utc=d["utc"], debit=d["index"], credit=c["index"],
                              creditKind=c["kind"], ageSeconds=age/tick, standing=other["owner"],
                              askOpened=ask["opened"], ask=ask["gold"], reply=reply,
                              bidOpened=bids[0]["start"]["opened"] if bids else None,
                              bid=bids[0]["start"]["gold"] if bids else None,
                              kind="pickup" if marker == "carrying" else "customer",
                              missedDeparture=missed))

    for n, v in enumerate(events):
        if v[1] != "direct" or v[5] != "Bandage":
            continue
        x = row(direct, v)
        sides = [r for r in records if r["start"]["owner"] in (x["buyer"], x["seller"]) and
                 r["publishedAt"] < n < (r["closeAt"] or len(events))]
        if x["phase"] == "before":
            if pending:
                reject(pending[0], "attempt without observed payment", pending[2])
            pending = n, x, sides
        elif x["phase"] == "paid":
            reconcile(pending or (n, None, sides), (n, x))
            pending = None
        else:
            reject(n, "unknown direct stage", sides)
    if pending:
        reject(pending[0], "attempt without observed payment", pending[2])
    for r in records:
        if any(stage in ("settled", "carrying") for n, stage, actor in r["markers"]) and not r.get("exchange"):
            reject(r["publishedAt"], "closure not reconciled", [r])
    return transfers, gaps
