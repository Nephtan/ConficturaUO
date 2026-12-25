"""Second accounting pass on the small ordinary career rotation. Never convert a sample to a sale."""
from collections import Counter, defaultdict
import sys
from check_scale import read
from check_careers import study
from check_work_pair import rows


def transactions(log):
    """Follow contiguous before/after rows independently and recalculate shelf transitions."""
    def stock(j, record):
        matching = {}
        for v in log[j+1:]:
            if v[1] != "shelf":
                break
            assert v[2:4] == record[2:4] and v[4:6] == record[5:7]
            k = (*v[6:10], *v[11:])
            assert k not in matching
            matching[k] = int(v[10])
        return matching

    start = None
    for j, v in enumerate(log):
        if v[1] != "cash":
            continue
        if v[3] == "before":
            assert start is None
            start, shelf = v, stock(j, v)
            continue
        assert start and start[2] == v[2] and start[4:7] == v[4:7] and start[8:11] == v[8:11]
        who = int(v[2])
        item, number, gold = int(start[6]), int(v[8]), int(v[9])
        label, product = start[4], start[7]
        received = int(v[11])+int(v[12])-int(start[11])-int(start[12])
        assert v[3] in ("after", "refused")
        paid = v[3] == "after"
        end = stock(j, v)
        assert paid or (received == 0 and shelf == end)
        terms = [k for k in shelf if k[1] == product]
        bought = label in ("Training", "Purchase", "Practice", "Meal")
        sold = label in ("Recovery", "Sale")
        if paid and (bought or sold):
            assert received == (gold if sold else -gold)
            if sold:
                assert start[14] == "True" and int(start[13]) == number + (int(v[13]) if v[14] == "True" else 0)
            else:
                assert v[14] == "True" and int(v[13]) >= number
        observed = None
        if terms and set(shelf) == set(end):
            before, after = [sum(m[t] for t in terms) for m in (shelf, end)]
            capacity = sum(int(t[4]) for t in terms)
            observed = (before, after, capacity)
            if paid and sold:
                assert 0 <= after-before <= min(number, capacity-before)
            if paid and bought:
                assert before-after == number
        yield dict(who=who, ms=int(start[0]), paid=paid, product=product, event=label, serial=item,
                   quantity=number, gold=gold, net=received, vendor=int(v[5]), shelf=observed)
        start = None
    assert start is None


def account(d, records):
    # Independent liquid identities from settled bills and physical stacks at each cut.
    known, net, purchased = set(), Counter(), Counter()
    cash, evidence = Counter(), Counter()
    people = set(records["ids"].values())
    for period in d["boots"]:
        b = period["index"]
        if not period.get("pair"):
            continue
        log = rows(period)
        paid, rejected = [], []
        for t in transactions(log):
            if t["paid"]:
                cash[t["who"], t["event"], t["serial"], t["vendor"], t["quantity"], t["gold"]] += 1
                paid.append(t)
            else:
                rejected.append((t["who"], t["event"], t["product"], t["gold"]))
        other = Counter()
        for v in log:
            if v[1] != "bill":
                continue
            key = tuple(v[2:3]+v[4:])
            if key in known:
                continue
            known.add(key)
            actor = int(v[2])
            assert actor in people and v[5] == "Settled"
            kind = v[4]
            value = int(v[9])
            evidence[actor, kind, int(v[7]), int(v[6]), int(v[8]), value] += 1
            if kind in ("Grant", "Sale", "Recovery", "Expedition", "Spoils"):
                net[actor] += value
            elif kind not in ("Withdrawal", "Deposit"):
                net[actor] -= value
            if kind in ("Practice", "Training", "Purchase", "Listing"):
                purchased[actor] += value
        last = max(i for i, v in enumerate(log) if v[1:3] == ["stamp", "end"])
        coins = Counter()
        found = set()
        for v in log[last:]:
            if v[1] == "asset" and v[5] == "Gold":
                coins[int(v[2])] += int(v[6])
            if v[1] == "state":
                actor = int(v[2])
                found.add(actor)
                value = int(v[16])+int(v[17])
                assert actor in people and value == records["accounts"][actor]["cuts"][b]["liquid"]
                other[actor] = value-net[actor]
        assert found == people
        assert all(coins[actor] == net[actor]+other[actor] for actor in people)
        print(b, "cash", dict(coins), "unattributed", dict(+other), dict(-other),
              "gross inputs", dict(purchased), "rejected", dict(Counter(rejected)))
        print("inventory deltas", dict(Counter((v["who"], v["event"], v["product"],
              v["shelf"][1]-v["shelf"][0] if v["shelf"] else None) for v in paid)))
        # Direct barter/peer legs enter separately from TownTrade, never invent a missing cash event.
        assert not (cash-evidence)
        if evidence-cash:
            print("bills requiring separate proof", dict(evidence-cash))
    return evidence-cash


def bow_windows(d):
    from check_offers import book, outcome
    # This roster contains no adventurer. A mage or merchant cannot fill a bow order.
    assert d["args"]["roster"] == "timber"
    for boot in d["boots"]:
        log = rows(boot)
        assert not any(v[1] == "state" and v[5] == "Adventurer" for v in log)
        assert not any(s["clients"] for s in boot["rows"])
        posts, end, utc = book(boot, {"Bow"})
        for post in posts:
            record = outcome(post, end, utc, bool(boot.get("forced")))
            assert not post["deals"] and not record["qualifiedOrPaid"]
            observed = [e["clock"] for e in post["events"] if e["stage"] == "current"]
            unique = set(observed)
            ages = [(t-post["opened"])/10**7 for t in unique]
            assert post["expires"]-post["opened"] == 300*10**7
            post_end = min(post["expires"], utc)
            ceiling = max(0, (post_end-post["opened"])/10**7-60)
            assert record["eligibleCeilingMs"] <= ceiling*1000 + .001
            print("bow", record["boot"], record["item"], record["postedMs"], record["gold"],
                  record["end"], record["eligibleCeilingMs"], "current calls", len(observed),
                  "distinct clocks", len(unique), "last age", max(ages, default=None),
                  "at least 60", sum(60 <= t < 300 for t in ages), "eligible residents", 0)


def timber(d):
    # Follow every log, including the pieces that didn't become boards or a sale.
    inventory, output, arms = {}, {}, {}
    totals = defaultdict(Counter)
    for cut in d["boots"]:
        b = cut["index"]
        log = rows(cut)
        if not cut.get('pair'):
            print('reader exposure excluded from revenue')
            break
        mill, stack = {}, Counter()
        choices = {}
        for i, v in enumerate(log):
            tag = v[1]
            if tag not in ("made", "merge", "use", "cash", "direct", "recipe", "input", "swing", "field"):
                continue
            who = int(v[2])
            n = totals[who]
            if tag == "cash" and v[3] == "after" and v[4] == "Purchase" and v[7] in ("Axe", "Hatchet"):
                arms[who, v[6]] = (b, int(v[0]), int(v[9]))
                n["axes"] += 1
            if tag == "swing" and v[7] == "Lumberjacking":
                assert (who, v[3]) in arms
                n["axeSwings"] += 1
                n["successes"] += int(v[10] == "False")
            if tag == "made":
                assert v[9] == "True"
                if v[4] == "Log":
                    assert v[7] == "Gather" and (who, v[3]) not in inventory
                    inventory[who, v[3]] = int(v[5])
                    n["harvest"] += int(v[5])
                elif v[7] in ("Craft", "Sample"):
                    output[who, v[3]] = v[7], v[4], int(v[8])
                    n[v[7]+"/"+v[4]] += int(v[5])
            elif tag == "merge" and v[8] == "Log":
                large, small = (who, v[3]), (who, v[5])
                assert inventory[large] == int(v[4]) and inventory[small] == int(v[6])
                assert v[7] == "Gather" and v[10] == "True"
                inventory[large] += inventory.pop(small)
                assert inventory[large] == int(v[9])
            elif tag == "use" and v[3] == "mill" and v[6] == "Log":
                k = who, v[5]
                if v[4] == "before":
                    assert k not in mill and inventory[k] == int(v[7])
                    mill[k] = v
                else:
                    assert v[4] == "after"
                    prior = mill.pop(k)
                    consumed, produced = int(prior[7])-int(v[7]), int(v[9])-int(prior[9])
                    assert 0 <= produced <= consumed and produced in (0, consumed)
                    inventory[k] -= consumed
                    if not inventory[k]:
                        del inventory[k]
                    n["milled"] += consumed
                    n["boards"] += produced
                    n["ruined"] += consumed-produced
            elif tag == "input" and v[5] == "Board":
                stack[who] += int(v[6]) * (1 if v[3] == "try" else -1)
            elif tag == "input" and v[5] == "Log":
                assert inventory[who, v[4]] == int(v[6])
            elif tag == "cash" and v[4] in ("Sale", "Recovery"):
                if v[3] == "before":
                    choices[who] = v
                elif v[3] == "after":
                    start = choices.pop(who)
                    key = who, start[6]
                    if start[7] == "Log":
                        assert v[4] == "Sale" and inventory.pop(key) == int(v[8])
                        n["soldLogs"] += int(v[8])
                        n["logRevenue"] += int(v[9])
                    if key in output:
                        origin, product, basis = output[key]
                        assert (origin == "Sample") == (v[4] == "Recovery") and product == start[7]
                        n[origin+"Payment/"+product] += int(v[9])
            elif tag == "direct" and v[5] == "Log" and v[8] == "paid":
                k = int(v[3]), v[4]
                assert inventory.pop(k) == int(v[6])
                totals[k[0]]["peerLogs"] += int(v[6])
                totals[k[0]]["peerGold"] += int(v[7])
        assert not mill
        if cut.get("pair"):
            terminal = max(i for i, v in enumerate(log) if v[1:3] == ["stamp", "end"])
            assets = {(int(v[2]), v[4]): int(v[6]) for v in log[terminal:] if v[1] == "asset" and v[5] == "Log"}
            assert inventory == assets, ("log difference", b, inventory, assets)
            print(b, "net board input by recipe", dict(stack), "remaining logs", len(inventory))
        for who, n in totals.items():
            assert n["harvest"] == n["soldLogs"]+n["peerLogs"]+n["milled"]+sum(
                count for (owner, _), count in inventory.items() if who == owner)
            print(who, dict(n))


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        data = read(filename)
        result = study(data)
        assert result["completed"] and not result["missing"] and not result["gaps"]
        pending = account(data, result)
        if result["roster"] == "timber":
            timber(data)
            bow_windows(data)
        assert not pending, pending
