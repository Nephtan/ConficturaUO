"""Distinguish the resident's existing rolling limits from a lack of iron, a price veto or a checkout failure."""
from collections import Counter
import json
from pathlib import Path
import sys

from check_chain import leg, moves
from check_scale import read
from check_town import bill, row
from check_work_pair import rows


def terms():
    root = Path(__file__).resolve().parents[2]
    path = root/"Data/Scripts/Custom/Shardfolk/TradeBook.cs"
    text = path.read_text("utf-8-sig")
    for clause in ("private const long Retention = 2 * Hour;", "internal const int TrainingLimit = 60;",
                   "training + gold <= TrainingLimit", "practice + training + gold <= m_Terms.Practice",
                   "return now - Retention;", "Fold(person, RetainedAfter(now));", "training += row.Gold;"):
        assert clause in text
    values = (root/"Data/Shardfolk/Commerce.cfg").read_text("utf-8-sig").splitlines()
    assert "Practice|500" in values and "Trade|100000|400000" in values


def reconstruct(data):
    """Restricted to a whole fresh cohort whose entire observed window fits in one hour."""
    assert data["success"] and data["args"]["journey"] and data["args"]["people"] == 4
    stamps, entries, seen = [], [], {}
    for b in data["boots"]:
        stream = rows(b)
        stamps.extend(int(v[3]) for v in stream if v[1] == "stamp")
        if not b["save"]:
            continue
        errors = []
        entries.extend((b["index"], *m) for m in moves(stream, errors))
        assert not errors
        for v in stream:
            if v[1] == "bill":
                x = row(bill, v)
                key = x["id"], x["index"]
                assert x["state"] == "Settled"
                assert dict(seen.setdefault(key, x), ms=x["ms"]) == x
    assert max(stamps)-min(stamps) < 3600*10**7
    assert all(min(stamps) <= x["utc"] <= max(stamps) for x in seen.values())
    outlay, practice, total = Counter(), Counter(), Counter()
    accepted = Counter()
    cases = []
    for boot, line, ok, movement, room, count in entries:
        who, kind, amount = line["id"], line["kind"], line["gold"]
        if kind == "Training":
            remaining = 60-outlay[who]
            outcome = ("beyondTrainingCap" if amount > remaining else
                       "beyondPracticeCap" if practice[who]+outlay[who]+amount > 500 else "withinPersonalCaps")
            cases.append(dict(boot=boot, actor=who, ms=line["ms"], counter=line["counterparty"], item=line["item"],
                              product=line["product"], units=line["units"], cost=amount, actorSpent=outlay[who],
                              priorPractice=practice[who], purse=line["pack"], held=line["bank"],
                              shelfChange=movement, result=ok, reason=outcome))
            if ok:
                assert outcome == "withinPersonalCaps" and movement == -line["units"]
                outlay[who] += amount
        if ok:
            if kind == "Practice" or kind == "Listing":
                practice[who] += amount
            accepted[leg(line)] += 1
            total[kind] += amount
    # A strict upper bound includes all four grants and both legs of all transfers.
    # This diagnostic makes no inference about a different population or a prior hidden budget.
    assert len({x["id"] for x in seen.values()}) == 4
    for item in seen.values():
        if item["kind"] == "Training":
            assert accepted[leg(item)] == 1
    assert Counter(leg(x) for x in seen.values() if x["kind"] == "Training") == Counter(
        leg(v) for _, v, ok, *_ in entries if v["kind"] == "Training" and ok)
    ceiling = sum(x["gold"] for x in seen.values()) + max([x["cost"] for x in cases]+[0])
    assert ceiling < 100000
    return dict(ceiling=ceiling, distinctBills=len(seen), outlay=outlay, totals=total, cases=cases,
                refused=Counter(x["reason"] for x in cases if not x["result"]))


if __name__ == "__main__":
    assert __debug__
    terms()
    for arg in sys.argv[1:]:
        print(json.dumps(reconstruct(read(arg))))
