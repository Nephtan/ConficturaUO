"""Compare direct workshop choices and emitted price terms without manufacturing contacts."""
from fractions import Fraction
import struct
import sys

from check_scale import read
from iron_inputs import INPUT_LOGIC


def check(a, b):
    assert a["head"] == b["head"] == "8ae62306709d80c378d2db4885a90b085fd24acd"
    assert a["success"] and b["success"] and not a["dirty"] and not b["dirty"]
    assert a["cases"] == b["cases"] == ["TermsChecks"]
    assert a["paidUnit"] == b["paidUnit"] == {"TermsChecks": True}
    assert a["termsFixture"]["recorded"] is False and b["termsFixture"] == dict(a["termsFixture"], recorded=True)
    assert {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)} == {
        "label", "started", "end", "attempts", "probes", "termsFixture", "continuity", "ironInputs", "artifacts"}
    x, y = a["ironInputs"], b["ironInputs"]
    assert x["logic"] == y["logic"] == INPUT_LOGIC and y["termsHeld"] == 2
    assert {k for k in x.keys() | y.keys() if x.get(k) != y.get(k)} == {"WorkshopOrders", "LWTown", "termsHeld"}
    assert b["continuity"]["WorkshopOrders"] == [x["WorkshopOrders"][0], y["WorkshopOrders"][0]]
    assert y["LWTown"] == [a["termsFixture"]["initial"], b["probes"]["Town"]]
    assert b["probes"] == dict(a["probes"], Town=y["LWTown"][1])

    def output(data):
        attempt = data["attempts"]["TermsChecks"]
        assert attempt["exit"] == 0 and attempt["accepted"]
        lines = attempt["output"]
        assert lines[-1] == "TermsChecks verified"
        assert [s for s in lines if s.startswith("setup\t")] == ["setup\t2\t3\t1073741833\t2\t11\t48\t394"]
        return lines[lines.index("setup\t2\t3\t1073741833\t2\t11\t48\t394")+1:-1]

    plain, recorded = output(a), output(b)
    assert [s for s in plain if not s.startswith("trace\t")] == [s for s in recorded if not s.startswith("trace\t")]
    for lines, traced in ((plain, False), (recorded, True)):
        def mark(phase):
            stamp = lines.pop(0).split("\t")
            assert stamp[:3] == ["trace", "stamp", phase] and len(stamp) == 4
            if traced:
                for mode, value in (("remnant", True), ("paid", True), ("terms", 2)):
                    assert lines.pop(0) == f"trace\t{mode}-mode\t{phase}\t{value}"
            return int(stamp[3])

        opening = mark("opening")
        for label, units, price in (("short", 7, 7), ("whole", 8, 7), ("covered", 8, 6), ("nine", 9, 9),
                                    ("ten", 10, 2), ("closed", 8, 6), ("full", 8, 6)):
            opened = label not in ("closed", "full")
            reached = opened and units >= 8
            margin = 17 - price - 2*5 - Fraction(13, 48) if reached else None
            if traced:
                stages = [("begin", int(label != "closed")), ("basic", 1)]
                if opened:
                    stages += [("unmixed", 2), ("valued", 10)]
                for step, value in stages:
                    assert lines.pop(0) == f"trace\tbatchstep\t2\t{step}\tIronIngot\t{units}\t{price}\t{value}"
                if reached:
                    quote = lines.pop(0).split("\t")
                    assert quote[:9] == ["trace", "batchterms", "2", str(units), str(price),
                                         "WoodenKiteShield", "8", "3", "17"] and quote[10:] == ["13", "48"]
                    chance, = struct.unpack(">d", struct.pack(">q", int(quote[9])))
                    assert abs(chance-(39.4+15.2)/50) < 1e-12
                print(label, "shield margin", margin)
            chosen = margin is not None and margin > 0
            plan = "WoodenKiteShield" if chosen else "-"
            gain = float(margin) if chosen else 0
            assert lines.pop(0) == f"{label} held=2 lot={units} price={price} plan={plan} gain={gain:.4f}"
        assert 0 < opening <= mark("end") and not lines


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions")
    check(read(sys.argv[1]), read(sys.argv[2]))
