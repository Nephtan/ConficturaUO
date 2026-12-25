"""Account for four admitted starters, saved work, cold custody and the unsaved tail separately."""
from collections import Counter
import json
import sys

import check_journey as hunt
import check_field_trace as trace
import harvest
from check_cycle import samples, difference
from check_scale import read
from check_work_pair import rows
from market_window import manual_cut

roles = {
    "mixed": (("Miner", "-"), ("Crafter", "Tinkering"), ("Mage", "-"), ("Socialite", "-")),
    "timber": (("Miner", "Lumberjacking"), ("Crafter", "Carpentry"), ("Crafter", "Bowcraft"), ("Merchant", "-")),
}


def actor(events, who, cohort):
    own = [v for v in events if v[2] == str(who)]
    choices = Counter(v[3] for v in own if v[1] == "act")
    reports = [v for v in own if v[1] == "state"]
    assert reports and reports[0][3] == "opening"
    assert int(reports[-1][7]) == sum(choices.values())
    history = [(int(v[0]), v[3], int(v[4]), v[5]) for v in own if v[1] == "career"]
    assert all(result in ("True", "False") for _, _, _, result in history)
    assert all(value in cohort and value != who for _, tag, value, _ in history if tag == "spoken")
    replies = Counter(tag + "/" + result for _, tag, _, result in history)
    detail = [v for v in history if v[1].startswith(("song", "alms", "learned"))]
    debits = [v for _, tag, v, ok in detail if tag == "almsDebit" and ok == "True"]
    deposits = [v for _, tag, v, ok in detail if tag == "almsPacked" and ok == "True"]
    reports_ = [v for _, tag, v, ok in detail if tag == "almsReceived" and ok == "True"]
    primary = [v for v in own if v[1] == "primary"]
    return dict(actions=choices, first=int(reports[0][0]), last=int(reports[-1][0]),
                starts=Counter(v[4] for v in own if v[1] == "purpose" and v[6] == "False"),
                routes=Counter(v[3] for v in own if v[1] == "route"),
                field=Counter(v[3] for v in own if v[1] == "field"),
                output=Counter(v[4] for v in own if v[1] == "made"),
                calls=Counter(v[3]+"/"+v[7]+"/"+v[9] for v in primary),
                shops=len({v[4] for v in primary}), decisions=replies, detail=detail,
                alms=dict(debits=debits, deposits=deposits, remembered=reports_))


def cold(previous, opening):
    # ResidentMobile v0 reconstructs both planning fields at their defaults on every cold load.
    # Keep the exact change per person and reject nondefault openings, even if unchanged.
    delta = difference(previous, opening)
    transient = {}
    for who, after in opening["skills"].items():
        before = previous["skills"][who]
        old = (before["outings"], before["resting"])
        new = (after["outings"], after["resting"])
        if old != new:
            transient[who] = (old, new)
        if new != (0, "False"):
            delta["unreset"] = delta.get("unreset", 0)+1
    assert opening["skills"].keys() == previous["skills"].keys() == opening["people"].keys()
    invalid = any(v for k, v in delta.items() if k not in ("outings", "resting"))
    return delta, transient, invalid


def study(data):
    a = data["args"]
    assert a["careers"] and a["journey"] and a["continuity"] and a["field_trace"] and a["roster"] in roles
    assert a["cold"] and a["world"] == "frozen" and a["cpu"] == "dual" and a["arch"] == "x86"
    assert a["people"] == 4 and a["seconds"] == 480 and a["periods"] == 2 and a["slots"]
    assert not a["pair_work"] and not data.get("edits") and data["configuration"]
    assert data["journey"]["careers"] and a["district"] == data["journey"]["home"]["index"] == 14
    facet, x, y, z = data["journey"]["home"]["center"]
    assert (facet, x, y, z) == (1, 3010, 1010, 5)
    r = dict(label=a["label"], completed=data["success"], stop=data.get("stop"),
             roster=a["roster"], boots=[], gaps=[], missing=list(range(4)))
    if not data["boots"] or not data["boots"][0].get("town"):
        assert not data["success"]
        return r
    start = next(samples(rows(data["boots"][0])))["people"]
    ids = {v["request"]: who for who, v in start.items()}
    r["missing"] = [i for i in range(4) if "lw-"+str(i) not in ids]
    assert len(start) == len(ids) == 4-len(r["missing"])
    r["ids"] = ids
    if r["missing"]:
        assert not data["success"]
        return r
    for i, role in enumerate(roles[a["roster"]]):
        p = start[ids["lw-"+str(i)]]
        assert (p["job"], p["specialty"]) == role and p["facet"] == facet
        assert max(abs(p["x"]-x), abs(p["y"]-y)) <= 3
    mage = ids["lw-2"] if a["roster"] == "mixed" else None
    if data["success"]:
        assert [b["save"] for b in data["boots"]] == [True, True, True, False]
    previous = None
    for index, b in enumerate(data["boots"]):
        assert index == b["index"]
        stream = rows(b)
        period = dict(boot=index, saved=bool(b.get("pair")), actors={}, dropped=None)
        r["boots"].append(period)
        if not stream:
            assert not data["success"]
            r["gaps"].append([index, "no census"])
            continue
        flushes = [v for v in stream if v[1] == "flush"]
        period["dropped"] = max((int(v[2]) for v in flushes), default=None)
        period["to"] = int(flushes[-1][0]) if flushes else None
        if ("runtime" not in b or b.get("forced") or not flushes or flushes[-1][-1] != "True"):
            assert not data["success"]
            period["prefix"] = Counter(v[2] for v in stream if v[1] == "act")
            r["gaps"].append([index, "cut"])
            continue
        assert not period["dropped"] and sum(int(v[4]) for v in flushes) == len(b["ticks"])
        assert manual_cut(b) and all(not v["clients"] and not v["carry"] for v in b["rows"])
        census = list(samples(stream))
        assert [census[j]["mark"] for j in (0, -1)] == ["opening", "end"]
        assert all(p["people"].keys() == start.keys() for p in census)
        if previous:
            period["cold"], period["transient"], invalid = cold(previous, census[0])
            if invalid:
                r["gaps"].append([index, "cold", period["cold"]])
        previous = census[-1]
        for who in start:
            period["actors"][who] = actor(stream, who, start)
            alms = period["actors"][who]["alms"]
            if alms["debits"] != alms["deposits"] or alms["deposits"] != alms["remembered"]:
                r["gaps"].append([index, who, "alms", alms])
        assert all(int(v[2]) in start for v in stream if v[1] in ("act", "career", "purpose"))
        period["outings"], leaks = hunt.reach(b, True)
        assert not leaks
        material, _, _ = harvest.account(stream)
        period["harvest"] = material
        if material["gaps"]:
            r["gaps"].append([index, "harvest", material["gaps"]])
        period["worker"] = trace.examine(b, ids["lw-0"], mage)
        if mage is None:
            assert not any(v[1] in hunt.labels for v in stream)
        else:
            current = hunt.observed(b, mage, mage=True)
            if current["unanswered"]:
                r["gaps"].append([index, "mage", current["unanswered"]])
            period["hunter"] = current
    r["accounts"], gaps = hunt.outcomes(data, start)
    r["gaps"].extend(gaps)
    return r


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        result = study(read(filename))
        print(json.dumps(result))
        assert result["completed"] and not result["missing"] and not result["gaps"]
