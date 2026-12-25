"""Trace player-only currency, bank ownership and observer writes through actual command and timer refreshes."""
from collections import Counter
import sys
from check_birth import property_cuts
from check_scale import read


def stacks(cut):
    # Follow every gold stack to the carried or bank root without using the game's reported totals.
    sums = Counter()
    children = cut["children"]
    for item, (parent, name, amount, hue) in children.items():
        if name != "Gold":
            continue
        while parent in children:
            parent = children[parent][0]
        assert parent > 0 and parent in (cut["bank"], cut["pack"])
        sums[parent] += amount
    return sums[cut["pack"]], sums[cut["bank"]]


def check(data, baseline):
    assert data["success"] and data["args"]["probe"] == "Census" and data["args"]["world"] == "empty"
    assert len(data["boots"]) == 2
    known, protected = {}, {}
    parent = None
    for i, boot in enumerate(data["boots"]):
        assert i == boot["index"] and boot["audited"] and boot["forceCompile"] and boot["save"] == (i == 0)
        assert all(t["clients"] == t["accounts"] == 0 and t["healthy"] == "True" and
                   t["residents"] == t["bodies"] == 1 for t in boot["rows"])
        records, changes = property_cuts(boot)
        rows = [r.split("\t") for r in boot["census"]]
        reports = [r for r in rows if r[0] in ("begin", "done")]
        samples = {r[1]: r[2:] for r in rows if r[0] == "sample"}
        persons = [r for r in rows if r[0] == "person"]
        assert len(persons) == len(records) == len(samples)*5
        early = int(i == 0 and "early" in samples)
        order = ["started"] + ["early"]*early + ["pulse", "end", "denied", "view", "refresh"]
        assert list(samples) == order + ([] if i else ["saved"])
        assert [r[0] for r in reports] == ["begin", "done"]*(2+early)
        by_phase = {}
        for cut, r in zip(records, persons):
            _, phase, slot, serial, access, carried, bank, held, pack, identity = r
            n = int(slot)
            assert n in range(5) and n not in by_phase.setdefault(phase, {})
            assert access == ("Seer" if n == 3 else "Player") and identity == str(n < 4)
            assert (phase, int(serial), int(bank), int(pack)) == (cut["phase"], cut["actor"], cut["bank"], cut["pack"])
            cash = stacks(cut)
            assert cash == (int(carried), max(0, int(held))) and (int(held) == -1) == (int(bank) == -1)
            if n < 4:
                assert cash == [(19, 0), (31, 73), (37, 0), (41, 79)][n]
            pair = (int(serial), int(pack), cut["children"])
            assert known.setdefault(n, pair) == pair
            if n in (1, 3, 4):
                assert protected.setdefault(n, int(bank)) == int(bank) > 0
            by_phase[phase][n] = int(bank), cash
        assert len({v[0] for v in known.values()}) == 5
        if parent:
            assert parent == by_phase["started"]
        else:
            assert by_phase["started"][0][0] == -1 and by_phase["started"][2][0] > 0
        parent = by_phase["refresh"]
        if i == 0:
            assert parent == by_phase["saved"]
        assert all(set(people) == set(range(5)) for people in by_phase.values())
        expected = sum(sum(parent[n][1]) for n in range(3))
        assert expected == 160
        if early:
            assert samples["early"][:3] == ["1", "1", "160"] and samples["early"][-1] == "True"
        assert [int(samples[s][1])-early for s in ("end", "denied", "view", "refresh")] == [0, 0, 1, 2]
        assert samples["end"] == samples["denied"]
        for j, phase in enumerate(("view", "refresh"), 1):
            assert samples[phase] == [str(j+early)]*2 + [str(expected), samples["end"][3], "True"]
        additions = [x for x in changes if x[0] == "add" and x[9] == "Statistics.CollectStats"]
        removed = [x for x in changes if x[0] == "remove"]
        for event in removed:
            assert event[5:] == ["0", "True", "False", "True", "Cleanup.Run"]
        start = by_phase["early" if early else "started"]
        empty = {(known[n][0], start[n][0]) for n in (0, 2) if start[n][0] > 0}
        assert {(int(r[3]), int(r[4])) for r in removed} == empty
        assert len(removed) == len(empty)
        assert len(changes) == len(removed)+len(additions)+4*(1-i)
        assert {int(r[3]) for r in additions} == ({known[0][0], known[2][0]} if baseline else set())
        for j in range(2+early):
            start, end = reports[2*j:2*j+2]
            assert start[1] == end[1] == str(j+1)
            assert list(map(int, end[4:])) == [expected, 0, 1, 0, 0, 0, 0]
            new = [x for x in additions if int(start[2]) <= int(x[2]) <= int(end[2])]
            assert int(end[3])-int(start[3]) == len(new) == ([1]*early + [2, 0])[j]*int(baseline)
            assert all(x[5:9] == ["0", "True", "True", "False"] for x in new)
        print("boot", i, "actual player balance", expected, "unreported staff/resident",
              sum(parent[3][1]), sum(parent[4][1]), "new banks during report", len(additions),
              "cleanup", len(removed), "property cuts", len(records))
        assert all((parent[n][0] > 0) == baseline for n in (0, 2))
    assert "early" in [s.split("\t")[1] for s in data["boots"][0]["census"]], "No initial refresh control"
    assert parent[4][1] == (53, 83), "No resident wealth exposure"


def pair(a, b):
    assert a["dataTree"] == b["dataTree"] and not a["edits"]
    assert list(b["edits"]) == ["Data/Scripts/System/Misc/Statistics.cs"]
    for name in ("bankSite", "Census", "Session", "BankWitness"):
        assert a["probes"][name] == b["probes"][name]
    for arm in (a, b):
        check(arm, arm is a)

    def initial(arm):
        return [s for s in arm["boots"][0]["census"] if s.startswith("person\tstarted\t")]

    # Fixed wallets, owner type and serial identities. Appearance and other random rolls may differ.
    assert initial(a) == initial(b)
    print("five opening identities and balances matched")


if __name__ == "__main__":
    assert len(sys.argv) >= 3 and sys.argv[1] in ("before", "after", "pair")
    if sys.argv[1] == "pair":
        pair(*[read(path) for path in sys.argv[2:]])
    else:
        for path in sys.argv[2:]:
            check(read(path), sys.argv[1] == "before")
