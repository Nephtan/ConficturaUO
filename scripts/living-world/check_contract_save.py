"""Follow native release, billing, token restoration and exact custody across two generations."""
import sys
from check_contracts import kinds
from contracts import pin
from check_scale import read


types = kinds + ["AlchemicSlime"]
items = ["HenchmanFamiliarItem", "PackBeastItem"] + ["FrankenPorterItem"]*2 + ["GolemPorterItem"]*2 + [
    "RobotItem", "HenchmanFighterItem", "HenchmanArcherItem", "HenchmanWizardItem", "HenchmanMonsterItem", "-"]
loads = (0, 1, 2, 4)
cuts = [("before", "end", "saved"), ("started", "reload", "after", "end", "saved"),
        ("started", "reload", "after", "end")]


def verify(history):
    owners, tokens, bodies, parcels = set(), set(), [], {}
    assert len(history) == 3
    for generation, lines in enumerate(history):
        stream = iter(s.split("\t") for s in lines)
        def take(*keys):
            f = next(stream, [])
            assert f[:len(keys)] == list(map(str, keys)), (keys, f)
            return f[len(keys):]
        if generation == 0:
            for i, kind in enumerate(types):
                owner, token, pet, name, gold, x, y, z = take("new", i)
                assert name == kind and 0 < int(owner) < 0x40000000 and 0 < int(pet) < 0x40000000
                assert int(token) >= 0x40000000
                owners.add(owner)
                tokens.add(token)
                bodies.append(pet)
                if i in loads:
                    assert int(gold) >= 0x40000000
                    parcels[i] = (gold, [x, y, z])
                else:
                    assert gold == "0"
            assert len(owners.union(bodies)) == 24 and len(tokens.union(v[0] for v in parcels.values())) == 16
        for phase in cuts[generation]:
            active = generation == 0 or (generation == 1 and phase == "started")
            retiring = generation == 1 and phase == "reload"
            for i, kind in enumerate(types):
                hire, permanent = 7 <= i < 11, i < 11
                fields = take(phase, i)
                pending = retiring and i >= 7
                exists = active or pending
                expected = ["True", ("5" if i < 7 else "1") if active else "0", str(int(active))] + [str(int(pending))]*3
                assert len(fields) == 22 and fields[:6] == expected, (phase, i, fields)
                if i in loads:
                    identity, point = parcels[i]
                    cargo = take("cargo", phase, i, identity, 17, active, not active)
                    assert len(cargo) == 6 and (cargo[3:] if active else cargo[:3]) == point, (phase, i, cargo)
                assert fields[-1] == items[i]
                assert fields[6:9] == [str(exists), str(active), "Sosaria" if active else "Internal" if pending else "-"]
                assert fields[9:12] == [str(permanent), str(permanent and not exists), str(permanent)]
                balance = (300 if exists else 140) if hire else 1 if permanent else -1
                bandages = (0 if exists else 7) if hire else -1
                assert fields[12:15] == [str(balance), bodies[i] if exists and permanent else "0" if permanent else "-1",
                                          str(bandages)], (phase, i, fields)
                if hire:
                    assert fields[15:17] == (["140", "7"] if exists else ["-1", "-1"])
                if not exists:
                    assert fields[15:17] == ["-1", "-1"]
                assert fields[17:21] == [str(exists and permanent), str(active), str(active), kind if exists else "-"]
            assert take("total", phase, 4) == []
        assert next(stream, None) is None


def check(data):
    args = data["args"]
    assert args["probe"] == "ContractSave" and args["world"] == "empty" and args["periods"] == 2 and args["cold"]
    assert data["success"] and data["probes"]["recruitment"] == pin and data["locked"] == 12
    assert len(data["boots"]) == 3
    history = []
    for i, b in enumerate(data["boots"]):
        assert b["index"] == i and b["save"] == (i < 2) and b["forceCompile"] and b["audited"] and not b.get("forced")
        assert all(r["accounts"] == 12 and r["clients"] == r["carry"] == 0 for r in b["rows"])
        assert b["rows"][-1]["saves"] == int(i < 2)
        assert b["rows"][-1]["mobiles"] == (24 if i == 0 else 12)
        if i < 2:
            assert b["pair"]["sequence"] == i + 1
        history.append(b["contracts"])
    verify(history)
    print(args["label"], "12 owners, 11 tokens and 1 consumable, 4 parcels, 5 interim stable entries, 0 final")
    failures = 0
    for i, rows in enumerate(history):
        for n, row in enumerate(rows):
            f = row.split("\t")
            variants = [rows[:n]+rows[n+1:], rows[:n]+[row]+rows[n:]]
            if f[0] == "cargo":
                columns = [3, 4, 5, 6, 7 if f[6] == "True" else 10]
            elif f[0] in ("new", "total"):
                columns = []
            else:
                columns = list(range(2, 17)) + list(range(19, 24))
            for j in columns:
                variants.append(rows[:n]+["\t".join(f[:j]+["-99"]+f[j+1:])]+rows[n+1:])
            for alt in variants:
                try:
                    verify(history[:i]+[alt]+history[i+1:])
                except AssertionError:
                    failures += 1
                    continue
                raise AssertionError(("Accepted damaged evidence", i, n, row))
    print("Rejected", failures, "damaged traces")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        check(read(path))
