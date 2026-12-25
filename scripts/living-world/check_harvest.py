"""Challenge individual timber starts and persistence on a copied synthetic event stream."""
import sys

from check_scale import read
from harvest import account, audit


def verify(data):
    result = audit(data)
    assert result["complete"] and not result["gaps"], result["gaps"]
    cases = 0
    for b, a in zip(data["boots"], result["periods"]):
        rows = [s.split("\t") for s in b["town"]]
        for actor, totals in a["totals"].items():
            if not totals["nativeWearCalls"]:
                continue
            print(b["index"], actor, dict(totals))
            # Count changes directly across the callback boundaries independently.
            stream = [r for r in rows if r[1] == "wear" and int(r[2]) == actor and r[3] in ("before", "after")]
            pairs = list(zip(stream[::2], stream[1::2], strict=True))
            assert all(x[3] == "before" and y[3] == "after" and x[4] == y[4] for x, y in pairs)
            assert len(pairs) == totals["nativeWearCalls"]
            if totals["weaponsBroken"] == 0:
                assert sum(int(x[6]) - int(y[6]) for x, y in pairs) == totals["hpLost"] - totals["hpRepaired"]
            if len(pairs) < 2 or totals["startsWithoutSwingResult"] or totals["weaponsBroken"]:
                continue
            # Remove a non-initial callback pair. A seen-once flag on the tool would miss this omission.
            mask = {id(r) for r in pairs[1]}
            changed, _, _ = account([r for r in rows if id(r) not in mask])
            assert changed["gaps"] == [("missing weapon durability", actor, 1)]
            # Drop the last result. Verify this start cannot be counted as a completed hit or a miss.
            last = next(r for r in reversed(rows) if r[1] == "swing" and int(r[2]) == actor and
                        r[7] == "Lumberjacking")
            partial, _, _ = account(rows[:next(i for i, r in enumerate(rows) if r is last)])
            assert partial["totals"][actor]["startsWithoutSwingResult"] == 1
            assert partial["unfinished"][-1][0] == (actor, int(last[3]))
            print("detected omitted callback pair and unfinished last swing")
            cases += 1
    assert cases, "No complete multi-swing timber episode to challenge"


if __name__ == "__main__":
    for name in sys.argv[1:]:
        verify(read(name))
