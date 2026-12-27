"""Recompute the one-cut paid-stock witness without using the fixture's classification as the oracle."""
import copy
import sys
from collections import Counter
from pathlib import Path
from check_cycle import samples, roles
from check_delivery import rows
from work_pair import paths
from check_scale import read
from check_machine import published
from iron_inputs import INPUT_LOGIC


def audit(data):
    a = data["args"]
    assert data["success"] and a["probe"] == "PaidCarry" and a["cold"] and a["world"] == "empty"
    assert a["seconds"] == 8 and a["periods"] == 1 and a["keep_register"]
    assert data["ironInputs"]["logic"] == INPUT_LOGIC and not data["edits"]
    first, last = data["boots"]
    assert data["source"] == "1207ab39d73ae3f8849dfacadf7af754fa969134"
    assert data["dataTree"] == "e1622e93fc106027a74a32ac0d6e93def7981ce3"
    assert first["save"] and first["pair"]["sequence"] == 1 and published(first)
    assert first["publication"]["people"] == 4 and not last["save"] and "pair" not in last
    seen = {}
    for i, b in enumerate((first, last)):
        assert b["index"] == i and b["forceCompile"]
        assert b["rows"] and all(r["accounts"] == r["clients"] == 0 and r["bodies"] == 4
                                 for r in b["rows"])
        inventory = [line.split("\t") for line in b["paidCarry"]]
        phases = ("started", "end") if i else ("started", "end", "saved")
        assert len(inventory) == len(phases)*3
        for phase in phases:
            rows = [v for v in inventory if v[0] == phase]
            assert [v[1] for v in rows] == ["loss", "spent", "interruption"]
            assert all(0 < int(v[2]) < 0x40000000 and 0 < int(v[3]) < 0x40000000 for v in rows)
            assert all(min(int(v[4]), int(v[5])) >= 0x40000000 for v in rows)
            assert len({v[2] for v in rows}) == 1 and len({v[3] for v in rows}) == 3
            assert not any(v[2] == v[3] for v in rows)
            assert len({v[4] for v in rows} | {v[5] for v in rows} | {rows[1][13]}) == 7
            for v in rows:
                assert len(v) == 22 and v[20:] == ["True", "True"]
                name = v[1]
                assert seen.setdefault(name, v[2:]) == v[2:]
                purchased, price, sold, acquired, used, held, open_cost, item, assigned = map(int, v[6:15])
                credit, debit, gross, net = map(int, v[15:19])
                assert 0 < sold <= acquired <= used
                assert (purchased, price) == (4, 2) and net == -price
                assert credit + 3*debit == 4000 and gross == credit-1000 == -3*net
                assert (held, open_cost, assigned) == {
                    "loss": (1, 2, 0), "spent": (1, 0, 2), "interruption": (4, 2, 0)}[name]
                assert (item >= 0x40000000 if assigned else item == 0) and open_cost + assigned == price
                assert v[19] == str(held == 1 and held < purchased and assigned == price)
    return seen


def old_cases(folder):
    seen, openings = set(), Counter()
    found = []
    for n in range(145, 244):
        path = folder / ("lw%d.json.gz" % n)
        if not path.exists():
            continue
        data = read(path)
        if data.get("args", {}).get("probe") != "Town" or not any(
            "\tdirect\t" in s and "\tIronIngot\t" in s and "\tpaid\t" in s
            for b in data["boots"] for s in b.get("town", [])):
            continue
        found.append(n)
        for _, run in (paths(data) if "workPair" in data else [(None, data)]):
            for a, b in zip(run["boots"], run["boots"][1:]):
                pair = n, a.get("physicalIndex", a["index"]), b.get("physicalIndex", b["index"])
                if not a.get("pair") or pair in seen or not b.get("town"):
                    continue
                seen.add(pair)
                left, right = rows(a), rows(b)
                worker, = [str(key) for key, value in roles(left).items() if value == "lw-1"]
                pre = list(samples(left))[-1]
                post = next(samples(right))
                assert pre["mark"] == "end" and post["mark"] == "opening"
                for serial, lot in pre["lots"].items():
                    if lot[0] != worker or lot[2:4] != ("Server.Items.IronIngot", "Listing"):
                        continue
                    assert post["lots"][serial] == lot and pre["assets"][serial] == post["assets"][serial]
                    openings[n, serial, int(lot[4]), int(lot[5])] += 1
    assert len(found) == 21 and len(seen) == 119
    assert len(openings) == 6 and sum(openings.values()) == 11
    for (n, item, held, cost), count in sorted(openings.items()):
        assert cost == 0
        # Numbers are reused. Only follow a receipt forward from its physical handoff.
        pairs = []
        for b in read(folder / ("lw%d.json.gz" % n))["boots"]:
            events = rows(b)
            for index, v in enumerate(events):
                if v[1:6] != ["direct", "530", "521", str(item), "IronIngot"] or v[8] != "paid":
                    continue
                before, lot = events[index-2:index]
                assert lot[1:6] == ["made", "530", str(item), "IronIngot", v[6]]
                assert lot[7:10] == ["Listing", v[7], "True"]
                assert before[1:8] == v[1:8] and before[8] == "before"
                quantity, price = map(int, v[6:8])
                assert int(before[11])-int(v[11]) == price == int(v[12])-int(before[12])
                job, product, done = [e for e in events[index+1:] if e[1] in ("made", "recipe")
                                      and e[2] == "530"][:3]
                assert job[3] == "try" and job[7:] == [str(item), str(quantity), str(quantity), str(price)]
                assert done[3] == "end" and done[7:] == [str(item), str(quantity), str(held), str(price)]
                assert product[1] == "made" and product[7:9] == ["Craft", str(price)]
                assert job[4:6] == done[4:6] and product[4] == job[4] and int(job[6])-int(done[6]) == 1
                pairs.append((quantity, price, int(product[3])))
        payment, = pairs
        print("lw%d" % n, item, payment, "retained", held, "cold boundaries", count)


def challenge(data):
    count = 0
    for b in data["boots"]:
        for j, line in enumerate(b["paidCarry"]):
            for column in range(22):
                change = copy.deepcopy(data)
                v = line.split("\t")
                if column < 2:
                    v[column] = "unknown"
                elif column < 19:
                    v[column] = str(int(v[column])+1)
                else:
                    v[column] = str(v[column] != "True")
                change["boots"][b["index"]]["paidCarry"][j] = "\t".join(v)
                try:
                    audit(change)
                except AssertionError:
                    count += 1
                else:
                    raise AssertionError((b["index"], j, column))
    print("single-field faults rejected", count)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions")
    path = Path(sys.argv[-1])
    witness = read(path)
    for name, v in audit(witness).items():
        print(name, v[3], "units / pending / item / assigned", v[9:13], "recognized", v[-3])
    if "--controls" in sys.argv:
        challenge(witness)
    if "--history" in sys.argv:
        old_cases(Path(__file__).resolve().parents[2] / "docs/living-world/evidence")
