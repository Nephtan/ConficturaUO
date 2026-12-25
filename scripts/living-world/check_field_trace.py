"""Join only events already observed. Preserve interrupted work, unknown gates and zero-exposure actors."""
from collections import Counter
import json
import sys
import check_journey
from check_scale import read
from check_work_pair import rows


def flag(value):
    assert value in ("True", "False")
    return value == "True"


def vector(text):
    return [] if text == "-" else text.split()


def hunting(stream, traveler):
    """Arrival is one filtered population. Lookups repeat and may see animals absent at arrival."""
    visits, queries = [], []
    survey = pending = None
    for j, v in enumerate(stream):
        tag = v[1]
        if tag not in ("journey", "surveyjoin", "sightjoin", "sight"):
            continue
        assert int(v[2]) == traveler
        if tag == "journey":
            if v[3] in ("outbound", "returned"):
                assert pending is None
                survey = None
            if v[3] == "scouting":
                assert pending == "scout"
                pending = "dangers"
                survey["at"] = list(map(int, v[5:9]))
            if v[3] == "dangers":
                assert pending == "dangers" and int(v[4]) == survey["samples"]
                assert list(map(int, v[5:9])) == survey["at"]
                pending = None
            continue
        if tag == "surveyjoin":
            assert not pending and len(v) == 10
            x, y, z, size, sources, dormant = map(int, v[3:9])
            rings = list(map(int, vector(v[9])))
            assert 0 <= sources <= size == len(rings) and bool(sources) == bool(size) and 0 <= dormant <= size
            assert all(0 <= d <= 60 for d in rings)
            survey = dict(ms=int(v[0]), landing=[x, y, z], samples=size, sources=sources, dormant=dormant,
                          distances=rings, in24=sum(d <= 24 for d in rings), queries=[], seen={}, missed=[])
            visits.append(survey)
            pending = "scout"
            continue
        if tag == "sight":
            assert j and stream[j-1][1] == "sightjoin"
            continue
        assert not pending and len(v) == 6 and flag(v[3]) == (survey is not None)
        sight = stream[j+1] if j+1 < len(stream) else []
        assert len(sight) == 12 and sight[1:3] == ["sight", v[2]] and sight[8] == v[4]
        keys, reasons = vector(v[5]), vector(sight[10])
        assert len(keys) == len(reasons) == int(v[4])
        assert sight[11] in ("scout", "round") and flag(sight[9]) == ("best" in reasons)
        record = dict(ms=int(v[0]), kind=sight[11], point=list(map(int, sight[3:7])),
                      excluded=Counter(), fromSurvey=[], unseenAtSurvey=0, ambiguous=0)
        queries.append(record)
        if survey is not None:
            survey["queries"].append(len(queries)-1)
            assert record["point"][0] == survey["at"][0]
        for key, reason in zip(keys, reasons):
            if reason != "best":
                record["excluded"][reason] += 1
            if not survey:
                assert key == "unknown"
                record["ambiguous"] += 1
                continue
            index = int(key)
            assert -1 <= index <= survey["samples"]
            if index == -1:
                record["ambiguous"] += 1
            elif not index:
                record["unseenAtSurvey"] += 1
            else:
                assert reason != "other"
                record["fromSurvey"].append([index, reason])
                survey["seen"].setdefault(index, Counter())[reason] += 1
    assert not pending
    for s in visits:
        s["missed"] = [k for k in range(1, s["samples"]+1) if k not in s["seen"]]
    return dict(visits=visits, queries=queries)


def checks(events):
    """Validate short-circuit order of native KeepGathering and record only its tested operands."""
    prefix = ("nonGatherer", "unstackable", "full", "loaded", "noTool", "reserve")
    tests = set(prefix) | {"replacement", "value", "otherFull", "enough", "localBid", "continue", "gatherContinue"}
    kept, group = [], []
    for v in events:
        if v[1] != "fieldtrace" or v[3] not in tests:
            continue
        group.append(v)
        if v[3] not in ("continue", "gatherContinue"):
            continue
        assert group[0][3] == "nonGatherer"
        record = dict(ms=int(group[0][0]), kind=v[3], tested=[], prices=[], result=flag(v[4]), blocked=None)
        index = 0
        while index < len(group)-1:
            value = group[index]
            name = value[3]
            assert not record["blocked"]
            if index < len(prefix):
                assert name == prefix[index]
            elif index == len(prefix):
                assert name == "replacement"
            else:
                assert name in ("value", "otherFull", "enough", "localBid")
                if name == "otherFull":
                    assert group[index-1][3] == "value"
                if name == "enough":
                    assert group[index-1][3] == "otherFull"
                if name == "value":
                    assert group[index+1][3] == "otherFull"
            record["tested"].append(name)
            if name in ("value", "replacement"):
                record["prices"].append([name, int(value[4]), int(value[5])])
            elif flag(value[4]):
                record["blocked"] = name
            index += 1
        for k, name in enumerate(record["tested"]):
            if k > len(prefix) and name == "otherFull" and not flag(group[k][4]):
                assert record["tested"][k+1] == "enough"
            if name == "localBid":
                assert all(n == "localBid" for n in record["tested"][k:])
        assert record["result"] == (record["blocked"] is None)
        if record["result"]:
            assert index >= len(prefix)+1
        kept.append(record)
        group = []
    assert not group
    return kept


def scans(stream):
    """Recover scan slices without using a change of coordinates or an alternate as proof of completion."""
    result, part, active = [], None, None
    outside = []
    for i, event in enumerate(stream):
        ms, tag = int(event[0]), event[1]
        if tag == "bid":
            if active and active["work"] == "Deliver" and "match" not in active:
                active["quotes"].append(event[3:])
            else:
                outside.append(event[3:])
            continue
        if tag not in ("fieldtrace", "act"):
            continue
        stage = event[3] if tag == "fieldtrace" else "act"
        if stage == "scan":
            assert active is None and len(event) == 11
            _, _, _, _, choice, work, use, slices, limit, prospecting, known = event
            active = dict(row=i, ms=ms, choice=int(choice), work=work, use=use, start=int(slices),
                          limit=int(limit), prospecting=flag(prospecting), known=flag(known), buyers=[], quotes=[])
            assert 0 <= active["start"] < active["limit"] <= 64
            if active["start"] == 0:
                part = dict(ms=ms, choice=int(choice), work=work, use=use, attempts=[], result="open")
                result.append(part)
            assert part and part["choice"] == int(choice) and part["work"] == work and part["use"] == use
            if part["attempts"]:
                prev = part["attempts"][-1]
                assert prev["slices"] + 1 == active["start"] and not prev["finished"]
            part["attempts"].append(active)
        elif stage == "buyer":
            choice, vendor, special, serial, item, answer = event[4:]
            accepted = flag(answer)
            has = int(serial) > 0
            assert has == (item != "-")
            assert (not accepted or has) and (not has or accepted or (
                item == "IronIngot" and not flag(special) and choice == "0"))
            if active and "match" not in active:
                assert active["work"] == "Deliver" and int(choice) == active["choice"]
                if has:
                    assert active["quotes"] and active["quotes"][-1][0] == vendor
                    assert active["quotes"][-1][2:4] == [serial, item] and int(active["quotes"][-1][5]) > 0
                active["buyers"].append([int(vendor), flag(special), int(serial), item, accepted])
        elif stage == "match":
            assert active is not None and "match" not in active
            match, slices, finished = event[4:]
            active.update(match=flag(match), slices=int(slices), finished=flag(finished))
            assert active["start"] <= active["slices"] < active["limit"]
            if active["work"] == "Deliver":
                assert active["slices"]-active["start"] < 4 and active["limit"] == 64
                assert active["match"] == any(b[-1] for b in active["buyers"])
                assert {int(q[0]) for q in active["quotes"]} <= {b[0] for b in active["buyers"]}
        elif stage == "closure":
            assert active is not None and "match" in active and part["result"] == "open"
            choice, work, use, slices, limit, finished, none, prospecting = event[4:]
            assert (int(choice), work, use, flag(finished), flag(prospecting)) == (
                active["choice"], active["work"], active["use"], active["finished"], active["prospecting"])
            # The outer increment short circuits when Finished. A smaller cap can follow an unsuitable stop.
            assert int(slices) == active["slices"] + (not active["finished"])
            assert 0 < int(limit) <= active["limit"] and (active["finished"] or int(slices) >= int(limit))
            assert flag(none) or active["prospecting"]
            part.update(result="finished" if active["finished"] else "limited", end=ms, exitRow=i,
                        cap=int(limit), slices=int(slices), noTarget=flag(none), prospecting=active["prospecting"])
        elif stage == "act" and active:
            assert "match" in active
            if active["match"] and part["result"] == "open":
                part["hadMatch"] = True
            active = None
    assert active is None
    for p in result:
        if p.get("hadMatch") and p["result"] == "open":
            p["result"] = "observed match"
    return result, outside


def alternatives(stream, episodes):
    """Count a pair only for an observed first closure followed by a fresh Deliver on the same lot."""
    from check_fallback import delivery
    attempts, other, unmatched = delivery(stream)
    for attempt in attempts:
        pos = attempt["row"]
        stock = next((s for s in reversed(stream[:pos]) if s[1] in ("act", "purpose") or
                      (s[1] == "fieldtrace" and s[3] == "parcel")), None)
        if stock and stock[1] == "fieldtrace" and int(stock[5]) > 0 and stock[4] == str(attempt["choice"]):
            attempt["stock"] = stock[5:]
        if attempt["end"] == "alternate":
            relevant = [a for a in episodes if a["work"] == "Deliver" and
                        pos < a.get("exitRow", -1) < attempt["last"]]
            if relevant:
                a, = relevant
                assert a["choice"] == attempt["choice"] and a["noTarget"]
                attempt["exit"] = a["result"]
                attempt["buyers"] = [r[0] for call in a["attempts"] for r in call["buyers"]]
                attempt["accepted"] = [r[0] for call in a["attempts"] for r in call["buyers"] if r[-1]]
    pairs = []
    for u, v in zip(attempts, attempts[1:]):
        if u.get("following") != 1 or u["choice"] or v["choice"] != 1:
            continue
        if not u.get("exit") or not u.get("stock") or u["stock"] != v.get("stock"):
            continue
        if any(u["last"] < n < v["row"] for n, *_ in other):
            continue
        p = dict(stock=u["stock"], starts=[u["start"], v["start"]], primary=u["exit"],
                 secondary=v.get("exit", v["end"]), scope="unresolved")
        if u["buyers"] and v.get("buyers") and u["counters"] and v["counters"]:
            old, new = set(u["buyers"]), set(v["buyers"])
            p.update(scope="changed" if old != new else "same", added=sorted(new-old), removed=sorted(old-new),
                     first=len(old), second=len(new), sameOrder=u["buyers"] == v["buyers"],
                     sameQuotes=u["counters"] == v["counters"], accepted=[u["accepted"], v["accepted"]])
        pairs.append(p)
    return dict(attempts=attempts, pairs=pairs, unmatched=len(unmatched))


def purchases(stream):
    """The order may be prepared then refused by the ledger. Require a matched physical transfer."""
    expected = [("rowMissing", False), ("admitted", True), ("customer", True), ("line", None),
                ("lineChanged", False), ("priceChanged", False), ("cost", True), ("belowReserve", False),
                ("added", True), ("prepared", True), ("noGoods", False), ("customerAgain", True),
                ("reserveAgain", False), ("completed", True), ("bought", None)]
    names = {k for k, _ in expected}
    current, attempts = None, []
    for r in stream:
        if current and r[1] in ("act", "purpose"):
            assert current["status"] != "paid"
            current = None
        if r[1] == "cash" and r[4] in ("Practice", "Purchase", "Meal", "Training"):
            # An offer or a different executor may also be paid. Attribute only inside this invocation.
            if current is not None and current["status"] in ("open", "rejected"):
                current["money"].append(r[3:])
                if r[3] == "after":
                    current["status"] = "paid"
                elif r[3] == "refused":
                    current["status"] = "refused"
        if r[1] != "fieldtrace":
            continue
        key = r[3]
        if key == "checkout":
            current = dict(ms=int(r[0]), purpose=r[4], units=int(r[5]), gates=[], status="open", money=[])
            attempts.append(current)
        elif key in names:
            assert current and current["status"] in ("open", "paid")
            label, ok = expected[len(current["gates"])]
            assert label == key
            current["gates"].append(key)
            if key == "line":
                current.update(shop=int(r[4]), product=r[5], price=int(r[6]))
            elif key == "bought":
                cost, item, kind, amount = r[4:]
                assert current["status"] == "paid" and int(cost) == current["price"] * current["units"]
                assert current["product"] == kind
                before, after = current["money"]
                assert before[0] == "before" and after[0] == "after"
                assert before[1:8] == after[1:8] == [current["purpose"], str(current["shop"]), item, kind,
                                                       str(current["units"]), cost, "0"]
                assert sum(map(int, before[8:10])) - sum(map(int, after[8:10])) == int(cost)
                assert after[11] == "True"
                current.update(status="settled", item=int(item), amount=int(amount), total=int(cost))
            elif flag(r[4]) != ok:
                current.update(status="rejected", blocked=key)
    for attempt in attempts:
        assert attempt["status"] != "paid"
        if attempt["status"] == "open":
            attempt["status"] = "unresolved"
            attempt["after"] = attempt["gates"][-1] if attempt["gates"] else "entry"
    return attempts


def examine(boot, worker, traveler):
    stream = rows(boot)
    own = [e for e in stream if e[2] == str(worker)]
    refs = {}
    for v in stream:
        if v[1] != "fieldtrace":
            continue
        if v[3] == "reference":
            assert v[2] == "0" and 0 < int(v[5]) < refs.get(v[4], 2**31)
            refs[v[4]] = int(v[5])
        else:
            assert int(v[2]) == worker
    periods, outside = scans(own)
    guards = checks(own)
    actions = purchases(own)
    alts = alternatives(own, periods)
    diagnosis = Counter()
    for entry in guards:
        diagnosis[entry["blocked"] or "continue"] += 1
    observed = Counter(v[3]+"/"+v[4] for v in own if v[1] == "fieldtrace" and
                       v[3] in ("ore", "miningToolMissing", "timberToolMissing", "gatherLoaded", "gatherToolMissing"))
    delivered = Counter(p["work"]+"/"+p["result"] for p in periods)
    travel = hunting(stream, traveler)
    # An exit at a true lack of resources is not the same as an order declined at a counter.
    targets = [(i, v) for i, v in enumerate(own) if v[1:2] == ["reason"] and v[3] == "no-prospect"]
    reasons = Counter()
    for i, v in targets:
        if v[4] == "changed":
            reasons[v[4]] += 1
            continue
        valid = [p for p in periods if p.get("exitRow", len(own)) < i and p.get("prospecting")]
        assert valid and valid[-1]["work"] in ("Mine", "Timber")
        last = valid[-1]
        assert not any(s[1] == "act" for s in own[last["exitRow"]:i])
        assert v[4] == ("exhausted" if last["result"] == "finished" else "limit")
        assert "noticeRow" not in last
        last["noticeRow"] = i
        reasons[v[4]] += 1
    assert all("noticeRow" in p for p in periods if p.get("prospecting"))
    return dict(index=boot["index"], references=refs, gates=observed, blocks=diagnosis, purchases=actions,
                prospect=reasons, scans=delivered, alternatives=alts, outsideQuotes=len(outside), hunt=travel,
                episodes=periods, evaluated=guards)


def review(data):
    assert data["args"].get("field_trace") and data["journey"].get("field") and data["args"]["district"]
    assert not data.get("choices") and not data["args"]["pair_work"]
    base = check_journey.analyze(data)
    result = dict(label=base["label"], complete=base["ended"], gaps=base["gaps"], starts=base.get("admissions"),
                  missing=base["missingStarts"], boots=[])
    if base["missingStarts"] or not base["ended"]:
        return result
    assert not result["gaps"]
    for b in data["boots"]:
        result["boots"].append(examine(b, base["admissions"]["lw-0"], base["admissions"]["lw-3"]))
    return result


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        report = review(read(filename))
        print(json.dumps(report, indent=2))
        assert report["complete"] and not report["missing"] and not report["gaps"]
