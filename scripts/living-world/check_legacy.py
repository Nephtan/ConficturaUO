"""Compare cold Builder custody against both the old XML and independent ey7 physical rows."""
from collections import Counter
from itertools import groupby
import json
import sys

from check_scale import read
from legacy_seed import extract, old, pin
import check_machine
import lab


def check(data):
    assert data["success"] and data["args"]["world"] == "legacy" and data["args"]["probe"] == "Legacy"
    assert check_machine.check(data) and len(data["boots"]) == 3
    fixture = lab.research / "Recovery/Worlds/oldhomes"
    prior = lab.research / "Evidence/06/legacy-readback-ey7.json"
    assert lab.sha(fixture / "manifest.json") == pin == data["input"]["fixture"] and lab.sha(prior) == old
    manifest = json.loads((fixture / "manifest.json").read_text("utf-8-sig"))
    assert data["input"]["opened"]["sequence"] == 1 and data["input"]["originalAccounts"] == 0
    assert len(data["input"]["retained"]) == 20
    for k, digest in data["input"]["retained"].items():
        assert k == "profiles.xml" or (k.startswith("Saves/") and "Accounts" not in k)
        assert manifest["entries"]["ShardfolkState/" + manifest["pair"]["generation"] + "/" + k] == digest
    profile = fixture / "data/ShardfolkState" / manifest["pair"]["generation"] / "profiles.xml"
    assert lab.sha(profile) == data["input"]["originalProfile"]
    expected = extract(profile)
    people = json.loads(prior.read_text("utf-8-sig"))["rows"]
    physical = None
    cuts = 0
    for index, boot in enumerate(data["boots"]):
        assert boot["forceCompile"] and boot["retainedProfiles"] == 4 and boot["legacyGeneration"] == min(index+2, 3)
        assert boot["save"] == (index < 2)
        if boot["save"]:
            assert boot["pair"]["sequence"] == index+2
        assert all(x["clients"] == x["accounts"] == 0 and x["bodies"] == 4 and
                   x["residents"] == 3 and x["healthy"] == "True" for x in boot["rows"])
        groups = [(name, list(obs)) for name, obs in groupby((s.split("\t") for s in boot["legacy"]), lambda x: x[0])]
        assert [name for name, _ in groups] == [x["kind"] for x in boot["rows"]]
        for name, rows in groups:
            assert len(rows) == 33 and [q[2:] for q in rows if q[1] == "person"] == people
            now = [q[1:] for q in rows]
            if physical is None:
                physical = now
            assert now == physical
            for i, state in enumerate(expected):
                owned = [q for q in rows if q[2] == str(i)]
                gear = [q[3:] for q in owned if q[1] == "gear"]
                assert [q[0] for q in gear] == state["gear"] and len(gear) == 6
                assert all(q[1] != "missing" and q[2] == "True" and int(q[-1]) > 0 for q in gear)
                paid = [q[3:] for q in owned if q[1] == "receipt"]
                assert paid == [[str(j+1)] + r for j, r in enumerate(state["receipts"])]
                born = sum(int(r[3]) for r in paid if r[1] == "Grant")
                spent = sum(int(r[3]) for r in paid if r[1] == "Deed")
                assert born - spent == int(people[i][6]) + int(people[i][8])
                assert spent == (43800 if i in (1, 2) else 0)
            cuts += 1
    print(data["args"]["label"], "equal cuts", cuts, "gear", Counter(q[3] for q in physical if q[0] == "gear"))
    print("synthetic balances", [int(q[6])+int(q[8]) for q in people], "original accounts used", 0)


if __name__ == "__main__":
    for file in sys.argv[1:]:
        check(read(file))
