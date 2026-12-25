"""Challenge the prepared scheduler observation using physical ore transitions and retained stock."""
import re
import sys
from check_scale import read


def stock(text):
    inventory = {}
    for value in text.split(","):
        item, art, units = map(int, value.split("/"))
        assert item not in inventory and units > 0
        inventory[item] = art, units
    return inventory


def check(data):
    attempts = data["attempts"]
    assert data["success"] and len(attempts) == 5 and all(x["accepted"] for x in attempts.values())
    openings = []
    for name in ("FlowControl", "FlowLimited", "FlowRecovery"):
        lines = attempts[name]["output"]

        def unique(prefix):
            matches = [s for s in lines if s == prefix or s.startswith(prefix + " ")]
            assert len(matches) == 1
            return matches[0][len(prefix):].strip()

        opening = unique("open")
        openings.append(opening)
        assert "Mining=783 cash=1000 records=1" in opening
        first = stock(opening.split("stock=")[1])
        assert list(first.values()) == [(7154, 9), (7154, 4)] + [(6585, 1)] * 3
        route = unique("path").split()
        use = unique("uses").split()
        states = [stock(line.split()[1]) for line in lines if line.startswith("stock ")]
        close = unique("close")
        assert re.fullmatch(r"scans=2 choice1=\d+ changes=\d+ stops=\d+ pickAsk=0 metalAsk=0", close)
        parcel = str(next(iter(first)))
        notice = "delivery-limit/0" if name == "FlowLimited" else "delivery-complete/" + parcel
        assert route[:3] == ["flow-plan/0/Deliver", notice, "alternate/1"]
        if name != "FlowRecovery":
            assert not states and not use and "changes=0" in close
            assert route[3:] == ["flow-plan/1/Deliver", "delivery-limit/0" if name == "FlowLimited" else
                                 "delivery-other/0", "alternate/2"]
            continue
        assert route[3:5] == ["recover-Forge/" + parcel, "flow-plan/1/Forge"]
        assert [s[9:] for s in route if s.startswith("flow-use/")] == use
        assert use and states and not any("DiggingTool" in s for s in route)
        # These smelts use a single ore each. Verify success/failure by the object remaining,
        # never by counting an animation or a stop at the forge.
        raw = {i: v for i, v in first.items() if v[0] != 7154}
        expected = 13
        failures = 0
        for entry in use:
            item, art, count, result, *left = entry.split("/")
            key = int(item)
            assert raw[key] == (int(art), int(count)) and int(count) == 1
            if result == "gone":
                del raw[key]
                assert art in ("6585", "6584")
                expected += 2 if art == "6585" else 1
            else:
                assert int(result) < int(art) and left == ["1"]
                raw[key] = int(result), 1
                failures += 1
        final = states[-1]
        assert raw == {k: v for k, v in final.items() if v[0] != 7154}
        lots = sorted(v[1] for v in final.values() if v[0] == 7154)
        assert sum(lots) == expected
        if 10 in lots:
            assert route[-3:] == ["flow-plan/0/Deliver", "delivery-other/0", "alternate/1"]
        print(name, "native uses", len(use), "shrinks", failures, "remaining ore", raw,
              "ingot lots", lots, "full parcel inhibits next recovery", 10 in lots)
    assert len(set(openings)) == 1
    print("Three matched prepared stocks, control and limited inactive. No income or adoption inference.")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        check(read(f))
