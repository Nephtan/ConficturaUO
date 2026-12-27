"""Closed Umbra receipt or offline pressure checks. No launch path."""
from copy import deepcopy
from collections import Counter
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import lab
import umbra
from check_mining_stop import rising
from check_scale import read


def windows(boot):
    keys = ("-", "waiting", "routes", "reserved")
    expected = [(stride, start+4*stride, keys[i], vals) for stride, start, i, vals
                in rising(boot["queues"], (1, 2, 3))]
    expected += [(stride, start+4*stride, i, vals) for stride, start, i, vals
                 in rising(boot["rows"], ("queue", "handles"))]
    assert sorted(expected) == sorted((s["stride"], s["end"], s["metric"], s["values"])
                                      for s in umbra.alarms(boot))
    return expected


def controls():
    old = umbra.reference()
    assert windows(old["boots"][1]) == [(1, 7, "reserved", [0, 1, 2, 3, 4])]
    assert not windows(old["boots"][0])
    args = umbra.options(old)
    assert {k for k in args if args[k] != old["args"][k]} == {
        "label", "roster", "periods", "pair_work", "common", "prepared_window", "return_window"}
    assert not any(args[k] for k in ("pair_work", "prepared_window", "return_window", "common"))
    assert args["seconds"] == 480 and args["people"] == 4 and args["continuity"]
    s = umbra.session((lab.here / "Session.cs.txt").read_text("utf-8-sig"))
    t = umbra.town((lab.here / "Town.cs.txt").read_text("utf-8-sig"),
                   (lab.here / "ReservationProbe.cs.txt").read_text("utf-8-sig"))
    assert s.index("UmbraGuard.Record") < s.index("UmbraGuard.BeforeWrite") < s.index("World.Save(")
    assert s.index('Report("end")') < s.index('Write("save")') < s.index('Report("saved")')
    assert "PreparedWalks" not in t and "ActorRoutine.Planning" not in t
    assert '\"Miner\", \"blacksmith\", \"tailor\", \"tinker\",' in t and t.count("UmbraGuard.Census(") == 1
    # Force a complete read after a crossing has already fallen away, plus an end-only crossing.
    lab.native_control = False
    with TemporaryDirectory(dir=lab.scratch) as home:
        lab.stage = p = Path(home)
        (p / "locked.tsv").write_text(str(old["locked"]))
        meta = dict(args=args, umbra={}, addressLimit=old["addressLimit"])
        tested = 0
        for name in ("queue", "handles", "waiting", "routes", "reserved"):
            for stride in (1, 3):
                for tail in (0, 1):
                    size = 1 + 4*stride + tail
                    proc = [dict(old["boots"][0]["rows"][1], ms=(i+1)*5000,
                                 kind="pulse" if i+1 < size else "end") for i in range(size)]
                    counters = [[r["ms"], 0, 0, 0] for r in proc]
                    for i in range(5):
                        if name in ("queue", "handles"):
                            proc[i*stride][name] = i
                        else:
                            counters[i*stride][("waiting", "routes", "reserved").index(name)+1] = i
                    # Keep unrelated process fields constant in the manufactured series.
                    for i, r in enumerate(proc):
                        for field in ("queue", "handles"):
                            if name == field and (i % stride or i > 4*stride):
                                r[field] = 0
                    assert windows(dict(rows=proc, queues=counters)) == [(stride, 4*stride, name, list(range(5)))]
                    (p / "counts.tsv").write_text("".join("\t".join(str(r[k]) for k in lab.fields)+"\n" for r in proc))
                    (p / "queues.tsv").write_text("".join("\t".join(map(str, v))+"\n" for v in counters))
                    try:
                        lab.pressure(meta, {"index": 1}, p)
                    except RuntimeError as ex:
                        assert str(ex) == "Growth of " + name
                        tested += 1
                    else:
                        raise AssertionError("Missed completed ramp")
        assert tested == 20
        first = deepcopy(old["boots"][0])
        assert not list(umbra.alarms(first))
        for key, series in (("counts", ["\t".join(str(r[k]) for k in lab.fields) for r in first["rows"]]),
                            ("queues", ["\t".join(map(str, r)) for r in first["queues"]])):
            (p / (key+".tsv")).write_text("\n".join(series)+"\n")
        assert lab.pressure(meta, {"index": 0}, p) == first["rows"]
    print("lw294 crossing preserved, 20/20 host catches on both strides, quiet control retained")


def inspect(d):
    ref = umbra.reference()
    assert d["args"] == umbra.options(ref) and d["head"] == d["source"] and not d["edits"]
    trace = d["umbra"]
    assert trace["origin"] == umbra.REFERENCE and trace["roster"] == umbra.JOBS
    assert "workPair" not in d and "nativeGate" not in d and "window" not in d
    assert all(d[k] == umbra.expected(ref, k) for k in umbra.LOCK if k != "probes")
    for key in ("Session", "Town"):
        assert trace["LW"+key] == [ref["probes"][key], d["probes"][key]]
    assert trace["StandingSpots"][0] == ref["journey"]["StandingSpots"][1]
    assert all(trace[k][1] == v for k, v in umbra.STAGED.items()) and d["probes"]["UmbraGuard"] == umbra.GUARD
    assert {k: v for k, v in d["probes"].items() if k not in ("Session", "Town", "UmbraGuard")} == {
        k: v for k, v in ref["probes"].items() if k not in ("Session", "Town")}
    assert d["input"] == ref["input"] and len(d["boots"]) <= 3
    for i, b in enumerate(d["boots"]):
        assert b["index"] == i and b["workSeconds"] == (6, 480, 8)[i] and b["save"] == (i < 2)
        assert not b["prepared"] and b["gapCut"] == 0 and b["termsHeld"] == 2
        assert all(b[k] for k in ("access", "ask", "work_first", "paid_unit", "remnant", "defer"))
        clean = "verified" in b
        alarms = windows(b)
        seen = umbra.evidence(lab, b, clean)
        if clean:
            assert not alarms and seen == b["verified"]
        else:
            assert not d["success"] and i == len(d["boots"])-1 and not trace["custodyCredit"]
        print("boot", i, seen, "alarm", alarms, "save returned", b["writeReturned"])
    if d["success"]:
        assert len(d["boots"]) == 3 and trace["workClean"] and trace["coldFiles"] == 66
        assert all("verified" in b for b in d["boots"])
        assert d["boots"][1]["previous"] == d["boots"][2]["previous"] == d["boots"][0]["pair"]
        for b in d["boots"][:2]:
            umbra.mining_generation(d, b)
        umbra.replay(d["boots"][:2])
        for left, right in zip(d["boots"], d["boots"][1:]):
            a, b = umbra.frames(left)[1], umbra.frames(right)[0]
            assert umbra.identity(a) == umbra.identity(b)
            assert umbra.difference(a, b) == right["coldDelta"]
        outcomes(d)


def outcomes(d):
    """Reconcile this closed life. Do not include work done by the cold reader."""
    from check_chain import moves, signed
    from check_cycle import mining
    from check_offers import book, outcome
    from check_trade_audit import inspect as counter_visits
    from check_walks import period
    from ore_banks import bank_cuts
    admission, work, cold = d["boots"]
    assert d["head"] == "ee914f332259b777e164fa904bf4a67b66b94c9d"
    clocks = {}
    visits = [counter_visits(b, clocks, umbra.roles(d), True) for b in d["boots"]]
    assert len(clocks) == 128 and not any(r["changed"] for v in visits for r in v["contacts"])
    assert bank_cuts(d) == {"withdrawals": 36}
    assert umbra.replay([admission]) == {}
    assert len(umbra.replay([admission, work])) == 35
    first = umbra.frames(cold)[0]
    items = umbra.rows(work)
    walking = period(items, True)
    print("Movement", dict(walking["totals"]))
    assert walking["polls"] == 94 and walking["totals"]["verified"] == 1468

    def events(tag, who):
        return [r for r in items if r[1:3] == [tag, str(who)]]

    # Reverse through the saved ledger from liquid custody, excluding the four grants.
    for who, expected in ((521, 17), (530, -72), (542, 0), (547, -67)):
        ticket = work["book"]["people"][str(who)]
        assert not ticket["total"]
        cash, bank = [first["people"][who][k] for k in ("cash", "bank")]
        change = Counter()
        for ident, kind, other, serial, units, gold, tax, utc in reversed(ticket["live"]):
            assert not tax
            change[kind] += gold
            if kind == "Deposit":
                bank -= gold
                cash += gold
            else:
                cash -= signed(kind, gold)
            assert min(cash, bank) >= 0
        assert cash == bank == 0 and change["Grant"] == 1000
        assert sum(signed(k, g) for k, g in change.items() if k != "Grant") == expected
        print(who, "net", expected, dict(change))

    gaps = []
    calls = list(moves(items, gaps, True))
    assert not gaps
    retail = [r for r, paid, *rest in calls if paid and r["kind"] == "Training"]
    assert len(retail) == 16 and all(r["counterparty"] == 65610 and r["product"] == "IronIngot" and
                                     r["gold"] == 5*r["units"] for r in retail)
    # Each checkout snapshots other lines too, even the spike recovery and tongs purchase.
    # Rebuild the iron shelf from 19 actual changes, then compare to every snapshot.
    level = 65
    changes = []
    for ticket, ok, delta, room, n in calls:
        if ticket["counterparty"] != 65610 or ticket["product"] != "IronIngot":
            continue
        assert room == 65-level and n == 1
        assert delta == (ticket["units"] * (1 if ticket["kind"] == "Sale" else -1) if ok else 0)
        level += delta
        if delta:
            changes.append(level)
    assert changes == [62, 59, 58, 57, 56, 55, 54, 53, 52, 51, 50, 49, 48, 45, 44, 54, 61, 58, 60]
    discharge = iter(changes)
    level = 65
    changing = False
    for r in items:
        if r[1] == "cash" and r[3] == "before":
            changing = r[5] == "65610" and r[7] == "IronIngot"
        if r[1] == "cash" and r[3] == "after" and changing:
            level = next(discharge)
        if r[1] == "shelf" and r[4] == "65610" and r[7] == "IronIngot":
            assert r[10:13] == [str(level), "65", "5"]
    assert level == 60 and next(discharge, None) is None
    assert [(r["ms"], r["gold"]) for r, paid, *rest in calls if not paid] == [(236706, 15), (388428, 5)]
    m = mining(d)
    assert not m["gaps"] and len(m["tools"]) == 1 and m["tools"][0]["left"] == 22
    assert (m["charged"], m["chargesInSales"]) == (28, 24) and m["statements"][-1]["netEarned"] == 17
    assert all(s["traced"] for s in m["sales"])
    assert [(s["units"], s["gold"], s["fill"]) for s in m["sales"]] == [
        (10, 10, 10), (7, 7, 7), (2, 2, 2), (10, 10, None)]
    print("Miner sales", [(s["at"], s["item"], s["buyer"], s["units"], s["wear"]) for s in m["sales"]])

    lots, limit, stamp = book(work)
    assert [r["item"] for r in lots] == [1073770517, 1073771414]
    for r in lots:
        result = outcome(r, limit, stamp)
        print(r["item"], "post-protection upper bound ms", result["eligibleCeilingMs"])
        for who in (530, 547):
            contacts = [v for v in r["events"] if v["buyer"] == who and v["stage"] == "compare"]
            ages = [(v["clock"]-r["opened"])/10**7 for v in contacts]
            print(who, "compare ages", ages)
            assert len([x for x in ages if 60 <= x < 300]) == (2 if who == 530 and r is lots[0] else 0)
            if who == 547:
                assert not contacts
    assert stamp - lots[1]["opened"] == 610268399 and not lots[1]["deals"]
    assert [v["phase"] for v in lots[0]["deals"]] == ["before", "paid"]
    assert [r[8:] for r in events("direct", 530)] == [
        ["before", "False", "True", "915", "988"], ["paid", "True", "False", "905", "998"]]
    assert [r[4:11] for r in items if r[1] == "bill" and r[7] == "1073770517"] == [
        ["Sale", "Settled", "530", "1073770517", "10", "10", "0"],
        ["Listing", "Settled", "521", "1073770517", "10", "10", "0"]]
    tool = [r for r in events("shelf", 547) if r[7] == "TinkersTools" and r[4] == "65602"
            and r[5] == "1073758006"]
    assert [(r[3], r[10], r[12]) for r in tool] == [("before", "4", "7"), ("after", "3", "7")]
    assert first["assets"][lots[1]["item"]][:5] == ("521", "pack", "1073771414", "IronIngot", "8")

    # Pair each actual training input with its own debit and the tool charge. A logged
    # craft end alone cannot distinguish a finished item from a failed attempt.
    for who in (547, 530):
        lessons = [r for r in retail if r["id"] == who]
        recipes = events("recipe", who)
        assert len(recipes) == 2*len(work["book"]["people"][str(who)]["starts"])
        training = recipes[:2*len(lessons)]
        for purchase, begin, end in zip(lessons, training[::2], training[1::2], strict=True):
            assert purchase["ms"] <= int(begin[0]) < int(end[0]) and begin[3] == "try" and end[3] == "end"
            assert begin[4:6] == end[4:6] and int(begin[6])-int(end[6]) == 1
            assert begin[7:10] == list(map(str, (purchase["item"], purchase["units"], purchase["units"])))
            assert end[7:9] == begin[7:9] and end[9] == "0"
        assert len(lessons) == (12 if who == 547 else 4)
    assert Counter(v[4] for v in events("recipe", 547) if v[3] == "try") == {"SpoonLeft": 1, "MapmakersPen": 11}
    assert len(events("recipe", 547)) == 24 and all(v[7] == "Lesson" for v in events("made", 547))
    assert lots[0]["opened"] - max(work["book"]["people"]["547"]["starts"]) == 1387189898
    assert not any(r[1] == "retail" and r[3] == "SewingKit" for r in items)
    assert sum(r[3] == "no-tool-road" for r in events("notice", 542)) == 9 and not events("recipe", 542)
    assert Counter(r[-1] for r in events("primary", 542)) == {"0": 225}
    assert [v[4:7] for v in events("input", 530)[-4:]] == [
        ["1073770517", "IronIngot", "10"], ["1073770517", "IronIngot", "2"],
        ["1073770517", "IronIngot", "2"], ["1073778204", "IronIngot", "1"]]
    assert [v[3:6] for v in events("made", 530) if v[7] in ("Listing", "Craft", "Smelt")] == [
        ["1073770517", "IronIngot", "10"], ["1073775329", "WoodenKiteShield", "1"],
        ["1073778204", "IronIngot", "1"], ["1073778206", "Dagger", "1"]]
    assert [(r["item"], r["counterparty"], r["gold"], fill) for r, paid, fill, room, n in calls
            if paid and r["id"] == 530 and r["kind"] == "Sale"] == [(1073775329, 65609, 17, 0)]
    assert first["assets"][1073778206][:5] == ("530", "bank", "1073778206", "Dagger", "1")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("Use --controls or one retained receipt with assertions on")
    if sys.argv[1] == "--controls":
        controls()
    else:
        inspect(read(sys.argv[1]))
