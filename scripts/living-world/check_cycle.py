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
        shelf = list(moves(rows, gaps, d.get("flow", {}).get("articleAfterSale", False)))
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


def mining(data):
    """Join one miner's charged extractions to paid ingots. This is accounting, never milestone credit."""
    from ore_inputs import extraction
    from fractions import Fraction
    assert data["args"]["cycle"] and data["args"]["people"] == 4
    path, gaps, outstanding, bills = [], [], {}, {}
    for boot in data["boots"]:
        if not boot.get("save") or not boot.get("pair") or boot.get("forced"):
            break
        path.append(boot)
    if not path:
        return dict(gaps=["no verified admission"], saved=0)
    numbers = None
    from work_window import records_tickets, replay
    if records_tickets(data["args"]) or "livelihood" in data:
        numbers = replay(path)
    series = [[s.split("\t") for s in b["town"]] for b in path]
    first = next(samples(series[0]))
    actor, = [i for i, p in first["people"].items() if p["job"] == "Miner"]
    request = first["people"][actor]["request"]
    assert request == "lw-0" and len(first["people"]) == 4
    grades = {r[4][:-3] for rows in series for r in rows if r[1:3] == ["made", str(actor)]
              and r[7] == "Gather" and r[4].endswith("Ore")}
    born, raw_sales = {}, {}
    for grade in sorted(grades):
        life = extraction(dict(data, boots=path), actor, grade=grade)
        gaps.extend(life["gaps"])
        assert not born.keys() & life["ingots"].keys()
        born.update(life["ingots"])
        assert not raw_sales.keys() & life["rawSales"].keys()
        raw_sales.update(life["rawSales"])
    expenses = receipts = grant = recovery = paid_sales = 0
    bank_moves = []
    tools, sales, statements, flows, events = [], [], [], Counter(), Counter()
    charged, allocated, active = {}, set(), {}

    def check_stock(frame, cut):
        observed = {k: (a[3], int(a[4])) for k, a in frame["assets"].items()
                    if a[0] == str(actor) and a[3].endswith("Ingot")}
        expected = {k: (a["product"], a["units"]) for k, a in outstanding.items()}
        if observed != expected:
            gaps.append((cut, "ingot custody", observed, expected))
        tools_seen = {k: int(a[7]) for k, a in frame["assets"].items()
                      if a[0] == str(actor) and a[3] in ("Pickaxe", "Shovel")}
        if tools_seen != {k: t["left"] for k, t in active.items()}:
            gaps.append((cut, "tool custody", tools_seen))

    for boot, rows in zip(path, series):
        n = boot["index"]
        frames = list(samples(rows))
        assert n == len(statements) and boot["pair"]["sequence"] == n+1
        assert frames[0]["mark"] == "opening" and frames[-1]["mark"] == "end"
        assert all((x["people"][actor]["request"], x["people"][actor]["job"]) ==
                   (request, "Miner") for x in frames)
        opening = frames[0]["people"][actor]
        if statements:
            assert all(opening[k] == statements[-1][k] for k in ("cash", "bank"))
        check_stock(frames[0], (n, "opening"))
        settled = iter(moves(rows, gaps, data["flow"].get("articleAfterSale", False)))
        for ordinal, v in enumerate(rows):
            event, ms = v[1], int(v[0])
            key = n, ordinal
            if event == "bill" and int(v[2]) == actor:
                ticket = int(v[3]) if numbers is None else numbers[v[2], *v[4:]]
                assert v[5] == "Settled" and bills.setdefault(ticket, v[4:]) == v[4:]
            if event == "swing" and int(v[2]) == actor and v[7] == "Mining":
                x = row(swing, v)
                code = x["tool"]
                t = active.get(code)
                if not t or t["left"] != x["start"]:
                    gaps.append((key, "unmatched digging tool", code))
                    continue
                if x["miss"] == "False":
                    charged[key] = t["index"]
                    t["left"] -= 1
                else:
                    t["misses"] += 1
                assert t["left"] == x["end"] >= 0
                if x["deleted"] == "True":
                    assert t["left"] == 0
                    t["breakAt"] = (n, ms)
                    del active[code]
            if event == "made" and int(v[2]) == actor and v[7] == "Smelt":
                origin = born.pop(key, None)
                item = int(v[3])
                if not origin:
                    gaps.append((key, "smelt without traced inputs", item))
                    continue
                assert item == origin["item"] and item not in outstanding
                assert (v[4], int(v[5])) == (origin["product"], origin["units"])
                outstanding[item] = origin
            if event == "merge" and int(v[2]) == actor and v[8].endswith("Ingot"):
                x = outstanding.get(int(v[3]))
                y = outstanding.pop(int(v[5]), None)
                if not x or not y:
                    gaps.append((key, "ingot merge missing input", v[3], v[5]))
                    outstanding.pop(int(v[3]), None)
                    continue
                assert x["product"] == y["product"] == v[8] and v[10] == "True"
                assert (x["units"], y["units"]) == (int(v[4]), int(v[6]))
                x["units"] += y["units"]
                assert x["units"] == int(v[9])
                x["charged"].extend(y["charged"])
            if event == "cash" and v[3] != "before":
                a, ok, fill, room, seen = next(settled)
                if a["id"] != actor or not ok:
                    continue
                kind, host, item, product, units, gold = (a[k] for k in (
                    "kind", "counterparty", "item", "product", "units", "gold"))
                via = a["shop"]
                tax = a["tax"]
                if kind in ("Deposit", "Withdrawal"):
                    bank_moves.append((n, ms, host, kind, gold, a["pack"], a["bank"], int(v[11]), int(v[12])))
                if kind == "Purchase" and product in ("Pickaxe", "Shovel"):
                    assert units == 1 and gold > 0 and item not in active and v[14] == "True" and int(v[15]) > 0
                    net = min(receipts-expenses, a["pack"]+a["bank"]-grant-recovery)
                    broken = bool(tools and "breakAt" in tools[-1])
                    tool = dict(index=len(tools), at=(n, ms), shop=host, role=via, product=product, item=item, gold=gold,
                                shelfChange=fill, lines=seen,
                                uses=int(v[15]), left=int(v[15]), misses=0, priorEarned=net, liquid=(a["pack"], a["bank"]),
                                afterBreak=broken, earnedReplacement=broken and net >= gold, newSales=[])
                    active[item] = tool
                    tools.append(tool)
            elif event == "direct" and v[8] == "paid" and str(actor) in v[2:4]:
                x = row(direct, v)
                selling = x["seller"] == actor
                kind = "Sale" if selling else "Listing"
                host = x["buyer"] if selling else x["seller"]
                item, product, units, gold = x["item"], x["product"], x["units"], x["gold"]
                via, fill, room, seen = "peer", None, None, None
                tax = 0
                assert x["sold"] == "False" and x["bought"] == "True"
            else:
                continue
            events[kind, host, item, units, gold, tax] += 1
            flows[kind] += gold
            if kind in expense:
                expenses += gold
            elif kind == "Grant":
                grant += gold
            elif kind == "Recovery":
                recovery += gold
            elif kind == "Sale":
                paid_sales += gold
                sale = dict(at=(n, ms), item=item, product=product, units=units, buyer=host, via=via,
                            gold=gold, lines=seen, room=room, fill=fill, traced=False)
                sales.append(sale)
                raw = product.endswith("Ore")
                stock = raw_sales.pop(key, None) if raw else outstanding.pop(item, None)
                if raw:
                    assert via != "peer" and (not stock or stock["item"] == item)
                if not stock or (stock["product"], stock["units"]) != (product, units):
                    gaps.append((key, "untraced or partial sale", item))
                    continue
                origins = []
                for period, line, code, ore in stock["charged"]:
                    ref = period, line
                    which = charged.get(ref)
                    assert ref not in allocated and ref < key
                    allocated.add(ref)
                    if which is None or tools[which]["item"] != code:
                        gaps.append((key, "unpaid or mismatched tool", code))
                        continue
                    origins.append(which)
                if origins and len(origins) == len(stock["charged"]):
                    fees = sum(Fraction(tools[k]["gold"], tools[k]["uses"]) for k in origins)
                    sale.update(traced=True, charges=dict(Counter(origins)), wear=str(fees), extraction=stock["charged"])
                    receipts += gold
                    if len(set(origins)) == 1:
                        tools[origins[0]].setdefault("rawSales" if raw else "newSales", []).append((n, ms, item, units, gold))
        assert next(settled, None) is None
        check_stock(frames[-1], (n, "end"))
        closed = frames[-1]["people"][actor]
        liquid = closed["cash"] + closed["bank"]
        if liquid != grant + paid_sales + recovery - expenses:
            gaps.append((n, "liquid mismatch", liquid, dict(flows)))
        if closed["bank"] != flows["Deposit"]-flows["Withdrawal"]:
            gaps.append((n, "unexplained bank balance", closed["bank"]))
        expected = Counter((v[0], *map(int, v[2:7])) for v in bills.values())
        if events != expected:
            gaps.append((n, "bill join", list((expected-events).elements()), list((events-expected).elements())))
        statements.append(dict(boot=n, cash=closed["cash"], bank=closed["bank"], cumulative=dict(flows),
                               netEarned=receipts-expenses, outstanding=list(outstanding)))
    assert not born and not raw_sales
    return dict(world=data["args"]["label"], miner=actor, request=request, saved=len(path), tools=tools, sales=sales,
                statements=statements, transfers=bank_moves, charged=len(charged),
                chargesInSales=len(allocated), gaps=gaps)


def mining_generation(data, boot):
    """A work block may end only on the configured, fully witnessed manual generation."""
    from check_machine import published
    from market_window import manual_cut
    i = boot["index"]
    assert boot["save"] and manual_cut(boot) and not boot.get("forced")
    if data["args"].get("queue_audit"):
        from check_queue_audit import reconstruct
        assert data["args"]["ore_pair"] and data["args"]["follow_miner"]
        assert data["timerSite"]["original"] != data["timerSite"]["instrumented"] == data["coreInputs"]["Timer.cs"]
        reconstruct(boot, True)
    if data["args"].get("tool_access"):
        from tool_access import pin
        policy = "access"
        if data.get("toolTown", {}).get("study") == "Iron-94":
            import tool_town
            assert tool_town.combined(data) and data["args"]["label"] == tool_town.ARTISANS
            assert data["priorAdmission"] == tool_town.STOP_SHA and boot["workshops"] is True
            policy = "access+inputs"
        elif data.get("toolTown", {}).get("study") == "M2-M18":
            import tool_town
            assert tool_town.combined(data) and data["args"]["label"] == tool_town.COMMUNITY
            assert "priorAdmission" not in data and boot["workshops"] and 0 <= i < tool_town.limit(data)
            policy = "access+inputs"
        assert data["choices"]["reference"] == pin and data["choices"]["policy"] == policy
        assert boot["access"] and not data["tradeAudit"]["pair"] and "workPair" not in data
    assert boot["audited"] and boot["forceCompile"] and boot["strategies"] == ["dual"]
    assert data["manualWriter"] == 1 and published(boot)
    assert boot["colorMarker"] == data["colorInput"] != "omitted"
    assert boot["configuration"]["matched"] == 91
    for cut in ("started", "end"):
        cfg = boot["configuration"]["effective"][cut]
        assert cfg["local"] and cfg["autoSave"] and cfg["intervalSeconds"] == 600
    assert boot["pair"]["files"] == 21 and boot["pair"]["sequence"] == i+1
    if i:
        assert boot["previous"] == data["boots"][i-1]["pair"]
        assert boot["rows"][-2]["ms"] >= 480000
        if "workBoundary" in data:
            from work_boundary import verify
            assert boot["workSeconds"] == 480 and verify(boot) == boot["workProof"]


def follow_miner(data):
    """At a closed cut, decide whether one more normal block is justified. Never schedule through a stop."""
    from check_trade_audit import inspect, roles
    from stock import cuts
    args = data["args"]
    assert args["follow_miner"] and args["trade_audit"] and args["continuity"] and args["journey"]
    assert args["people"] == 4 and args["periods"] == 2 and args["seconds"] == 480
    assert args["world"] == "frozen" and args["district"] is None
    if args["roster"] or "livelihood" in data:
        from umbra_life import registered_options
        from umbra import reference
        import workshop_trial
        assert "livelihood" in data and ("timerDelay" not in data or workshop_trial.combined(data))
        registered_options(data, reference())
    assert args["slots"] and args["arch"] == "x86" and args["cpu"] == "dual"
    first = data["boots"][:3]
    assert len(first) == 3 and data["input"]["originalAccounts"] == 0
    clocks = {}
    for i, boot in enumerate(first):
        assert boot["index"] == i
        mining_generation(data, boot)
        stage = inspect(boot, clocks, roles(data), data["flow"]["articleAfterSale"])
        assert not any(x["unplaced"] for x in stage["charges"])
    prefix = dict(data, boots=first, success=False)
    report = mining(prefix)
    tools = report["tools"]
    problems = report["gaps"] + cuts(prefix)["gaps"]
    if problems:
        reason = "reconcile"
    elif not tools:
        reason = "no paid tool"
    elif not report["charged"]:
        reason = "no extraction"
    elif any(t["earnedReplacement"] and t["newSales"] for t in tools):
        reason = "check renewal"
    else:
        reason = "follow production"
    return {"continue": reason == "follow production", "reason": reason, "problems": len(problems),
            "miner": report["miner"], "request": report["request"], "charges": report["charged"],
            "tools": len(tools), "sales": len(report["sales"]), "parent": first[-1]["pair"]}


def work_blocks(data):
    if not data["args"].get("follow_miner"):
        assert "miningCut" not in data
        return 1
    if "workBoundary" in data:
        # Include the real ore and mixed-sale veto in the replay, as the live gate does.
        from umbra_life import decision
        assert data["success"] and data["miningCut"] == decision(data)
    else:
        assert data["success"] and data["miningCut"] == follow_miner(data)
    count = 1 + int(data["miningCut"]["continue"])
    if data["args"].get("defer_sale") or data["args"].get("paid_unit"):
        from work_pair import policy, SHORT
        assert policy(data["args"]) in SHORT
        count = 1
    boots = data["boots"]
    assert len(boots) == 2 + count*2 and not boots[-1]["save"]
    for index, boot in enumerate(boots):
        assert boot["index"] == index and not boot.get("forced")
        if boot["save"]:
            mining_generation(data, boot)
        else:
            assert index == len(boots)-1 and boot["previous"] == boots[-3]["pair"]
    return count


if __name__ == "__main__":
    mine = sys.argv[1:2] == ["--mining"]
    args = sys.argv[2:] if mine else sys.argv[1:]
    assert __debug__ and args
    for filename in args:
        data = read(filename)
        if mine:
            if data["success"]:
                work_blocks(data)
            print(json.dumps(mining(data)))
            continue
        summary = histories(data)
        if through_save(data) is not data:
            summary["throughLastSave"] = histories(through_save(data))["tools"]
        print(json.dumps(summary, indent=2))
