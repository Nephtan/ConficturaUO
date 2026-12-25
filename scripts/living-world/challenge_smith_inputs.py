"""Challenge the smith results directly from custody, bills and the nearest event boundaries."""
from collections import Counter
from fractions import Fraction
import sys
from check_scale import read
from check_work_pair import rows
from check_smith_inputs import process


def independent(data, result):
    smith = str(result["smith"])
    miner = str(result["miner"])
    inputs, gross, outputs = Counter(), Counter(), Counter()
    # Reconstruct regular iron bought from the miner by matching bill, pack loss and shelf pair.
    seen, purchased = set(), {}
    for b in data["boots"]:
        i, events = b["index"], rows(b)
        if not b.get("pair"):
            continue
        for n, v in enumerate(events):
            who = v[2]
            if v[1] == "bill" and who in (smith, miner) and v[5] == "Settled":
                key = tuple([who]+v[4:])
                if key in seen:
                    continue
                seen.add(key)
                if who == miner and v[4] == "Sale" and v[6] != smith:
                    serial = v[7]
                    leg, = [r for r in events if r[1:8] == ["cash", miner, "before", "Sale", v[6], serial, "IronIngot"]]
                    assert leg[8:10] == v[8:10] and leg[13:15] == [v[8], "True"]
                    paid, = [r for r in events if r[1:7] == ["cash", miner, "after", "Sale", v[6], serial]]
                    assert paid[14] == "False" and int(paid[11])-int(leg[11]) == int(v[9])
                    lines = [r for r in events if r[1:3] == ["shelf", miner] and r[4:6] == [v[6], serial]
                             and r[7] == "IronIngot"]
                    before, after = lines
                    assert (before[3], after[3]) == ("before", "after")
                    assert before[4:10]+before[11:] == after[4:10]+after[11:]
                    assert (i, serial) not in purchased
                    purchased[i, serial] = int(v[8]), int(after[10])-int(before[10])
                if who == smith:
                    gross[v[4]] += int(v[9])
                    if v[4] in ("Recovery", "Sale"):
                        outputs[v[7]] += int(v[9])
            if v[1] == "made" and who == smith and v[4] == "IronIngot":
                inputs[v[7]] += int(v[5])
    assert gross["Sale"]+gross["Recovery"]-gross["Listing"]-gross["Training"]-gross["Practice"] == result["balance"]
    assert sum(r[0] for r in purchased.values()) == result["totals"]["npcIron"]
    assert sum(r[1] for r in purchased.values()) == result["totals"]["shelfUnits"]
    assert [inputs[k] for k in ("Smelt", "Lesson", "Listing")] == [
        result["acquired"][k] for k in ("own", "lesson", "peer")]
    assert sum(outputs.values()) == sum(r["paid"] or 0 for r in result["attempts"])
    assert all(outputs[str(a["output"])] == a["paid"] for a in result["attempts"] if a.get("paid"))
    # A second partition, starting from the actual ingredients in each end-to-start pair.
    origins = {}
    counted = Counter()
    for b in data["boots"]:
        if not b.get("pair"):
            continue
        actor = [v for v in rows(b) if v[2] == smith]
        skip = None
        for pos, v in enumerate(actor):
            if v[1] == "made" and v[4] == "IronIngot":
                origins[v[3]] = v[7]
            if v[1] != "recipe":
                continue
            snapshot = Counter()
            for entry in actor[pos+1:]:
                if entry[1] != "input":
                    break
                assert entry[3] == v[3] and entry[5] == "IronIngot"
                snapshot[origins[entry[4]]] += int(entry[6])
            if v[3] == "try":
                assert skip is None
                skip = snapshot, pos
            else:
                current, left = skip
                assert not (snapshot-current)
                used = current-snapshot
                results = [p for p in actor[left:pos] if p[1] == "made" and p[4] == v[4]]
                assert len(results) <= 1
                if v[4] == "Dagger" and results and outputs[results[0][3]]:
                    assert used == Counter(Smelt=3)
                    counted["soldDagger"] += 1
                if not results:
                    counted["failed"] += 1
                counted.update(used)
                skip = None
        assert skip is None
    assert counted["soldDagger"] == len(result["daggers"]) and counted["failed"] == result["failed"]
    assert all(counted[k] == result["consumed"][s] for k, s in (
        ("Smelt", "own"), ("Lesson", "lesson"), ("Listing", "peer")))
    # Recompute ore shrinkage from before/after mass and tool wear from checkout minus terminal uses.
    mass = {"6585": 4, "6584": 2, "6586": 2, "6583": 1}
    extracted = remaining = reduced = 0
    paid_tools = {}
    for b in data["boots"]:
        actor = [v for v in rows(b) if v[2] == smith]
        if not b.get("pair"):
            for v in actor[:next(i for i,v in enumerate(actor) if v[1] == "state" and v[3] != "opening")]:
                if v[1] != "asset":
                    continue
                if v[5] == "IronOre":
                    remaining += int(v[6])*mass[v[7]]
                if v[4] in paid_tools:
                    info = paid_tools[v[4]]
                    assert v[5] == info[0] and len(info) == 3
                    info.append(int(v[9]))
            continue
        for v in actor:
            if v[1] == "made" and v[4] == "IronOre":
                extracted += int(v[5])*mass[v[6]]
            if v[1] == "use" and v[3] == "ore":
                assert v[6] == "IronOre" and v[4] in ("before", "after")
                reduced += int(v[7])*mass[v[8]]*(1 if v[4] == "before" else -1)
            if v[1] == "cash" and v[3:5] == ["after", "Practice"]:
                assert v[6] not in paid_tools
                paid_tools[v[6]] = [v[7], int(v[9]), int(v[15])]
    assert extracted == reduced+remaining and inputs["Smelt"]*2 <= reduced
    assert result["halfIngots"] == {"issued": extracted, "left": remaining, "lost": reduced-2*inputs["Smelt"]}
    assert sum(v[1] for v in paid_tools.values()) == gross["Practice"]
    for item, (type_, cost, uses, left) in paid_tools.items():
        key = "tongs" if type_ == "Tongs" else "digging"
        assert result["basis"][key] == Fraction(cost*(uses-left), uses)
    assert len(paid_tools) == 2
    backtrack(data, result, paid_tools)
    print(result["world"], "smith gross", gross, "inputs", inputs, "used", counted,
          "NPC purchases", len(purchased), "positive shelf changes", [p for p in purchased.values() if p[1]])


def backtrack(data, result, paid_tools):
    # Work backwards from each specific ingot to its ore. Match the nearest earlier
    # creation of the proper type. A serial can refer to a different product after a save.
    actor = str(result["smith"])
    log = [v for b in data["boots"] if b.get("pair") for v in rows(b) if v[2] == actor]
    made = {int(v[3]): j for j, v in enumerate(log) if v[1] == "made" and v[4] == "IronIngot"}
    assert len(made) == sum(v[1] == "made" and v[4] == "IronIngot" for v in log)
    all_material = set()
    origins = {}
    for key, created in made.items():
        if log[created][7] != "Smelt":
            continue
        use = next(v for v in reversed(log[:created]) if v[1] == "use" and v[3] == "ore")
        assert use[4] == "before"
        want = {use[5]}
        taken, cost = set(), Fraction()
        for n in range(created-1, -1, -1):
            v = log[n]
            if v[1] == "combine" and v[3] in want:
                assert v[4] not in want
                want.add(v[4])
            if v[1] == "made" and v[4] == "IronOre" and v[3] in want:
                swing = next(t for t in log[n+1:] if t[1] == "swing")
                assert swing[10] == "False" and int(swing[4])-int(swing[5]) == 1
                _, price, charges, _ = paid_tools[swing[3]]
                cost += Fraction(price, charges)
                assert n not in all_material
                all_material.add(n)
                taken.add(int(v[3]))
                want.remove(v[3])
                if not want:
                    break
        assert not want
        origins[key] = taken, cost/int(log[created][5])
    for project in result["attempts"]:
        _, price, charges, _ = paid_tools[str(project["tool"])]
        total = Fraction(price, charges)
        for source, serial, units, amount, raw in project["inputs"]:
            production = log[made[serial]]
            if source == "own":
                taken, price = origins[serial]
                assert taken == set(raw) and len(taken) == len(raw)
            else:
                price = Fraction(int(production[8]), int(production[5]))
            assert units*price == amount
            total += units*price
        assert total == project["cost"]


def corruptions(data):
    # Delete or change one witness at a time. Never modify the original trial.
    count = 0
    boot, sale = next((b["index"], v[6]) for b in data["boots"] if b.get("pair")
                      for v in rows(b) if v[1:5] == ["cash", "521", "before", "Sale"] and v[7] == "IronIngot")
    for label, boot_id, tag, match, col in (
            ("tool", 1, "cash", lambda v: v[3:5] == ["after", "Practice"], 15),
            ("lesson", 1, "made", lambda v: v[4] == "IronIngot" and v[7] == "Lesson", 8),
            ("swing", 2, "swing", lambda v: v[10] == "False", 5),
            ("input", 2, "input", lambda v: v[3] == "try", 6),
            ("product", 2, "made", lambda v: v[4] == "Dagger", 9),
            ("bill", 2, "bill", lambda v: v[4] == "Sale" and v[6] != "521", 9),
            ("stock", boot, "shelf", lambda v: v[3] == "after" and v[5] == sale and v[7] == "IronIngot", 10),
            ("opening", 3, "asset", lambda v: v[5] == "Tongs", 9)):
        who = "521" if label == "stock" else "530"
        b = data["boots"][boot_id]
        raw = list(b["town"])
        i, record = next((i, v) for i,v in enumerate(rows(b)) if v[1:3] == [tag, who] and match(v))
        record[col] = "False" if label == "product" else "-1"
        raw[i] = "\t".join(record)
        assert len(raw[i].split("\t")) == len(b["town"][i].split("\t"))
        assert sum(a != c for a, c in zip(raw[i].split("\t"), b["town"][i].split("\t"))) == 1
        boots = list(data["boots"])
        boots[boot_id] = b | dict(town=raw)
        changed = data | dict(boots=boots)
        try:
            independent(changed, process(changed))
        except (AssertionError, KeyError, ValueError):
            count += 1
            continue
        raise AssertionError(label)
    print("corruptions rejected", count)


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        d = read(filename)
        independent(d, process(d))
        corruptions(d)
