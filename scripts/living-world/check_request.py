"""Retain the starting cohort. A shop visit, hearing a reply, buying and effective use are different."""
from collections import Counter
import json
import sys

from check_chain import direct, moves
from check_cycle import read, samples
from check_offers import listing, market, contact
from check_town import row
from check_work_pair import report, rows
from work_pair import paths
from request_gate import pin
from medical_settlements import join

opportunity = "ms tag actor choice visits work scan checking".split()
care = "ms tag actor step hits maximum poisoned alive item units".split()
tick = 10**7


def decisions(actor, events, active):
    # Follow the original guard and, separately, each ordinary entry to CheckDressings.
    # A new opportunity can resume a previous search. Never carry board evidence
    # across an interruption or a later call to ConsiderMarketTrip.
    today = None
    steps = Counter()
    comparison = []
    checks = []
    posts = []
    for v in events:
        if v[2] != str(actor):
            continue
        if v[1] == "opportunity":
            today = row(opportunity, v)
            today.pop("tag")
            today["oldTrigger"] = bool(today["choice"] > 0 or today["visits"] > 0 or
                                       (today["work"] == "Supplies" and today["scan"] == 1))
            today["markers"] = []
            comparison.append(today)
            checks = []
        elif v[1] == "reason" and v[3] == "check-bandages":
            assert active and today
            parts = v[4].split(":")
            step = parts[0]
            steps[step] += 1
            today["markers"].append((int(v[0]), v[4]))
            if step in ("busy", "board"):
                checks = [parts]
            elif step in ("scanned", "public"):
                assert checks and checks[0][0] == "board"
                checks.append(parts)
            elif step == "short":
                assert checks
                result = "busy"
                if checks[0][0] != "busy":
                    assert checks[-1] == ["public", "0"]
                    result = ("empty" if checks[0][1] == "0" else
                              "traversed" if ["scanned"] in checks else "notTraversed")
                today["short"] = dict(need=int(parts[1]), public=result)
            else:
                assert step in ("start", "walk", "examined", "access", "checkout")
        elif v[1] == "market" and v[3] == "posted" and v[5] == "True":
            announcement = row(market, v)
            assert announcement["owner"] == actor
            proof = today and today.get("short")
            if active:
                assert proof and proof["need"] == announcement["units"]
            else:
                assert today and today["oldTrigger"]
            posts.append(dict(ms=announcement["ms"], quantity=announcement["units"], gold=announcement["gold"],
                              trigger=today))
            today = None
    return dict(calls=len(comparison), priorGuard=sum(x["oldTrigger"] for x in comparison),
                markers=steps, posts=posts, checks=[x for x in comparison if x["markers"]])


def notices(events, forced):
    # A temporary buy request has NO parcel. Its public notice carries the type.
    # Answer can also create a reply without making a new independent request.
    records = {}
    unlinked = []
    last_clock = None
    for pos, v in enumerate(events):
        if v[1] == "stamp":
            last_clock = int(v[3])
        elif v[1] == "listing" and v[7] == "Bandage":
            x = row(listing, v)
            key = x["owner"], x["opened"]
            if x["stage"] == "published":
                if key in records:
                    unlinked.append((pos, "duplicate opening"))
                    records[key]["unresolved"] = True
                    continue
                assert x["expires"] == x["opened"] + 300*tick
                assert (x["buying"] == "True") == (x["item"] == 0)
                records[key] = dict(start=x, states=Counter(), lastCurrent=None, firstLoss=None,
                                    close=None, market=[], contacts=[], publishedAt=pos,
                                    closeAt=None, markers=[], maturity=[], answers=[])
            if key not in records:
                unlinked.append((pos, "missing publication"))
                continue
            rec = records[key]
            assert all(rec["start"][k] == x[k] for k in
                       ("product", "units", "gold", "item", "buying", "expires"))
            rec["states"][x["stage"]] += 1
            age = x["clock"] - x["opened"]
            if x["stage"] == "current":
                assert 0 <= age < 300*tick
                rec["lastCurrent"] = max(age, rec["lastCurrent"] or 0)
            if x["stage"] == "mature":
                assert 60*tick <= age < 300*tick
                rec["maturity"].append((pos, x["clock"]))
            if x["stage"] in ("absent", "terms", "expired", "withdrawn", "unlisted") and not rec["firstLoss"]:
                rec["firstLoss"] = (x["stage"], age/tick)
            if x["stage"] == "withdrawn":
                rec["close"] = age/tick
                rec["closeAt"] = pos
        elif v[1] == "contact" and v[8] == "Bandage":
            x = row(contact, v)
            if (x["owner"], x["opened"]) not in records:
                unlinked.append((pos, "unidentified contact"))
                continue
            rec = records[x["owner"], x["opened"]]
            rec["contacts"].append((x["buyer"], x["stage"], x["ms"]))
            if x["stage"] == "benefit":
                rec["answers"].append((pos, x["buyer"]))
        elif v[1] == "market" and (v[5] == "True" or v[8] == "Bandage"):
            x = row(market, v)
            rec = next((r for r in reversed(list(records.values())) if all(
                r["start"][k] == x[k] for k in ("owner", "item", "buying", "units", "gold"))), None)
            if rec is None:
                unlinked.append((pos, "unidentified market event"))
                continue
            rec["market"].append((x["stage"], x["actor"], x["ms"]))
            rec["markers"].append((pos, x["stage"], x["actor"]))
    exchanges, gaps = join(events, list(records.values()))
    for rec in records.values():
        rec["announced"] = any(m[0] == "posted" for m in rec["market"])
        rec["settled"] = bool(rec.get("exchange"))
        age = (last_clock - rec["start"]["opened"])/tick if last_clock else None
        rec["end"] = ("unresolved" if rec.get("unresolved") else "settled" if rec["settled"] else
                      "withdrawn" if rec["close"] is not None else
                      "interrupted" if forced else "restart")
        stop = rec["firstLoss"][1] if rec["firstLoss"] else age
        rec["possibleSecondsAfterMinute"] = None if stop is None or stop < 0 else max(0, min(300, stop)-60)
        rec["currentAfterMinuteObserved"] = (rec.pop("lastCurrent") or 0) >= 60*tick
    return list(records.values()), exchanges, gaps + unlinked


def treatment(actor, events):
    observed = Counter()
    used = gained = 0
    previous = None
    history = []
    for v in events:
        if v[1] != "care" or int(v[2]) != actor:
            continue
        x = row(care, v)
        kind = x["step"]
        history.append(x)
        observed[kind] += 1
        if kind == "try":
            previous = x
        elif kind == "invoked":
            assert previous and previous["item"] == x["item"] and previous["units"] >= x["units"]
            used += previous["units"] - x["units"]
            previous = None
        elif kind == "after":
            y = history[-2]
            assert y["step"] == "before"
            gained += max(0, x["hits"] - y["hits"])
        else:
            assert kind in ("before", "completion", "registered")
    return dict(events=observed, observedConsumed=used, positiveHealDelta=gained, rows=history)


def window(b, start, limit=None):
    data = rows(b)
    events = [v for v in data if limit is None or int(v[0]) <= limit]
    lives = list(samples(events))
    gaps = []
    payments = []
    for p, success, delta, room, size in moves(events, gaps):
        if p["product"] in ("Bandage", "Cloth", "UncutCloth", "BoltOfCloth", "Scissors", "CurePotion", "HealPotion"):
            payments.append(dict(ms=p["ms"], who=p["id"], shop=p["counterparty"], product=p["product"],
                                 units=p["units"], cost=p["gold"], kind=p["kind"], paid=success, shelf=delta))
    traders = [row(direct, v) for v in events if v[1] == "direct" and v[5] == "Bandage"]
    people = {}
    for actor, ref in start.items():
        pts = [f["people"][actor] for f in lives if actor in f["people"]]
        stamps = [(s["ms"], s["bandages"]) for n, s in enumerate(pts)
                  if not n or s["bandages"] != pts[n-1]["bandages"]]
        calls = decisions(actor, events, b["care"])
        worn = {}
        for frame in lives:
            for item, v in frame["assets"].items():
                if v[0] == str(actor) and v[1] == "worn":
                    worn.setdefault(item, (v[3], frame["ms"]))
        people[actor] = dict(job=ref["job"], trade=ref["specialty"], observations=len(pts), stock=stamps,
                             firstWorn=worn, travel=Counter(v[3] for v in events
                                                          if v[1] == "route" and v[2] == str(actor)),
                             samplesBelowTen=sum(s["bandages"] < 10 for s in pts),
                             injurySamples=sum(s["alive"] == "True" and s["hp"]+8 <= s["maximum"] for s in pts),
                             decisions=sum(1 for v in events if v[1] == "act" and v[2] == str(actor)),
                             last={k: pts[-1][k] for k in ("ms", "alive", "hp", "maximum", "deaths", "experience",
                                                         "cash", "bank", "bandages")} if pts else None,
                             opportunities=calls, treatment=treatment(actor, events))
    offers, exchanges, unresolved = notices(events, b.get("forced") or limit is not None)
    return dict(period=b["index"], physical=b["physicalIndex"], committed="pair" in b, readOnly=not b["save"],
                cutoff=limit, lastMs=max((int(v[0]) for v in events), default=None),
                notices=offers, people=people, exchanges=exchanges, payments=payments,
                direct=traders, gaps=gaps + unresolved)


def analyze(data):
    assert data["args"]["request_gate"] and data["choices"]["reference"] == pin
    audit = report(data)
    result = dict(complete=audit["complete"], stop=audit["stop"], arms={}, matched=[])
    if not audit["arms"]:
        return result
    pair = dict(paths(data))
    common = audit["common"]
    start = list(samples(rows(data["boots"][common])))[-1]["people"]
    assert len(start) == data["args"]["people"]
    for name, trial in pair.items():
        a = audit["arms"][name]
        windows = [window(b, start) for b in trial["boots"][common+1:]]
        result["arms"][name] = dict(gaps=a["gaps"], paid=a["throughLastSave"], windows=windows)
    for shared in audit["sameElapsed"]:
        index = shared["period"]
        bs = {k: trial["boots"][index] for k, trial in pair.items()}
        limit = min(max((int(v[0]) for v in rows(b)), default=0) for b in bs.values())
        result["matched"].append(dict(period=index, ms=limit, bothSaved=shared["bothSaved"],
                                      openingDifference={k: shared[k+"Only"] for k in pair},
                                      results={k: window(b, start, limit) for k, b in bs.items()}))
    return result


if __name__ == "__main__":
    valid = True
    for name in sys.argv[1:]:
        result = analyze(read(name))
        print(json.dumps(result, indent=2))
        valid &= result["complete"] and not any(r["gaps"] or any(w["gaps"] for w in r["windows"])
                                                for r in result["arms"].values())
    sys.exit(0 if valid else 1)
