"""Reconcile disposable ordinary production histories. Do not value inventory as cash or sum wear with full outlay."""
from collections import Counter, defaultdict
import json
import sys

from check_chain import cash, direct, expense, made, moves, signed
from check_town import state, row, bill
from check_scale import read
from check_offers import examine
from harvest import account

asset = "ms tag id place item product units art hue uses".split()
condition = "ms tag id mark mining smith tailor timber tinker outings resting".split()
immutable = "request job specialty cash bank ore iron cloth bandages deaths lost fees forfeited experience".split()
swing = "ms tag id tool start end deleted skill before after miss repeat x y z".split()
recipe = "ms tag id phase product tool uses stock units amount outlay".split()
price = "ms tag id item product units retail basis tool uses replacement ask".split()
inputs = "ms tag id phase item product units".split()


def samples(rows):
    frame = None
    for v in rows:
        if v[1] == "stamp":
            if frame:
                yield frame
            frame = dict(ms=int(v[0]), mark=v[2], utc=int(v[3]), people={}, skills={}, assets={}, lots={})
        elif v[1] == "state":
            person = row(state, v)
            assert person["id"] not in frame["people"] and person["mark"] == frame["mark"]
            frame["people"][person["id"]] = person
        elif v[1] == "skills":
            skill = row(condition, v)
            assert skill["id"] in frame["people"] and skill["mark"] == frame["mark"]
            frame["skills"][skill["id"]] = skill
        elif v[1] == "asset":
            held = row(asset, v)
            assert held["item"] not in frame["assets"] and held["id"] in frame["people"]
            frame["assets"][held["item"]] = tuple(v[2:])
        elif v[1] == "lot":
            assert int(v[3]) not in frame["lots"]
            frame["lots"][int(v[3])] = tuple(v[2:])
    if frame:
        yield frame


def difference(a, b):
    result = {}
    for k in ("assets", "lots"):
        result[k] = sum(a[k].get(i) != b[k].get(i) for i in a[k].keys() | b[k].keys())
    assert a["people"].keys() == b["people"].keys()
    for k in ("people", "skills"):
        for field in (immutable if k == "people" else condition[4:]):
            n = sum(a[k][i][field] != b[k][i][field] for i in a[k])
            if n:
                result[field] = n
    return result


def leases(rows):
    live, since = {}, {}
    counts, released, ages = Counter(), [], []
    cuts = []
    current, busy, arrived = {}, [], {}
    transitions = Counter()
    expired = []
    for r in rows:
        ms = int(r[0])
        if r[1] == "lease":
            actor, tag = int(r[2]), r[3]
            if tag == "claim":
                if actor in live:
                    counts["reassigned"] += 1
                since[actor] = ms
                live[actor] = ms
                arrived.pop(actor, None)
            elif tag == "renew":
                assert actor in live
                live[actor] = ms
            else:
                assert tag in ("expire", "release")
                released.append(ms-since.pop(actor))
                transitions[tag+("/arrived" if actor in arrived else "/other")] += 1
                arrived.pop(actor, None)
                live.pop(actor)
            assert len(live) == int(r[4])
            counts[tag] += 1
        elif r[1] == "route" and r[3] == "arrived" and int(r[2]) in live:
            arrived[int(r[2])] = ms
        elif r[1] == "state":
            x = row(state, r)
            current[x["id"]] = x
        elif r[1] == "queues":
            assert len(live) == int(r[4]) and live.keys() <= current.keys()
            age = max([ms-t for t in live.values()] + [0])
            ages.append(age)
            expired.extend((ms, ident, ms-when) for ident, when in live.items() if ms-when >= 15000)
            busy = [i for i in live if any(current[i][k] == "True" for k in ("harvesting", "crafting", "traveling"))]
            cuts.append((ms, len(live), len(busy), age))
    assert counts["claim"] - counts["reassigned"] == len(live) + len(released)
    return dict(events=counts, longestReleasedMs=max(released, default=0), openAtLast=len(live),
                oldestLastTouchMs=max(ages, default=0), atLeast15sSinceTouch=expired, transitions=transitions,
                arrivedAtLast=sorted(arrived), unmatchedAtLast=[i for i in live if i not in busy and i not in arrived],
                finalFive=cuts[-5:])


def roles(rows):
    return {r["id"]: r["request"] for r in (row(state, v) for v in rows if v[1] == "state")}


def earned(flow):
    # TradeBook.NetEarned. Practice and training have different treatment.
    recovery = min(flow["Training"], flow["Recovery"])
    return sum(flow[k] for k in ("Sale", "Expedition", "Spoils")) - sum(flow[k] for k in expense) + recovery


def through_save(data):
    """Keep the terminal read in the full history. Never count its unsaved business as a paid period."""
    if not data["args"].get("cycle") or not data["success"]:
        return data
    assert not data["boots"][-1].get("pair") and all(b.get("pair") for b in data["boots"][:-1])
    return dict(data, boots=data["boots"][:-1])


def histories(d):
    """Return per-tool and cash histories. Preserve opening commitments and unpriced tools separately."""
    paid, accounts, book = {}, defaultdict(Counter), {}
    bought = defaultdict(list)
    result, gaps = [], []
    prior = None
    for b in d["boots"]:
        index = b["index"]
        rows = [v.split("\t") for v in b.get("town", [])]
        if not rows:
            gaps.append((index, "no complete census"))
            continue
        if d["args"].get("cycle"):
            field, _, _ = account(rows)
            gaps.extend((index, gap) for gap in field["gaps"])
            stamps = list(samples(rows))
            assert all(len(s["people"]) == len(s["skills"]) == d["args"]["people"] for s in stamps)
            assert stamps and stamps[0]["mark"] == "opening"
            if prior is not None:
                delta = difference(prior, stamps[0])
                if any(v for k, v in delta.items() if k not in ("outings", "resting")):
                    gaps.append((index, "cold", delta))
            else:
                delta = {}
            prior = stamps[-1]
        else:
            delta = None
        sales, settlements, expected = [], Counter(), Counter()
        funds, activities = roles(rows), defaultdict(Counter)
        relevant = {i for i in funds if funds[i] in ("lw-0", "lw-1")}
        shelf = list(moves(rows, gaps))
        pos = 0
        opening, latest = {}, {}
        for v in rows:
            tag = v[1]
            if tag == "state":
                s = row(state, v)
                opening.setdefault(s["id"], s)
                latest[s["id"]] = s
            elif tag == "bill":
                r = row(bill, v)
                key = tuple(r[k] for k in bill[2:] if k != "index")
                if key in book:
                    continue
                book[key] = index
                if r["state"] == "Settled":
                    expected[r["id"], r["kind"], r["counterparty"], r["item"], r["units"], r["gold"]] += 1
                else:
                    gaps.append((index, r["state"], r["kind"]))
            elif tag == "cash" and v[3] != "before":
                r = row(cash, v)
                x, success, change, room, n = shelf[pos]
                pos += 1
                if not success:
                    activities[r["id"]]["declined/"+r["kind"]] += 1
                    continue
                ident = r["id"]
                a = accounts[ident]
                if r["kind"] in expense and (r["uses"] > 0 or r["product"] == "Scissors"):
                    priorEarned = earned(a)
                    # The preregistered test excludes recovery, even if the native book offsets training.
                    surplus = x["pack"] + x["bank"] - a["Grant"]
                    conservative = min(priorEarned - min(a["Training"], a["Recovery"]), surplus - a["Recovery"])
                    last = bought[ident, r["product"]]
                    current = dict(boot=index, ms=r["ms"], tool=r["product"], actor=ident, serial=r["item"],
                                   gold=r["gold"], uses=r["uses"], charged=0, misses=0, observedBreak=False,
                                   priorSameType=last[-1]["serial"] if last else None,
                                   priorEarnedNet=priorEarned, liquidAboveGrant=surplus,
                                   beforeRecovery=conservative, covered=conservative >= r["gold"],
                                   previousBreak=bool(last and last[-1]["observedBreak"]))
                    last.append(current)
                    paid[ident, r["item"]] = current
                a[r["kind"]] += r["gold"]
                settlements[ident, r["kind"], r["counterparty"], r["item"], r["units"], r["gold"]] += 1
                if ident in relevant:
                    sales.append((r["ms"], ident, r["kind"], r["counterparty"], r["item"], x["product"],
                                  r["units"], r["gold"], change if n else None, room if n else None))
            elif tag == "direct" and v[8] == "paid":
                x = row(direct, v)
                for i, k, other in ((x["seller"], "Sale", x["buyer"]), (x["buyer"], "Listing", x["seller"])):
                    accounts[i][k] += x["gold"]
                    settlements[i, k, other, x["item"], x["units"], x["gold"]] += 1
            elif tag == "swing":
                x = row(swing, v)
                diff = x["start"] - x["end"]
                assert diff == int(x["miss"] == "False" and x["skill"] != "Lumberjacking")
                missed = int(x["miss"] == "True")
                if (x["id"], x["tool"]) in paid:
                    value = paid[x["id"], x["tool"]]
                    if value["uses"] - value["charged"] != x["start"]:
                        gaps.append((index, "tool continuity", x["tool"], x["start"]))
                    value["charged"] += diff
                    value["misses"] += missed
                    if x["skill"] == "Lumberjacking":
                        value["durabilitySource"] = "weapon hit points"
                    value["observedBreak"] |= x["deleted"] == "True"
                else:
                    activities[x["id"]]["unpricedSwings"] += 1
                activities[x["id"]]["charges/"+x["skill"]] += diff
                activities[x["id"]]["misses/"+x["skill"]] += missed
                activities[x["id"]]["outputs/"+x["skill"]] += 1-missed
            elif tag == "recipe":
                x = row(recipe, v)
                key = (x["id"], x["tool"])
                if key in paid:
                    value = paid[key]
                    diff = value["uses"] - value["charged"] - x["uses"]
                    if diff not in (0, 1) or (x["phase"] == "try" and diff):
                        gaps.append((index, "craft wear", x["tool"], diff))
                    value["charged"] += diff
            elif tag == "made":
                x = row(made, v)
                activities[x["id"]][x["source"]+"/"+x["product"]] += x["units"]
        if expected != settlements:
            gaps.append((index, "unmatched sales or folds", list((expected-settlements).items())[:4],
                         list((settlements-expected).items())[:4]))
        balance = {}
        for i, x in latest.items():
            flow = accounts[i]
            gross = sum(flow[k] for k in ("Sale", "Spoils", "Expedition"))
            spending = sum(flow[k] for k in expense)
            net = gross + flow["Recovery"] - spending
            change = x["cash"]+x["bank"]-flow["Grant"]-net
            if change:
                gaps.append((index, "other asset movement", i, change))
            balance[i] = dict(role=funds[i], trace=x["trace"], gross=gross, costs=spending, cashNet=net,
                              netEarned=earned(flow), liquidAboveGrant=net+change, flows=dict(flow),
                              beforeRecovery=net-flow["Recovery"]+min(0, change),
                              recovery=flow["Recovery"], grant=flow["Grant"], pack=x["cash"], bank=x["bank"],
                              loss=x["lost"], fees=x["fees"], forfeited=x["forfeited"], unexplained=change,
                              iron=x["iron"], ore=x["ore"], completeOutings=sum(
                                  v[1:4] == ["reason", str(i), "finish"] for v in rows),
                              openWork=[k for k in ("harvesting", "crafting", "traveling") if x[k] == "True"])
        result.append(dict(boot=index, ms=int(rows[-1][0]), saved="pair" in b, coldDiff=delta,
                           leases=leases(rows) if d["args"].get("cycle") else None, cash=balance, shop=sales,
                           activity=activities))
    return dict(complete=d["success"], periods=result, gaps=gaps, tools=list(paid.values()),
                offers=list(examine(d)))


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        data = read(filename)
        summary = histories(data)
        if through_save(data) is not data:
            summary["throughLastSave"] = histories(through_save(data))["tools"]
        print(json.dumps(summary, indent=2))
