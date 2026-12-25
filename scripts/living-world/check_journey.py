"""Reconcile observed hunt decisions, actual purchases and physical outcomes, retaining empty and cut cases."""
from collections import Counter
import json
import sys

from check_chain import direct, expense, moves
from check_cycle import samples
from check_request import notices
from check_scale import read
from check_town import bill, row
from check_work_pair import rows
from check_window import inspect
from market_window import manual_cut


clock = "ms tag id stage utc resume outing rest alive hits maximum hunger bills facet x y z".split()
choice = "ms tag id shift need choice scan target".split()
path = "ms tag id stage value facet x y z alive hits maximum".split()
rounds = "ms tag id stage foe kind deleted alive hits maximum".split()
labels = {"window", "consider", "turntime", "gate", "journey", "battle"}


def test(c):
    """Only available after the ordinary call actually reached this site."""
    if c["shift"] not in ("Early", "Late"):
        return "shift"
    if c["scan"] == "True":
        return "scan"
    if c["target"] == "True":
        return "target"
    if c["need"] not in ("None", "Supplies") and not (c["choice"] > 0 and c["need"] == "Outfit"):
        return "work/" + c["need"]
    return None


def classify(events, mage=False):
    """Evaluate short-circuit evidence in order, never reconstruct a skipped predicate."""
    tokens = iter(events)
    result = reason(tokens, mage)
    assert next(tokens, None) is None, ("unused gate", events)
    return result


def reason(tokens, mage=False):
    def saw(name):
        k, result = next(tokens, ("missing", "-"))
        assert k == name and result in ("True", "False"), (name, k, result)
        return result == "True"
    if not saw("unladen"):
        return "saleItem"
    assert saw("begin")
    for k, good in (("owner", True), ("away", False), ("noTrade", False),
                    ("enabled", True), ("travel", True), ("inside", False)):
        if saw(k) != good:
            return k
    if saw("journal"):
        for k in ("underway", "cooldown"):
            if saw(k):
                return k
    why = None
    for k in ("poisoned", "injured", "noPack", "hungry", "blessed", "passive"):
        if saw(k):
            why = k
            break
    if not why and mage:
        if not saw("mageReady"):
            why = "mageNotPrepared"
    elif not why and saw("noBandage"):
        why = "noBandage"
    elif not why:
        for k in ("weapon", "worn", "intact", "armed", "notTool", "notHatchet", "stocked"):
            if not saw(k):
                why = k
                break
    assert saw("equipped") == (why is None), "contradictory equipment result"
    if why:
        return why
    if saw("unmapped"):
        return "noRoad"
    if not saw("recorded"):
        return "noJournalSpace"
    return "outbound" if saw("routed") else "routeFailed"


def observed(boot, actor, mage=False):
    events = rows(boot)
    complete = bool(boot.get("pair")) or not boot["save"] and not boot.get("forced")
    flush = [v for v in events if v[1] == "flush"]
    r = dict(boot=boot["index"], phase="admission" if not boot["index"] else
             "paid" if "pair" in boot else "interrupted" if boot["save"] else "unsavedReader",
             complete=complete, countFlushes=len(flush), dropped=max((int(v[2]) for v in flush), default=None),
             observedToMs=int(flush[-1][0]) if flush else None, plans=0, advances=0, began=0, timedDecisions=0,
             needs=Counter(), gates=Counter(), selections=[], opportunities=[], journey=[], fights=[], unanswered=[], actualClocks=[])
    if not events:
        r["unanswered"].append("no observations")
        return r
    if complete:
        assert flush and flush[-1][-1] == "True" and manual_cut(boot)
        assert r["dropped"] == 0 and sum(int(v[4]) for v in flush) == len(boot["ticks"])
    acts, timed = [], []
    stamped, considered = [], False
    clock_kinds = Counter()
    plan = advance = item = None

    def close():
        if item is None:
            return
        c = item["choice"]
        reason = test(c)
        if reason is None:
            try:
                reason = classify(item["events"], mage)
            except AssertionError as e:
                r["unanswered"].append(str(e))
                reason = "unresolved"
            item["outcome"] = reason
            r["opportunities"].append(item)
        else:
            assert not any(k == "unladen" for k, _ in item["events"])
        r["gates"][reason] += 1

    for v in events:
        kind = v[1]
        if kind == "state" and int(v[2]) == actor:
            assert v[5] == ("Mage" if mage else "Adventurer")
            stamped.append(int(v[7]))
            if complete:
                assert stamped[-1] == len(acts)
        if kind == "act" and int(v[2]) == actor:
            acts.append(v[3])
        if kind not in labels:
            continue
        assert int(v[2]) == actor, "unexpected observer subject"
        if kind == "turntime":
            close()
            item = None
            assert int(v[3]) == len(timed)+1 and v[6] in ("Local", "Utc", "Unspecified")
            clock_kinds[v[6]] += 1
            timed.append(v[4])
            r["timedDecisions"] += 1
        elif kind == "window":
            x = row(clock, v)
            stage = x["stage"]
            if stage == "begin":
                assert item is not None and "begin" not in item and advance is not None
                assert x["utc"] == advance["utc"] and x["id"] == advance["id"]
                item["begin"] = x
                item["events"].append(("begin", "True"))
                r["began"] += 1
            else:
                close()
                item = None
                if stage == "plan":
                    plan, advance = x, None
                    r["plans"] += 1
                else:
                    assert stage == "advance"
                    advance = x
                    considered = False
                    r["advances"] += 1
        elif kind == "consider":
            close()
            c = row(choice, v)
            assert advance is not None and not considered, "consideration outside a unique advance"
            considered = True
            item = dict(choice=c, advance=advance, plan=plan, events=[])
            r["needs"][c["need"]] += 1
        elif kind == "gate":
            if v[3] in ("empty", "noSource", "noAI"):
                r["selections"].append([int(v[0]), v[3], v[4]])
            elif item:
                item["events"].append((v[3], v[4]))
            else:
                assert v[3] not in ("unladen", "owner", "routed")
        elif kind == "journey":
            r["journey"].append(row(path, v))
        elif kind == "battle":
            r["fights"].append(row(rounds, v))
    close()
    r["clockKind"] = clock_kinds
    if complete:
        assert stamped and stamped[-1] == len(acts)
    if acts != timed or (r["advances"] and not timed):
        r["unanswered"].append(("decision clock", len(acts), len(timed)))
    r["noConsider"] = r["advances"] - sum(r["needs"].values())
    assert r["noConsider"] >= 0 and sum(r["needs"].values()) == sum(r["gates"].values())
    assert r["began"] == sum("begin" in x for x in r["opportunities"])
    r["launches"] = sum(x["stage"] == "outbound" for x in r["journey"])
    if r["launches"] != r["gates"]["outbound"]:
        r["unanswered"].append("outbound not confirmed")
    for x in r["opportunities"]:
        if x["outcome"] in ("noRoad", "noJournalSpace", "routeFailed", "outbound"):
            r["actualClocks"].append([x["begin"]["ms"], x["begin"]["utc"], x["outcome"]])
    return r


def outcomes(data, start):
    """Count settlements from bills independently of cash hooks. Retain actual cuts and all identities."""
    saved = [b for b in data["boots"] if b.get("pair")]
    accounts = {i: dict(request=p["request"], job=p["job"], specialty=p["specialty"], decisions=0,
                        flows=Counter(), sales=[], refused=Counter(), paid=[], cuts=[]) for i, p in start.items()}
    bills, gaps = set(), []
    for boot in saved:
        index = boot["index"]
        events = rows(boot)
        stamps = list(samples(events))
        if not stamps or stamps[-1]["mark"] != "end":
            gaps.append((index, "incomplete census"))
            continue
        for v in events:
            if v[1] == "act":
                accounts[int(v[2])]["decisions"] += 1
            if v[1] != "bill":
                continue
            x = row(bill, v)
            k = tuple(x[col] for col in bill[2:] if col != "index")
            if k in bills:
                continue
            bills.add(k)
            actor = accounts[x["id"]]
            if x["state"] != "Settled":
                gaps.append((index, k, x["state"]))
                continue
            actor["flows"][x["kind"]] += x["gold"]
            if x["kind"] == "Sale":
                actor["sales"].append([index, x["utc"], x["item"], x["units"], x["gold"], x["counterparty"]])
        for x, success, delta, room, lines in moves(events, gaps):
            actor = accounts[x["id"]]
            if success:
                actor["paid"].append([index, x["ms"], x["kind"], x["product"], x["item"], x["units"],
                                      x["gold"], x["uses"], delta, room, lines])
            else:
                actor["refused"][x["kind"]] += 1
        for v in events:
            if v[1] == "direct" and v[8] == "paid":
                x = row(direct, v)
                for side in ("seller", "buyer"):
                    accounts[x[side]]["paid"].append([index, x["ms"], side, x["product"], x["item"],
                                                     x["units"], x["gold"]])
        for i, actor in accounts.items():
            end = stamps[-1]["people"][i]
            assert all(end[k] == actor[k] for k in ("request", "job", "specialty"))
            flow = actor["flows"]
            cash = end["cash"] + end["bank"]
            spent = sum(flow[k] for k in expense)
            earned = flow["Sale"] + flow["Expedition"] + flow["Spoils"]
            net = earned - spent
            other = cash - flow["Grant"] - flow["Recovery"] - net
            if other:
                gaps.append((i, index, "unreconciled", other))
            stock = Counter()
            for v in stamps[-1]["assets"].values():
                if int(v[0]) == i:
                    stock[v[3]] += int(v[4])
            actor["cuts"].append(dict(boot=index, paidWork=earned, spending=spent, grant=flow["Grant"],
                                      recovered=flow["Recovery"], beforeRecovery=net, liquid=cash, other=other,
                                      inventory=stock, bandages=end["bandages"], alive=end["alive"],
                                      deaths=end["deaths"], xp=end["experience"]))
    return accounts, gaps


def screenings(boot, actor, confirmed, version):
    """Passengers in the wider survey are not the denominator here. Each lookup may repeat a mobile."""
    reasons = set("other ai health occupied turns range danger prior hidden.noScout visible.attack source world best "
                  "visible.perceives visible.opponent hidden.dormancy hidden.sightSetting hidden.stealth "
                  "hidden.ordinary hidden.update hidden.hunterLOS hidden.foeLOS hidden.foeSee hidden.harm".split())
    reasons.update(k + "." + stage for k in ("hidden", "visible")
                   for stage in ("within", "wild", "exclusive", "lawful"))
    result = []
    gaps = []
    last = None
    assert version in (1, 2)
    for event in rows(boot):
        gate = event[1:4] == ["gate", str(actor), "empty"]
        if not gate and last and last["stage"] == "round":
            gaps.append((boot["index"], last["ms"], "missing encounter check"))
        if event[1] == "sight":
            ms, _, who, facet, x, y, z, scouting, total, selected, labels, *kind = event
            assert not kind if version == 1 else kind in (["scout"], ["round"])
            assert int(who) == actor and selected in ("False", "True") and scouting == "True"
            n = Counter(labels.split() if labels != "-" else [])
            assert sum(n.values()) == int(total) and set(n) <= reasons
            assert (selected == "True") == (n["best"] > 0)
            last = dict(ms=int(ms), floor=list(map(int, (facet, x, y, z))), seen=int(total),
                        selected=(selected == "True"), reasons=n, stage=kind[0] if kind else "unattributed")
            result.append(last)
        elif gate:
            assert len(event) == 5 and event[4] in ("True", "False")
            if not last or last["stage"] == "scout" or last["selected"] != (event[4] == "False"):
                gaps.append((boot["index"], int(event[0]), "unlinked selection"))
            else:
                last["stage"] = "round"
            last = None
        else:
            last = None
    if last and last["stage"] == "round":
        gaps.append((boot["index"], last["ms"], "cut during encounter check"))
    if confirmed:
        assert not gaps
    return result, gaps


def reach(boot, confirmed):
    searches, gaps, pending = Counter(), [], None
    for event in rows(boot):
        if event[1] == "reason" and event[3] == "search":
            assert len(event) == 7 and event[5:] in (["True", "False"], ["False", "False"], ["False", "True"])
            if not pending or event[2:5] != pending[2:5]:
                gaps.append((boot["index"], int(event[0]), "orphan search result"))
            else:
                outcome = "path" if event[5] == "True" else "exhausted" if event[6] == "True" else "other"
                searches[event[2]+"/"+outcome] += 1
            pending = None
        else:
            if pending:
                gaps.append((boot["index"], int(pending[0]), "missing search result"))
            pending = event if event[1] == "route" and event[3] == "search" else None
    if pending:
        gaps.append((boot["index"], int(pending[0]), "cut during search"))
    if confirmed:
        assert not gaps
    return searches, gaps


def analyze(data):
    a = data["args"]
    assert a["journey"] and data["journey"] and a["continuity"] and data["continuity"]
    assert a["periods"] == 2 and a["seconds"] == 480 and a["people"] == 4
    assert a["world"] == "frozen" and a["cycle"] and a["slots"] and a["chain"] and a["checkout"]
    assert data.get("configuration") and not data.get("edits") and "workPair" not in data
    summary = dict(label=a["label"], ended=data["success"], stop=data.get("stop"), gaps=[],
                   missingStarts=list(range(4)), observed=[], medical=[])
    if not data["boots"] or not data["boots"][0].get("town"):
        assert not data["success"]
        summary["gaps"].append("no admission record")
        return summary
    start = next(samples(rows(data["boots"][0])))["people"]
    participants = {p["request"]: i for i, p in start.items()}
    assert len(start) == len(participants)
    summary["missingStarts"] = [i for i in range(4) if "lw-"+str(i) not in participants]
    summary["admissions"] = participants
    if summary["missingStarts"]:
        assert not data["success"]
        summary["gaps"].append("incomplete starting cohort")
        return summary
    actor = participants["lw-3"]
    assert start[actor]["job"] == "Adventurer"
    home = data["journey"].get("home")
    assert (home or {}).get("index") == a.get("district")
    if home:
        facet, x, y, z = home["center"]
        if a.get("service_origin"):
            assert a.get("field_trace") and home["index"] == 7 and home["center"] == [0, 1947, 2217, 5]
            assert home["staff"] == [0, 1932, 2192, 5]
            assert home["source"] == "ebcb5c25953de150e3de69ebc5ff4d405dc1126c0497b3b3e4266ac9b50c7fe5"
            facet, x, y, z = home["staff"]
        else:
            assert "staff" not in home
        assert len(data["journey"]["HuntChoice"]) == 2
        for body in start.values():
            assert body["facet"] == facet and body["z"] == z
            assert 1 <= max(abs(body["x"]-x), abs(body["y"]-y)) <= 3
        summary["home"] = home
    for boot in data["boots"]:
        obs = observed(boot, actor)
        if home:
            version = data["journey"].get("screeningVersion", 1)
            obs["sight"], missing = screenings(boot, actor, obs["complete"], version)
            obs["unanswered"].extend(missing)
            if version == 2:
                obs["searches"], missing = reach(boot, obs["complete"])
                obs["unanswered"].extend(missing)
        summary["observed"].append(obs)
        summary["gaps"].extend((boot["index"], e) for e in obs["unanswered"])
        if not obs["complete"]:
            summary["gaps"].append((boot["index"], "uncertified segment"))
        listings, sales, missing = notices(rows(boot), bool(boot.get("forced")))
        summary["medical"].append(dict(boot=boot["index"], listings=listings, trades=sales))
        summary["gaps"].extend((boot["index"], e) for e in missing)
    summary["actors"], missed = outcomes(data, start)
    summary["gaps"].extend(missed)
    history = inspect(data)
    if data["success"]:
        audit = history["audit"]
        assert audit["saved"] == 1 + a["periods"]*history["windows"]
        assert all(b["pair"]["sequence"] == i+1 for i, b in enumerate(data["boots"][:-1]))
        for i, p in summary["actors"].items():
            close = audit["throughLastSave"][i]
            assert p["flows"] == Counter(close["flows"]) and p["cuts"][-1]["liquid"] == close["pack"]+close["bank"]
        if audit["gaps"]:
            summary["gaps"].append(audit["gaps"])
        summary["tools"] = audit["paidTools"]
        summary["renewal"] = audit["tools"]
        summary["use"] = audit["consumedBySmith"]
    return summary


if __name__ == "__main__":
    passed = True
    for name in sys.argv[1:]:
        result = analyze(read(name))
        print(json.dumps(result, indent=2, default=str))
        passed &= result["ended"] and not result["gaps"]
    sys.exit(0 if passed else 1)
