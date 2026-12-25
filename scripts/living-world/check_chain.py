"""Reconcile ordinary outcomes without treating prepared opportunities as paid sales."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys

from check_town import bill, row, state, times

cash = "ms tag id phase kind counterparty item product units gold tax pack bank amount held uses shop".split()
shelf = "ms tag id phase counterparty item index product art hue amount capacity price restock".split()
made = "ms tag id item product units art source cost packed map x y z".split()
direct = "ms tag buyer seller item product units gold phase bought sold left right".split()
fixed = "request job specialty cash bank ore iron cloth bandages deaths lost fees forfeited receipts lots".split()
inflow = {"Grant", "Sale", "Recovery", "Expedition", "Spoils"}
expense = {"Purchase", "Listing", "Practice", "Meal", "Deed", "Training"}
internal = {"Deposit", "Withdrawal"}
goods = {"Purchase", "Practice", "Meal", "Training"}
lines = {"Pickaxe", "Shovel", "Tongs", "Scissors", "Bandage", "Cloth", "BoltOfCloth", "IronIngot",
         "SewingKit", "Hatchet", "UncutCloth", "Leather"}


def leg(r):
    return tuple(r[key] for key in ("id", "kind", "counterparty", "item", "units", "gold", "tax"))


def signed(kind, gold):
    assert kind in inflow | expense | internal
    return gold if kind in inflow else -gold if kind in expense else 0


def moves(items, bugs, article_after_sale=False):
    pending = None
    for i, event in enumerate(items):
        if event[1] != "cash":
            continue
        line = row(cash, event)
        shop = []
        for n in range(i+1, len(items)):
            if items[n][1] != "shelf":
                break
            detail = row(shelf, items[n])
            assert all(detail[k] == line[k] for k in ("id", "phase", "counterparty", "item"))
            shop.append(detail)
        if line["phase"] == "before":
            assert not pending
            pending = (line, shop)
            continue
        assert pending and line["phase"] in ("refused", "after")
        start, first = pending
        assert leg(line) == leg(start)
        pending = None
        amount = line["pack"] + line["bank"] - start["pack"] - start["bank"]
        sold = line["kind"] in ("Sale", "Recovery")
        success = line["phase"] == "after"
        if amount != (signed(line["kind"], line["gold"]) if success else 0):
            bugs.append(("cash delta", leg(line), amount))
        if line["kind"] in internal:
            deposit = line["gold"] if line["kind"] == "Deposit" else -line["gold"]
            if line["bank"] - start["bank"] != (deposit if success else 0):
                bugs.append(("bank direction or amount", leg(line)))
        product = start["product"]
        local = start["shop"] not in ("-", "IronCounter")
        if success and local and line["kind"] in goods and line["held"] != "True":
            bugs.append(("purchase custody", leg(line)))
        if success and local and sold and start["held"] == "True":
            remaining = line["amount"] if line["held"] == "True" else 0
            if start["amount"] - remaining != line["units"]:
                bugs.append(("product delta", leg(line)))
        first = [r for r in first if r["product"] == product]
        last = [r for r in shop if r["product"] == product]
        matched = lambda rows: [tuple(r[k] for k in ("index", "art", "hue", "capacity", "price", "restock"))
                                for r in rows]
        delta, room = None, None
        known = local and (product in lines or (sold and article_after_sale and product != "-"))
        if known and sold and article_after_sale and matched(first) != matched(last):
            bugs.append(("unmatched sale shelf", leg(line)))
        if known and matched(first) == matched(last):
            delta = sum(r["amount"] for r in last) - sum(r["amount"] for r in first)
            room = sum(r["capacity"] - r["amount"] for r in first)
            if sold and article_after_sale and any(
                    not 0 <= x["amount"] <= y["amount"] <= x["capacity"] for x, y in zip(first, last)):
                bugs.append(("invalid delivered quantity", leg(line)))
            if not success and delta:
                bugs.append(("refused shelf delta", leg(line), delta))
            if success and ((sold and not 0 <= delta <= min(room, line["units"])) or
                            (line["kind"] in goods and delta != -line["units"])):
                bugs.append(("settled shelf delta", leg(line), delta))
        yield start, success, delta, room, len(first)
    if pending:
        bugs.append(("unfinished settlement", leg(pending[0])))


def harvest(rows, bugs):
    from harvest import account
    field, _, _ = account(rows)
    bugs.extend(field["gaps"])
    for boundary in field["boundaries"]:
        print("  issued beyond last partial bank, native clamp", boundary)
    episodes = {}
    gains = Counter()
    merged = 0
    for r in rows:
        if r[1] not in ("field", "swing", "made", "deplete", "merge"):
            continue
        who = int(r[2])
        if r[1] == "merge":
            if int(r[4]) + int(r[6]) != int(r[9]) or r[10] != "True":
                bugs.append(("merge", r))
            merged += 1
        elif r[1] == "field":
            if r[3] == "start":
                assert who not in episodes
                episodes[who] = [r, [], [], []]
            else:
                if who not in episodes:
                    bugs.append(("stop without start", r))
                    continue
                start, swings, resources, issued = episodes.pop(who)
                if resources or issued or start[4] != r[4] or start[6:] != r[6:]:
                    bugs.append(("incomplete harvest", start, r, resources, issued))
                print("  closed field", who, r[4], "ms", int(r[0])-int(start[0]),
                      "swings", len(swings), "misses", swings.count("True"),
                      "uses", start[5], r[5], "target", *r[6:])
        elif r[1] == "made":
            if who in episodes and r[7] == "Gather":
                episodes[who][3].append(r)
        elif who not in episodes:
            bugs.append(("no active field work", r))
        elif r[1] == "deplete":
            if int(r[4]) - int(r[5]) != min(int(r[3]), int(r[4])):
                bugs.append(("bank delta", r))
            episodes[who][2].append(r)
        else:
            start, swings, resources, issued = episodes[who]
            assert r[1] == "swing"
            if start[4] != r[3] or start[7:9] != r[12:14]:
                bugs.append(("target/tool", start, r))
            successful = r[10] == "False"
            if len(resources) != int(successful) or (successful and (not issued or issued[0][5] != resources[0][3])):
                bugs.append(("production", r, list(resources), list(issued)))
            # Ordinary axes use the weapon durability callback at harvest start.
            charged = int(r[4]) - int(r[5])
            if (not successful and issued) or charged != int(successful and r[7] != "Lumberjacking"):
                bugs.append(("wear/yield", r, list(issued)))
            gains[(who, r[7])] += int(r[9]) - int(r[8])
            swings.append(r[10])
            resources.clear()
            issued.clear()
    for who, (start, swings, resources, issued) in episodes.items():
        print("  open field", who, start[4], len(swings), "misses", swings.count("True"),
              "unresolved depletion, yield", len(resources), len(issued))
    if gains or merged:
        print("  skill tenths on swings", dict(gains), "stack merges", merged)


def inspect(data, verbose=False):
    assert data["args"]["probe"] == "Town" and data["args"]["chain"] and data["flow"]
    print("trial", data["args"]["label"], "source", data["source"], "closed", data["success"])
    result = {}
    bugs = []
    prior = {}
    totals = defaultdict(Counter)
    receipts = set()
    known = defaultdict(list)
    for index, boot in enumerate(data["boots"]):
        rows = [x.split("\t") for x in boot.get("town", [])]
        if not rows:
            bugs.append(("no census", index))
            continue
        flushes = [x for x in rows if x[1] == "flush"]
        assert flushes and sum(int(r[4]) for r in flushes) == len(boot["ticks"])
        assert all(r[2] == "0" for r in flushes)
        if data["success"]:
            assert flushes[-1][-1] == "True" and boot["audited"] > 0 and not boot.get("forced")
        print("boot", index, "ms", flushes[-1][0], "gaps",
              times(1000*t/int(flushes[-1][3]) for t in boot["ticks"]), "pause", boot.get("pauseMs"))
        persons = defaultdict(list)
        if "HarvestBank" in data["flow"]:
            harvest(rows, bugs)
        bills, paid = Counter(), Counter()
        current = defaultdict(Counter)
        made_types, active, market = Counter(), Counter(), Counter()
        visits = Counter()
        open_parcel = None
        for r in rows:
            if r[1] == "state":
                entry = row(state, r)
                persons[entry["id"]].append(entry)
            elif r[1] == "bill":
                entry = row(bill, r)
                # Indices may move as history folds. Do not count the same opening bill twice.
                key = (entry["utc"], entry["state"], leg(entry))
                if key in receipts:
                    continue
                receipts.add(key)
                if entry["state"] != "Settled":
                    bugs.append(("unresolved payment", key))
                else:
                    bills[leg(entry)] += 1
                    current[entry["id"]][entry["kind"]] += entry["gold"]
                    totals[entry["id"]][entry["kind"]] += entry["gold"]
            elif r[1] == "made":
                entry = row(made, r)
                made_types[(entry["source"], entry["product"])] += entry["units"]
                known[entry["item"]].append((index, entry))
            elif r[1] == "recipe":
                active[tuple(r[3:5])] += 1
            elif r[1] == "use":
                active[tuple(r[3:5])] += 1
            elif r[1] == "market":
                market[r[3]] += 1
            elif r[1] == "reason":
                visits[tuple(r[3:5])] += 1
            elif r[1] == "direct":
                x = row(direct, r)
                if x["phase"] == "before":
                    if open_parcel:
                        active["unpaid parcel"] += 1
                    open_parcel = x
                else:
                    assert x["phase"] == "paid" and open_parcel
                    a = open_parcel
                    open_parcel = None
                    assert all(x[k] == a[k] for k in ("buyer", "seller", "item", "product", "units", "gold"))
                    assert a["sold"] == "True" and x["bought"] == "True"
                    if a["left"] - x["left"] != x["gold"] or x["right"] - a["right"] != x["gold"]:
                        bugs.append(("direct funds", x))
                    for buyer, seller, kinds in ((x["buyer"], x["seller"], ["Listing"]),
                                                 (x["seller"], x["buyer"], ["Sale", "Recovery"])):
                        key = (buyer, kinds[0], seller, x["item"], x["units"], x["gold"], 0)
                        origins = known.get(x["item"], [])
                        if len(kinds) == 2 and origins and origins[-1][1]["source"] == "Sample":
                            key = (buyer, kinds[1], *key[2:])
                        paid[key] += 1
        if open_parcel:
            active["unpaid parcel"] += 1

        detail = Counter()
        for start, settled, delta, room, size in moves(rows, bugs, data.get("flow", {}).get("articleAfterSale", False)):
            if settled:
                paid[leg(start)] += 1
            detail[(start["kind"], start["product"], settled)] += 1
            if verbose or start["kind"] in ("Sale", "Recovery"):
                origin = [(n, made["source"], made["units"]) for n, made in known[start["item"]]
                          if made["id"] == start["id"] and made["product"] == start["product"] and
                          (n < index or made["ms"] <= start["ms"])]
                print("  move", start["ms"], start["id"], start["kind"], start["shop"], start["counterparty"],
                      start["item"], start["product"], start["units"], start["gold"], "settled", settled,
                      "shelf n/change/room", size, delta, room, "prior outputs", origin)
        if bills != paid:
            bugs.append(("receipts without hooks", dict(bills-paid), "hooks without receipts", dict(paid-bills)))
        if data["success"]:
            assert len(persons) == data["args"]["people"] and (not prior or set(persons) == set(prior))
        for person, observations in sorted(persons.items()):
            begin, end = observations[0], observations[-1]
            if data["success"]:
                assert begin["mark"] == "opening" and end["mark"] == "end"
            if person in prior:
                for field in fixed:
                    if prior[person][field] != begin[field]:
                        bugs.append(("cold change", index, person, field, prior[person][field], begin[field]))
            prior[person] = end
            money = current[person]
            change = end["cash"] + end["bank"] - begin["cash"] - begin["bank"]
            tracked = sum(signed(kind, amount) for kind, amount in money.items())
            if change != tracked:
                bugs.append(("unmatched liquid", index, person, change, tracked, end["lost"], end["fees"]))
            if totals[person]["Grant"] > 1000:
                bugs.append(("excess grants", person))
            result[person] = (begin["request"], begin["job"], begin["specialty"])
            if index:
                unfinished = [key for key in ("traveling", "crafting", "harvesting") if end[key] == "True"]
                print("  actor", person, *result[person], "liquid", change, end["cash"], end["bank"],
                      "receipts", dict(money), "traces", end["trace"], "in flight", *unfinished,
                      "ore/iron/cloth/dressings", *(end[k] for k in ("ore", "iron", "cloth", "bandages")))
        print("  new output units at creation", dict(made_types), "uses and attempts", dict(active))
        print("  settlement calls", dict(detail), "market", dict(market), "visits", dict(visits))
    print("all participants", len(result))
    for person, role in sorted(result.items()):
        m = totals[person]
        net = sum(signed(k, v) for k, v in m.items()) - m["Grant"]
        earned = net - max(0, m["Recovery"] - m["Training"])
        print(person, *role, "gross earned", sum(m[k] for k in ("Sale", "Expedition", "Spoils")),
              "outlays", sum(m[k] for k in expense), "cash net after grant exclusion", net,
              "receipt net with recovery capped", earned, "gross internal", m["Deposit"] + m["Withdrawal"])
    print("unreconciled", len(bugs))
    for issue in bugs[:20]:
        print(issue)
    return data["success"] and not bugs


if __name__ == "__main__":
    clean = True
    for filename in sys.argv[1:]:
        if filename == "--verbose":
            continue
        payload = Path(filename).read_bytes()
        data = json.loads(gzip.decompress(payload) if filename.endswith(".gz") else payload)
        clean = inspect(data, "--verbose" in sys.argv) and clean
    if not clean:
        sys.exit(1)
