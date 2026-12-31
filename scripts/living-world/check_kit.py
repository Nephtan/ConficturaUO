"""Read the sterile resident-kit receipt. No world or local account access."""
import gzip
from hashlib import sha256
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
evidence = root / 'docs/living-world/evidence'


def check(meta):
    boots = meta["boots"]
    assert meta["success"] and len(boots) == 3 and meta["args"]["world"] == "empty"
    assert meta["args"]["probe"] == "KitTown" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert [b["save"] for b in boots] == [True, True, False]
    assert [b["pair"]["sequence"] for b in boots[:2]] == [1, 2]
    assert [len(b["kitImage"]) for b in boots] == [43, 66, 66]
    assert all(b["rechecked"] for b in boots[:2]) and boots[1]["kitImage"] == boots[2]["kitImage"]
    assert all(b["forceCompile"] and not b["rawGrowth"] for b in boots)
    previous = None
    metals = set()
    cuts = 0
    for i, boot in enumerate(boots):
        assert boot["index"] == i and not boot.get("badKits")
        assert all(row["healthy"] == "True" and row["residents"] == row["bodies"] == 11 and
                   row["clients"] == row["accounts"] == 0 for row in boot["rows"])
        rows = [line.split('\t') for line in boot["kits"]]
        phases = ("opened", "final", "saved") if i < 2 else ("opened", "final")
        actions = {row[0]: row[1:] for row in rows if row[0] not in ("person", "item")}
        assert len(actions) == sum(r[0] not in ("person", "item") for r in rows)
        assert set(actions) == ({"metal", "equipped", "spent", "start", "finish"} if i == 1 else {"metal"})
        axe, spare, refused, allowed, recovered = map(int, actions['metal'])
        assert axe != spare and refused == 0 and allowed > 0 and recovered == 2
        metals.add(axe)
        for phase in phases:
            people = [tuple(r[2:]) for r in rows if r[0:2] == ["person", phase]]
            items = [tuple(r[2:]) for r in rows if r[0:2] == ["item", phase]]
            assert len(people) == len(set(r[1] for r in people)) == 11
            assert len({r[2] for r in people}) == len({r[3] for r in people}) == 11
            assert len(items) == len(set(r[1] for r in items))
            for j, person in enumerate(people):
                assert int(person[0]) == j and len(person) == 14
                strength, dexterity, intelligence, basis, cash, skill, count, grant = map(int, person[6:])
                assert strength + dexterity + intelligence == 175 and count == 1 and grant == basis + cash == 1000
                assert skill >= (1200 if j == 0 else 1000)
                held = [r for r in items if r[0] == str(j)]
                assert sum(int(r[3]) for r in held if r[2] == 'Gold') == cash
                assert sum(int(r[9]) for r in held) <= basis
                assert any(r[2] == 'Backpack' and r[4] == person[1] for r in held)
            cuts += 1
            by_id = {r[1]: r for r in items}
            assert by_id[str(axe)][2] == "Hatchet" and by_id[str(axe)][9] == "25"
            if previous is None:
                assert [sum(int(r[9]) for r in items if r[0] == str(j)) for j in range(11)] == [int(p[9]) for p in people]
                assert [int(p[9]) for p in people] == [76,139,25,13,7,20,15,25,0,77,11]
                assert sum(int(p[10]) for p in people) == 10592
                print("Starting cash / personal value", [(p[4],p[5],int(p[10]),int(p[9])) for p in people])
            elif i == 1 and phase == "final":
                prior_people, prior = previous
                assert [p[:11]+p[12:] for p in prior_people] == [p[:11]+p[12:] for p in people]
                assert [int(q[11])-int(p[11]) for p,q in zip(prior_people, people)] == [0,0,0,2,0,0,0,0,0,0,0]
                weapon, receipts = actions["equipped"]
                assert by_id[weapon][2] == "Bow" and by_id[weapon] == prior[weapon] and by_id[weapon][4] == people[0][1] and receipts == "1"
                tool, uses, ingots, qty = actions["start"]
                same, after, left, product = actions["finish"]
                ash, held, garlic = actions["spent"]
                assert tool == same and int(uses) == int(after)+1 and qty == "3" and int(left) < 3
                assert prior[tool][2] == "Tongs" and prior[tool][10] == uses and by_id[tool][10] == after
                assert prior[ash][2:4] == ("SulfurousAsh","10") and held == by_id[ash][3] == "8"
                assert prior[garlic][2:4] == ("Garlic","5") and garlic not in by_id
                assert set(prior)-set(by_id) == {garlic}
                assert int(product) and left == "0"
                expected = ({product} if int(product) else set()) | ({ingots} if int(left) else set())
                assert set(by_id)-set(prior) == expected
                for serial in set(prior) & set(by_id):
                    r = list(prior[serial])
                    if serial == tool:
                        r[10] = after
                    if serial == ash:
                        r[3] = held
                    assert tuple(r) == by_id[serial], serial
                if int(product):
                    assert by_id[product][0] == "3" and by_id[product][2] == "Dagger" and by_id[product][9] == "0"
                print("Craft", uses, after, "ingots left",left,"product",product)
            else:
                assert previous == (people, by_id)
            previous = (people, by_id)
    assert cuts == 8 and len(metals) == 1
    print("Kit custody", cuts, "cuts,", len(by_id), "items at close, 43/66/66 files")


def read(label, digest):
    data = gzip.decompress((evidence / (label + '.json.gz')).read_bytes())
    assert sha256(data).hexdigest() == digest
    obj = json.loads(data)
    assert obj["args"]["label"] == label
    return obj


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError("Enable assertions")
    failed = read("lw399", "4d4c00f48352ad5f3639fe47e54b688960832f65d726913744d0598764072ced")
    assert not failed["success"] and failed["stop"] == "Settings missing cut"
    first, next_boot = failed["boots"]
    assert first["pair"]["sequence"] == 1 and first["rechecked"] and next_boot["kits"][-1] == "failed\tready"
    def records(boot, phase):
        return sorted(r[0:1]+r[2:] for r in (s.split('\t') for s in boot["kits"]) if r[1] == phase)
    assert records(first, 'opened') == records(first, 'final') == records(first, 'saved') == records(next_boot, 'opened')
    passed = read("lw400", "16699ac40e31168414e901e4f44a940e11c27501713964b049d66ccdcc606b43")
    build = json.loads((evidence/'ide14.json').read_bytes())
    assert build["source"] == failed["head"] == passed["head"] == "6d1726e2deddf6fc3f2b31283f5567bd71931bc3"
    assert build["success"] and build["after"] == passed["truth"] and not build["errors"]
    assert passed["edits"] == failed["edits"] == build["overlays"] and len(passed["edits"]) == 23
    assert passed["runner"] == failed["runner"] and passed["probes"]["KitTown"] != failed["probes"]["KitTown"]
    check(passed)
