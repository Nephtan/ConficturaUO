"""Join the actual v1 reads, active commercial encounters, clock operands and paid checkout events."""
from collections import Counter
import json
import sys

from check_chain import cash, goods, moves
from check_cycle import samples, work_blocks
from catalog_checks import roles
from check_scale import read
from check_town import row
from check_work_pair import rows
from market_window import manual_cut


position = "ms tag shop index missing books book slot count product limit original".split()
point = "ms tag actor shop role action code region facet x y z map sx sy sz prior kind now".split()
sale = {"Sale", "Recovery"}
TICKS = 10**7


def imports(stream, version, pilots):
    shops, charges = {}, {}
    for i, v in enumerate(stream):
        if v[1] == "opened":
            ms, _, merchant, role, mark, prior, kind, local = v
            uid = int(merchant)
            assert uid not in shops and int(mark) == version and role in pilots and kind == "Local"
            assert int(ms) == 0 and 0 < int(prior) <= int(local)
            shops[uid] = (role, int(prior))
        elif v[1] == "position":
            a = row(position, v)
            assert version == 1 and a["ms"] == 0 and a["shop"] not in shops
            assert a["index"] > 0 and a["missing"] > 0 and a["books"] > 0
            key = a["shop"], a["index"]
            assert key not in charges and a["slot"]*a["books"]+a["book"]+1 == a["index"]
            assert 0 <= a["book"] < a["books"] and a["slot"] >= 0
            if a["slot"] >= a["count"]:
                assert a["product"] == "-" and a["limit"] == a["original"] == -1
                a.update(applied=0, after=None)
            else:
                assert a["limit"] == a["original"] >= 0
                after = max(a["limit"]-a["missing"], 0)
                assert stream[i+1] == ["0", "debit", v[2], a["product"], str(after)]
                a.update(applied=a["original"]-after, after=after)
            a["unplaced"] = a["missing"] - a["applied"]
            charges[key] = a
        elif v[1] == "debit":
            assert i and stream[i-1][1] == "position"
    assert Counter(name for name, _ in shops.values()) == pilots
    assert all(uid in shops for uid, _ in charges)
    return shops, list(charges.values())


def inspect(boot, clocks, pilots, article_after_sale):
    from cold_gap import cut_for, LENGTH, LOCAL
    cut = cut_for(boot)
    stream = rows(boot)
    index = boot["index"]
    saved_version = 5 if "Tinker" in pilots else 4
    assert ("Tinker" in pilots) == ("batchSurplus" in boot)
    shops, charges = imports(stream, saved_version if index else 1, pilots)
    if clocks:
        assert clocks == shops, "Unaccounted restock change across cold opening"
    clocks.update(shops)
    first = next(samples(stream))
    people = first["people"]
    assert len(people) == 4 and first["mark"] == "opening"
    assert all(x[2] == "0" for x in stream if x[1] == "flush")
    issues, contacts, visits = [], [], []
    arrival = pending = current = None
    payments = iter(moves(stream, issues, article_after_sale))
    for i, v in enumerate(stream):
        tag = v[1]
        if tag == "counter":
            c = row(point, v)
            actor, shop, role = key = c["actor"], c["shop"], c["role"]
            assert actor in people and c["kind"] == "Local" and 0 < c["prior"] <= c["now"]
            if role in pilots:
                assert clocks[shop] == (role, c["prior"])
            act = c["action"]
            if act == "arrive":
                assert not arrival and not pending
                arrival = dict(key=key, ms=c["ms"], before=c["prior"], choice=None, bids=[], selected=None)
            elif act in ("choosing", "selected", "result"):
                assert arrival and key == arrival["key"] and not pending
                if act == "choosing":
                    assert arrival["choice"] is None
                    arrival["choice"] = i
                elif act == "selected":
                    assert arrival["choice"] and arrival["selected"] is None
                    arrival["selected"] = c["code"]
                    if c["code"]:
                        assert any(x[0] == c["code"] and x[3] > 0 for x in arrival["bids"])
                else:
                    assert (arrival["choice"] is None) == (arrival["selected"] is None)
                    assert c["code"] == int(bool(arrival["selected"]))
                    arrival.update(after=c["prior"], returned=c["code"])
                    visits.append(arrival)
                    arrival = None
            elif act == "public":
                assert pending and key == pending["key"] and pending["public"] is None and c["code"] in (0, 1)
                pending["public"] = bool(c["code"])
            else:
                assert act in ("browse", "buy", "sell") and not pending
                assert c["facet"] == c["map"] and max(abs(c["x"]-c["sx"]), abs(c["y"]-c["sy"])) <= 10
                pending = dict(key=key, ms=c["ms"], action=act, region=c["region"], prior=c["prior"],
                               ageTicks=c["now"]-c["prior"], public=None, start=i)
                if cut:
                    pending["physicalAgeTicks"] = pending["ageTicks"]
                    if c["prior"] <= cut-LOCAL:
                        pending["ageTicks"] += LENGTH
                if act == "sell":
                    assert arrival and arrival["key"] == key and arrival["selected"]
                    arrival["refresh"] = i
                    pending["selected"] = arrival["selected"]
        elif tag == "bid" and arrival and arrival["choice"] and arrival["selected"] is None:
            assert arrival["key"] == (int(v[2]), int(v[3]), v[4])
            arrival["bids"].append((int(v[5]), v[6], int(v[7]), int(v[8]), v[9]))
        elif tag == "refresh":
            _, _, actor, ident, role, before, after = v
            shop, new = int(ident), int(after)
            assert pending and pending["key"] == (int(actor), shop, role)
            assert pending["prior"] == int(before) <= new
            age, public = pending["ageTicks"], pending["public"]
            # PublicRegion is evaluated only after the strict two-hour check fails.
            if public is None:
                assert new > int(before)
            else:
                assert age <= 7200*TICKS
            due = public is None or public and age > 900*TICKS
            if due:
                assert new > int(before)
            if not due and new != int(before):
                # The real comparison could cross a boundary after the first clock sample.
                assert public and new-int(before) > 900*TICKS
                pending["boundary"] = True
            pending.update(changed=new != int(before), end=i, after=new)
            if role in pilots:
                clocks[shop] = (role, new)
            contacts.append(pending)
            current, pending = pending, None
        elif tag == "cash" and v[3] == "before":
            a, paid, change, room, observed = next(payments)
            assert row(cash, v) == a
            if a["shop"] == "-" or a["kind"] not in sale | goods:
                continue
            uid = a["counterparty"]
            assert current and current["key"] == (a["id"], uid, a["shop"])
            assert current["action"] == ("sell" if a["kind"] in sale else "buy")
            assert "checkout" not in current and not pending and current["end"] < i
            if a["kind"] in sale:
                assert arrival and a["item"] == current["selected"] and a["held"] == "True"
                arrival["paid"] = paid
            current["checkout"] = dict(item=a["item"], product=a["product"], units=a["units"], gold=a["gold"],
                                       deal=a["kind"], paid=paid, movement=change, room=room, rows=observed)
    assert next(payments, None) is None and not issues, issues
    assert arrival is None and pending is None
    return dict(index=index, charges=charges, contacts=contacts, visits=visits, saved=boot["save"])


# For a closed generation use the same physical stock, bill and cash deltas as check_chain.
# A truncated terminal generation never produces a closed parent or a renewal.
def iron_orders(boot, parent, complete=True):
    from check_chain import leg, shelf
    allowance = boot.get("batchSurplus")
    assert "batchSurplus" not in boot or allowance == 10
    stream = rows(boot)
    old = parent or {}
    state, opening, close = {}, {}, {}
    contacts, receipts, quotes = [], [], Counter()
    historical = {int(r[2]): int(r[5]) for r in stream if r[1] == "opened" and r[3] == "Blacksmith"}
    assert len(historical) == sum(1 for r in stream if r[1] == "opened" and r[3] == "Blacksmith")
    assert historical and (parent is not None) == bool(boot["index"])
    assert parent is None or set(historical) == set(old)
    assert all(r[2] == "0" for r in stream if r[1] == "flush")
    assert stream[-1][1] == "flush" and stream[-1][-1] in ("True", "False")
    ended = stream[-1][-1] == "True"
    if complete:
        assert manual_cut(boot) and ended and not boot.get("forced")
    else:
        assert boot.get("forced") and not any(k in boot for k in ("pair", "book", "publication"))
        if ended:
            # Town reports its terminal observation before the writer. A guard can fire
            # after that flush, even when the native log shows a write. Never publish it.
            assert boot["rows"][-1]["kind"] == "end" and not any(r["saves"] for r in boot["rows"])
    pending = None
    for idx, v in enumerate(stream):
        tag = v[1]
        if tag == "refresh" and v[4] == "Blacksmith":
            assert stream[idx+1][1:5] == ["ironorder", "refresh", v[3], v[2]]
        if tag == "cash" and v[-1] == "Blacksmith":
            assert stream[idx-1][1:5] == ["ironorder", v[3], v[5], v[2]]
        if tag == "bid" and v[4] == "Blacksmith" and v[6] == "IronIngot":
            key, size, value, reason = int(v[3]), int(v[7]), int(v[8]), v[9]
            clock, mode, stock, limit, left = state[key]
            if mode != "none":
                available = limit-stock+left
                if value > 0:
                    assert 0 < size <= available
                    assert reason in ("bankEstimate", "pricedLine" if mode == "standing" else "refillLine")
                if reason == "insufficientRoom":
                    assert size > available and not value
                if reason == "partialLot":
                    assert not value
                quotes[(key, clock, mode, int(v[2]), int(v[5]), size, stock, limit, left, value, reason)] += 1
        if tag != "ironorder":
            continue
        ms, _, phase, key, actor, version, clock, mode, stock, limit, left, deleted = v
        ms, key, actor, version, clock, stock, limit, left = map(
            int, (ms, key, actor, version, clock, stock, limit, left))
        assert key in historical and deleted == "False" and mode in ("none", "standing", "deficit")
        if mode == "none":
            assert (stock, limit, left) == (-1, -1, -1)
        else:
            assert 0 <= stock <= limit and 0 <= left <= (limit if mode == "standing" else 0)
        current = clock, mode, stock, limit, left
        issued = min(limit, allowance) if allowance else limit
        if phase == "read":
            assert not actor and ms == 0 and key not in state and clock == historical[key]
            assert stream[idx-1][1:4] == ["opened", v[3], "Blacksmith"]
            assert version == int(parent is not None)
            if parent is not None:
                assert old[key] == current, ("changed cold order", key, old[key], current)
            elif mode == "standing":
                assert left == issued
            state[key] = opening[key] = current
            continue
        assert key in state and key not in close and version == -1
        prior = state[key]
        if phase == "end":
            assert not actor and prior == current
            close[key] = current
            continue
        assert actor > 0
        if phase == "refresh":
            r = stream[idx-1]
            assert r[1:5] == ["refresh", str(actor), str(key), "Blacksmith"]
            assert (int(r[5]), int(r[6])) == (prior[0], clock) and prior[0] <= clock
            if prior[0] == clock:
                assert prior == current
            else:
                assert mode != "standing" or left == issued
                contacts.append((ms, actor, key, prior, current))
            state[key] = current
            continue
        assert phase in ("before", "after", "refused")
        payment = row(cash, stream[idx+1])
        assert payment["tag"] == "cash" and payment["shop"] == "Blacksmith"
        assert payment["phase"] == phase and payment["id"] == actor and payment["counterparty"] == key
        lines = []
        for j in range(idx+2, len(stream)):
            if stream[j][1] != "shelf":
                break
            entry = row(shelf, stream[j])
            assert all(entry[k] == payment[k] for k in ("id", "phase", "counterparty", "item"))
            if entry["product"] == "IronIngot":
                lines.append((entry["amount"], entry["capacity"], entry["restock"]))
        if mode != "none":
            assert lines == [(stock, limit, clock)]
        if phase == "before":
            assert pending is None and prior == current
            pending = payment
            continue
        assert pending and leg(pending) == leg(payment)
        start, pending = pending, None
        if phase == "refused":
            assert all(payment[k] == start[k] for k in ("pack", "bank"))
        if phase == "refused" or start["product"] != "IronIngot":
            assert prior == current
            continue
        assert prior[:2] == current[:2] and prior[3] == limit
        n, gold, kind = start["units"], start["gold"], start["kind"]
        delta = sum(payment[k]-start[k] for k in ("pack", "bank"))
        assert delta == (gold if kind in sale else -gold)
        assert n > 0 and gold > 0
        if mode == "none":
            # No scoped rule. Keep payments in the native analysis, never assign a surplus ceiling.
            assert prior == current
            continue
        fill = surplus = retail = 0
        if kind in sale:
            assert start["held"] == "True" and start["amount"] == n and payment["held"] == "False"
            fill, surplus = stock - prior[2], prior[4] - left
            assert fill == min(n, limit-prior[2]) and 0 <= surplus <= prior[4] and fill+surplus == n
        else:
            retail = prior[2] - stock
            assert kind in goods and payment["held"] == "True" and retail == n and prior[4] == left
            assert start["held"] == "False" and payment["amount"] == n
        receipts.append(dict(ms=ms, actor=actor, shop=key, item=start["item"], kind=kind, units=n,
                             liquid=delta, fill=fill, surplus=surplus, retail=retail, prior=prior, after=current))
        state[key] = current
    assert pending is None and set(opening) == set(historical)
    if ended:
        assert state == close
    else:
        assert not close
    return dict(opening=opening, close=close if complete else {}, refresh=contacts, receipts=receipts,
                evaluations=[(*k, n) for k, n in quotes.items()])



def audit(data):
    a = data["args"]
    assert a["trade_audit"] and a["slots"] and a["journey"] and a["people"] == 4 and data["tradeAudit"]
    assert a["world"] == "frozen" and a["arch"] == "x86" and a["cpu"] == "dual" and not data["edits"]
    stages, clocks = [], {}
    prior = None
    for boot in data["boots"]:
        if not boot.get("town") or boot.get("forced") or boot["save"] and not boot.get("pair"):
            assert not data["success"]
            break
        assert boot["index"] == len(stages) and manual_cut(boot)
        stages.append(inspect(boot, clocks, roles(data), data["flow"].get("articleAfterSale", False)))
        if "Blacksmith" in data["tradeAudit"]:
            orders = iron_orders(boot, prior)
            stages[-1]["ironOrder"] = orders
            prior = orders["close"]
    ended = data["success"]
    if ended:
        assert [s["saved"] for s in stages] == [True]*(1+2*work_blocks(data)) + [False]
    missing = sum(p["unplaced"] for s in stages for p in s["charges"])
    return dict(ended=ended, source=data["source"], world=a["label"], unplaced=missing, stages=stages)


if __name__ == "__main__":
    assert __debug__
    ok = True
    for path in sys.argv[1:]:
        result = audit(read(path))
        print(json.dumps(result))
        ok &= result["ended"] and not result["unplaced"]
    sys.exit(0 if ok else 1)
