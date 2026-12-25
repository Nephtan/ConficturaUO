"""No identity data. Compare both valid orientations and legacy or mismatched art per path."""
from collections import Counter
from check_scale import read
import sys

kinds = ["SmallBagofHolding", "MediumBagofHolding", "LargeBagofHolding"] + ["SackOfHolding"]*3


def results(path):
    data = read(path)
    print(data["args"]["label"], data["source"][:10], data["edits"])
    assert data["args"]["world"] == "empty" and data["success"] and data["args"]["probe"] == "Bags"
    assert len(data["boots"]) == data["args"]["periods"]+1
    states = []
    for boot in data["boots"]:
        assert boot["forceCompile"] and boot["audited"] and not boot.get("forced")
        rows = {}
        for raw in boot["bags"]:
            entry = raw.split("\t")
            kind, trial, first, old, current = map(int, entry[:5])
            key = kind, trial
            assert key not in rows and 0 <= kind < 6 and 0 <= trial < 32
            assert first == (0x6568 if kind in [2, 4, 5] else 0x658D)
            expect = [first, first+1, 0x658D if first != 0x658D else 0x6568, 0x1C10]
            assert old == expect[trial % 4]
            if not boot["index"]:
                assert old == current
            rows[key] = (current, entry[5] == "True" and entry[6] == kinds[kind])
        assert len(rows) == 192
        states.append(rows)
    counts = Counter()
    for key, (old, start) in states[0].items():
        kind, trial = key
        current, intact = states[1][key]
        first = 0x6568 if kind in [2, 4, 5] else 0x658D
        if not (start and intact):
            counts["mismatch", kind] += 1
        if trial % 4 < 2:
            counts["valid" if current == old else "rerolled", kind] += 1
        else:
            counts["corrected" if current in (first, first + 1) else "invalid", kind] += 1
    for k in sorted({k for k, t in counts}):
        print(k, [counts[k, t] for t in range(6)])
    same = True
    for later in states[2:]:
        changed = sum(later[k] != states[1][k] for k in later)
        print("changes after first restart", changed, "not intact", sum(not intact for _, intact in later.values()))
        same = same and not changed
    return same and all(counts["valid", t] == 16 and counts["corrected", t] == 16 and
               not counts["mismatch", t] for t in range(6))


if __name__ == "__main__":
    success = [results(path) for path in sys.argv[1:]]
    if not all(success):
        sys.exit(1)
