"""Reconcile the closed sterile comparison separately from any ordinary enrollment."""
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from check_iron_lots import fields
from check_whole_debit import reject_changes


RAW = "c2d65a89ac19934585d5ecba209c8904352d1432cbf282419c5d2cdf5da8a6bd"
LOGIC = "8ec12e84d80b549987baead2d3699e1f9b523789d8eb94ad09c6b2399cb6260e"
BASIS = "c1037ac8f8a22435533c911cbb9aa3accf94dbcd5d008cdf4b73dd13ab2d87c4"


def paid_jobs(data):
    assert data["head"] == "7fd78acd67053a7187f916cf10ed135e17dd0846" and not data["dirty"]
    assert data["data"] == "1cb16a5062c18e140eb8b50713b30c10c0c6489b" and data["success"]
    assert data["workFirst"]["logic"] == data["probes"]["WorkFirst"] == LOGIC
    assert data["workFirst"]["LWIronInputs"] == [data["coldGap"]["LWIronInputs"][1], BASIS]
    assert data["stages"]["WorkFirstChecks.cs"] == "c79e5491f98a71e0287b063e893527f5937a5928917dec80b0a35bc8a84197a3"
    lots = [0, 0, 2, 2, 3, 3, 2, 2, 3, 2, 2]
    names = ("PriorZero FirstZero PriorTwo FirstTwo PriorThree FirstThree FirstReverse "
             "FirstLost FirstAbsent FirstStop FirstFailure").split()
    assert list(data["attempts"]) == names == data["cases"]
    assert data["paidUnit"] == dict.fromkeys(names, True)
    stamps, outcomes = set(), []
    for name, held in zip(names, lots):
        case = data["attempts"][name]
        log = case["output"]
        assert case["accepted"] and case["exit"] == 0 and log[-1] == name + " verified"
        rows = lambda key: [fields(s) for s in log if s.startswith(key+" ")]
        start, = rows("start")
        pick, = rows("choice")
        enabled = name.startswith("First")
        assert start["held"] == held and str(enabled) == start["first"] and start["seeking"] == "False"
        assert data["workFirst"]["enabled"][name] == enabled and pick["compares"] == int(enabled)
        assert (start["smith"], start["miner"], start["outlet"]) == (3, 2, 5)
        # Reconstruct feasibility and price at 48ths of a gold piece, before quality.
        compare = rows("compare")
        assert len(compare) == (8 if name in names[:6] else 0)
        for index, quote in enumerate(compare):
            n = 6 + index//2
            price = n if index % 2 else 7
            assert [quote[k] for k in ("held", "units", "ask")] == [held, n, price]
            needed = 8 - n
            eligible = needed <= held if enabled else (needed <= 0 and held < 3)
            reserved = max(0, needed) if enabled else held
            score = (17-price-5*reserved)*48 - 13
            expected = max(0, score) if eligible else 0
            assert quote["job"] == ("WoodenKiteShield" if expected else "-")
            assert abs(Fraction(quote["gain"])-Fraction(expected, 48)) <= Fraction(1, 2000000)
        if name in ("PriorZero", "FirstZero", "PriorTwo", "PriorThree", "FirstAbsent"):
            assert not any(rows(k) for k in ("reached", "service", "pair", "debit", "paid"))
            assert not pick["depart"] and (start["open"] == "False") == (name == "FirstAbsent")
            if held == 3:
                assert pick["starts"] == pick["dagger"] == 1 and pick["gold"] == 987 and not pick["iron"]
            else:
                assert pick["last"] == "Training" and pick["price"] == 5*(3-held) and pick["iron"] == 3
                assert pick["gold"] + pick["price"] == 987 and not pick["starts"]
            continue
        reached, = rows("reached")
        service, = rows("service")
        assert pick["depart"] == 1 and pick["iron"] == held and not pick["starts"]
        assert reached["steps"] == 6 and reached["protected"] == "True"
        assert reached["left"] == 998 and reached["right"] == pick["gold"] == 987
        assert start["open"] == "True" and (reached["open"] == "False") == (name == "FirstLost")
        if name == "FirstLost":
            assert [service[k] for k in ("answer", "stockOwner", "seller", "smith")] == ["missed", "miner", 998, 982]
            assert not any(rows(k) for k in ("pair", "debit", "paid"))
            continue
        pair, = rows("pair")
        debit, = rows("debit")
        assert pair["paid"] == pair["sold"] and pair["paid"] not in stamps
        stamps.add(pair["paid"])
        assert service["from"] + 60*10**7 <= pair["paid"] <= service["now"] < service["from"] + 300*10**7
        assert service["seller"] - reached["left"] == pair["price"] == reached["right"] - service["smith"] == 7
        assert service["stockOwner"] == "smith" and service["answer"] == "bought-or-sold"
        reverse, stop, failed = name == "FirstReverse", name == "FirstStop", name == "FirstFailure"
        assert pair["firstPaid"] == str(reverse) and pair["product"] == "WoodenKiteShield"
        assert ("fixture forced failure after qualified roll" in log) == failed
        assert debit["wear"] == 47 + stop and debit["starts"] == 1
        assert debit["residual"] == start["own" if reverse else "stock"]
        assert debit["old"] + debit["paid"] + 8*(not stop) == held + 7
        assert debit["basis"] + debit["cost"] == 7
        if stop or failed:
            assert not rows("paid") and not debit["output"] and not debit["basis"]
            assert (debit["old"], debit["paid"]) == ((2, 7) if stop else (0, 1))
            continue
        sale, = rows("paid")
        assert (debit["old"], debit["paid"]) == ((1, 0) if reverse else (0, held-1))
        assert sale["item"] == debit["output"] != debit["residual"] and not debit["cost"]
        assert sale["buyer"] == start["outlet"] and sale["left"] == held-1 and sale["steps"] == 16
        assert sale["source"] == ("Smelt" if reverse else "Listing")
        assert sale["wallet"] + 13 + 7 - sale["gold"] == 1000 and sale["gold"] in (17, 21)
        outcomes.append((name, sale["gold"], sale["wallet"], sale["left"]))
    assert len(stamps) == 5 and len(outcomes) == 3
    return outcomes


if __name__ == "__main__":
    raw = Path(sys.argv[1]).read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    if not __debug__ or sha256(raw).hexdigest() != RAW:
        raise ValueError("Requires assertions and the original lw264 receipt")
    receipt = json.loads(raw)
    print("11 processes, 48 scores, 5 paired purchases, 3 paid shields", paid_jobs(receipt))
    reject_changes(receipt, paid_jobs, {
        "FirstZero": [("price=15", "price=0")],
        "FirstTwo": [("gain=4.729167", "gain=9.729167"), ("protected=True", "protected=False"),
                     ("seller=1005", "seller=998"), ("firstPaid=False", "firstPaid=True")],
        "FirstThree": [("held=3", "held=2"), ("left=2", "left=3"), ("wallet=997", "wallet=1004")],
        "FirstReverse": [("source=Smelt", "source=Listing"), ("old=1", "old=0")],
        "FirstLost": [("stockOwner=miner", "stockOwner=smith")],
        "FirstStop": [("wear=48", "wear=47")],
        "FirstFailure": [("cost=7", "cost=0"), ("basis=0", "basis=7")],
    })
