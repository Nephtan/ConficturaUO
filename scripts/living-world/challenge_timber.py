"""Challenge the timber receipt from physical balances, ingredient snapshots and paid exits."""
from collections import Counter
import sys

from check_scale import read
from check_work_pair import rows
from career_economy import transactions


def reconcile(logs):
    made, paid, stored = {}, {}, {}
    tools, boards, sources, wear, pending = {}, Counter(), {}, {}, {}
    results = []
    products = {"Bow", "Club", "WoodenShield", "QuarterStaff"}
    for i, log in enumerate(logs):
        def arms(mark):
            return {(v[2], v[4]): v[5:] for v in log if v[1] == "wear" and v[3] == mark}

        assert arms("opening") == wear
        wear = arms("end")
        if i == len(logs)-1:
            # Final unsaved boot confirms the preceding cut only.
            continue
        money = {(str(t["who"]), str(t["serial"])): t for t in transactions(log)
                 if t["paid"] and t["event"] in ("Recovery", "Sale") and t["product"] != "Log"}
        assert len(money) == sum(v[1] == "cash" and v[3] == "before" and v[4] in ("Sale", "Recovery")
                                 and v[7] != "Log" for v in log)
        for j, v in enumerate(log):
            tag, who = v[1], v[2]
            if tag == "direct":
                raise AssertionError("peer timber requires additional custody and payment proof")
            if tag == "cash" and v[3] == "after":
                k = who, v[6]
                if v[4] == "Practice":
                    assert k not in tools
                    tools[k] = int(v[15])
                elif v[4] == "Training":
                    assert v[7] == "Board" and not boards[who] and k not in sources
                    sources[k] = "lesson"
                    boards[who] = int(v[8])
                elif k in money:
                    receipt = money.pop(k)
                    assert k in made and k not in paid and k not in stored
                    product, kind, inputs = made[k]
                    assert receipt["product"] == product and receipt["quantity"] == 1
                    assert receipt["event"] == ("Sale" if kind == "Craft" else "Recovery")
                    paid[k] = receipt["gold"]
            if tag == "custody":
                k = who, v[4]
                assert v[7] == "True" and made[k][0] == v[5] and k not in paid
                if v[3] == "store":
                    assert k not in stored
                    stored[k] = i, int(v[0])
                else:
                    assert v[3] == "collect" and stored.pop(k) < (i, int(v[0]))
            if tag == "use" and v[3] == "mill":
                assert v[6] == "Log"
                if v[4] == "before":
                    assert int(v[9]) == boards[who]
                else:
                    assert v[4] == "after" and int(v[9]) >= boards[who]
                    boards[who] = int(v[9])
            if tag == "made":
                k = who, v[3]
                if v[4] == "Board" and v[7] == "Gather":
                    assert k not in sources
                    sources[k] = "harvest"
                if v[4] in products:
                    assert k not in made and v[5] == "1" and v[9] == "True"
                    assert pending[who][0] == v[4] and pending[who][-1] is None
                    pending[who][-1] = (k, v[7])
            if tag != "recipe":
                continue
            tool = who, v[5]
            key, qty = None, 0
            for line in log[j+1:]:
                if line[1] != "input":
                    break
                assert line[2:4] == v[2:4]
                if line[5] == "Board":
                    assert key is None
                    key, qty = (who, line[4]), int(line[6])
                else:
                    assert line[5] == "Log"
            if v[3] == "try":
                assert who not in pending and qty == boards[who] > 0 and tools[tool] == int(v[6])
                pending[who] = [v[4], tool, key, sources[key], None]
            else:
                product, started, material, origin, output = pending.pop(who)
                assert v[3] == "end" and tool == started and v[4] == product
                assert (key is None or key == material) and tools[tool] == int(v[6])+1
                tools[tool] -= 1
                used = boards[who]-qty
                assert used > 0
                boards[who] = qty
                if qty == 0:
                    sources.pop(material)
                if output:
                    k, kind = output
                    assert kind == ("Sample" if origin == "lesson" else "Craft")
                    made[k] = product, kind, used
                results.append((who, product, origin, used, output[0] if output else None))
        assert not money and not pending
        final = next(j for j, v in enumerate(log) if v[1:3] == ["stamp", "end"])
        held = {(v[2], v[4]): v for v in log[final:] if v[1] == "asset"}
        assert {k: v[5] for k, v in held.items() if v[5] in products} == {
            k: v[0] for k, v in made.items() if k not in paid}
        for k, uses in tools.items():
            assert int(held[k][9]) == uses
        for k in made.keys()-paid.keys():
            assert held[k][3] == ("bank" if k in stored else "pack")
        assert {k: int(v[6]) for k, v in held.items() if v[5] == "Board"} == {
            key: boards[key[0]] for key in sources}
    return [(who, product, source, used, k and k[1], "no output" if not k else
             paid.get(k, "bank" if k in stored else "pack")) for who, product, source, used, k in results]


def challenge(data):
    assert data["success"] and data["args"]["roster"] == "timber"
    assert [b["save"] for b in data["boots"]] == [True, True, True, False]
    logs = [rows(b) for b in data["boots"]]
    for result in reconcile(logs):
        print(*result)
    n = 0
    for i, tag, phase, field in [(1, "recipe", "try", 6), (1, "recipe", "end", 6),
                                 (2, "input", "try", 6), (2, "input", "end", 4),
                                 (2, "custody", "collect", None), (2, "wear", "opening", 6),
                                 (1, "cash", "after", 9), (2, "made", None, None)]:
        j = next(j for j, v in enumerate(logs[i]) if v[1] == tag and (phase is None or v[3] == phase)
                 and (tag != "made" or v[4] == "Club") and (tag != "cash" or v[4] == "Recovery"))
        copy = [list(l) for l in logs]
        if field is None:
            copy[i].pop(j)
        else:
            copy[i][j] = list(copy[i][j])
            copy[i][j][field] = "-1"
        try:
            reconcile(copy)
        except (AssertionError, KeyError):
            n += 1
            continue
        raise AssertionError((i, tag, phase))
    print(n, "bad boundaries, wear, payment or custody rejected")


if __name__ == "__main__":
    assert __debug__
    for path in sys.argv[1:]:
        challenge(read(path))
