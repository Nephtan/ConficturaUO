"""Independently reconstruct ordinary initialization rolls and real custody across two save generations."""
from collections import Counter
import sys
from check_progression import frames
from check_scale import read


def property_cuts(b):
    records, events = [], []
    seen = set()
    for line in b["property"]:
        r = line.split("\t")
        if r[0] == "bank":
            assert int(r[1]) == len(records)+1
            assert not records or records[-1]["utc"] <= int(r[2])
            body = int(r[3])
            assert len(r) == 9
            bank, count, pack, units = map(int, r[5:])
            record = dict(utc=int(r[2]), actor=body, phase=r[4], bank=bank, n=count, pack=pack, units=units,
                          children={})
            records.append(record)
            seen = {pack, bank} - {-1}
        elif r[0] == "child":
            assert len(r) == 7 and int(r[1]) == len(records)
            parent, item = map(int, r[2:4])
            assert parent in seen and item not in seen and int(r[5]) > 0
            records[-1]["children"][item] = parent, r[4], int(r[5]), int(r[6])
            seen.add(item)
        else:
            assert len(r) == 10 and r[0] in ("add", "remove") and int(r[1]) == len(records)
            assert r[6] == "True" and r[7] == str(r[0] == "add")
            events.append(r)
    for record in records:
        inputs = Counter(v[0] for v in record["children"].values())
        for key, count in (("bank", "n"), ("pack", "units")):
            k = record[key]
            assert record[count] == (-1 if k == -1 else inputs[k])
    return records, events


def custody(boots):
    original = {}
    for i, b in enumerate(boots):
        records, events = property_cuts(b)
        start = frames([r.split("\t") for r in b["progression"]])["started"]
        roster = {v["body"] for v in start.values()}
        player = start[-1]["body"]
        if i == 0:
            assert len(events) == len(roster) == 13
            for event in events:
                assert event[0] == "add" and event[5] == "0"
                actor, bank = map(int, event[3:5])
                assert actor not in original and actor in roster
                original[actor] = bank, None
            assert len(set(original.values())) == 13
        else:
            assert not events
        seen = Counter()
        for r in records:
            actor = r["actor"]
            seen[actor] += 1
            assert r["bank"] == original[actor][0] and r["pack"] == -1
            if actor == player:
                (item, details), = r["children"].items()
                assert details == (r["bank"], "Bandage", 3, 0)
                if not i and seen[actor] == 1:
                    original[actor] = r["bank"], item
                assert item == original[actor][1]
            else:
                assert not r["children"]
        assert seen == Counter({n:len(b["rows"])+int(i < 2) for n in roster})
        print("protected property", i, len(records), "verified cuts")


def check(data, fixed):
    assert data["success"] and data["args"]["probe"] == "Progression"
    boots = data["boots"]
    custody(boots)
    rows = [row.split("\t") for row in boots[0]["progression"]]
    admitted = frames(rows)["entry"]
    calls = [r for r in rows if r[0] == "birth"]
    direct = "birthSite" in data["probes"]
    assert direct or not fixed
    assert sum(r[0] == "edge" for r in rows) == (24 if direct else 0)
    assert len(calls) == 4*len(admitted)
    assert not any(t.startswith("birth\t") for b in boots[1:] for t in b["progression"])
    counts = Counter()
    for slot, v in admitted.items():
        actor = [r for r in calls if int(r[1]) == v["body"]]
        assert len(actor) == 4
        total = med = focus = 0
        for i, r in enumerate(actor):
            assert len(r) == 17 + direct
            assert r[2:9] == [str(slot < 0), str(slot >= 0), str(i >= 2), "0", "2", "0", "2"]
            counts["ctor on stack", r[13]] += 1
            assert r[14:16] == ["True", "False"] and int(r[16]) > 0
            if direct:
                assert r[17] == str(slot >= 0)
            a, b, m, f = map(int, r[9:13])
            assert a == total and b == m+f
            if fixed and slot >= 0:
                assert b == m == f == 0
            else:
                assert 1 <= f-focus <= 4 and (1 <= m-med <= 4 if i >= 2 else m == med)
            total, med, focus = b, m, f
        if direct and slot >= 0:
            n = rows.index(actor[0])
            assert rows[n-1] == ["edge", str(v["body"]), "True", "0"]
            assert rows[n:n+4] == actor and rows[n+4] == ["edge", str(v["body"]), "False", str(total)]
        skills = v["vector"]
        planned = skills[25][0] - 40 if v["job"] == "Mage" else med
        assert skills[46][0] == planned and skills[50][0] == focus
        group = "control" if slot == -1 else "resident"
        counts[group, "med"] += med
        counts[group, "focus"] += focus
        counts[group, "callbacks"] += len(actor)
        if v["job"] == "Mage":
            print("mage", slot, "Magery/Meditation", skills[25][0], planned)
    print("before template, tenths", counts)
    if not direct:
        raise AssertionError("Missing direct constructor markers")


def pair(baseline, candidate):
    check(baseline, False)
    check(candidate, True)
    assert not baseline["edits"] and set(candidate["edits"]) == {
        "Data/Scripts/Custom/Shardfolk/ResidentMobile.cs", "Data/Scripts/System/Misc/CharacterCreation.cs"}
    assert baseline["dataTree"] == candidate["dataTree"]
    assert baseline["args"]["skill_locks"] and candidate["args"]["skill_locks"]
    for key in ("Progression", "Session", "BankWitness", "bankSite"):
        assert baseline["probes"][key] == candidate["probes"][key]

    def schedule(world):
        rows = [r.split("\t") for r in world["boots"][0]["progression"]]
        started = frames(rows)["entry"]
        identities = {v["body"]: k for k, v in started.items()}
        return [(identities[int(r[1])], tuple(r[2:9]), int(r[16])) for r in rows if r[0] == "birth"]

    old, new = schedule(baseline), schedule(candidate)
    assert old == new and len(old) == 52
    print("same timer starts, pools and intervals", Counter(r[-1] for r in new))


if __name__ == "__main__":
    assert len(sys.argv) >= 3 and sys.argv[1] in ("before", "after", "pair")
    if sys.argv[1] == "pair":
        pair(*[read(path) for path in sys.argv[2:]])
    else:
        for path in sys.argv[2:]:
            check(read(path), sys.argv[1] == "after")
