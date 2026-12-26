"""Audit the prepared decisions. Keep every incomplete timer and missed visit in the denominator."""
from collections import Counter
import re
import sys

from check_scale import read


def fields(line):
    return {k: int(v) if v.isdecimal() else v for k, v in re.findall(r"(\w+)=([^ ,]+)", line)}


def outcome(name, case, legacy=False):
    output = case["output"]
    errors = [row for row in output if "Exception:" in row]
    assert (case["exit"] == 0) == case["accepted"] == (not errors)
    lines = [r for r in output if r.startswith("before ")]
    if not lines:
        assert not case["accepted"] and any("ShopCatalog.Resolve" in row for row in output)
        return "setup", 0
    first, = lines
    before = fields(first)
    assert "Pack"+first.split()[1]+("Loose" if before["loose"] == "True" else "Control") == name
    held, room, cash = before["total"], before["gap"], 988
    sale, paid, bank = set(), 0, 0
    ticket = 2
    rival = None
    for row in output:
        v = row.split()
        kv = fields(row)
        if v[0] == "ticket":
            ticket += 1
            assert int(v[1]) == ticket and 0 < kv["qty"] <= kv["gold"]
            if v[2] == "Deposit":
                assert kv["gold"] == kv["qty"] == paid and kv["stock"] == 65 - room and not bank
                bank += kv["gold"]
                cash -= kv["gold"]
                continue
            assert v[2] == "Sale" and v[3] not in sale
            sale.add(v[3])
            if kv["gold"] != kv["qty"]:
                assert "Mixed" in name and (ticket, kv["qty"], kv["gold"]) == (3, 7, 42)
            else:
                held -= kv["qty"]
                room -= kv["qty"]
            assert room == 65-kv["stock"] and room >= 0 and held >= 0
            paid += kv["gold"]
            cash += kv["gold"]
        elif v[0] == "rival":
            assert rival is None and kv["offered"] == kv["cash"] + kv["retained"]
            room -= kv["cash"]
            rival = kv["cash"]
            assert room == 0
    if errors:
        assert not any(row.startswith("end ") for row in output)
        if "timer completion" in errors[0]:
            assert paid == bank > 0 and held == 2
            return "timer", paid
        assert "unfinished Miner" in errors[0] and not paid
        return "unfinished", paid
    assert output[-1] == name + " verified"
    end, = (fields(row) for row in output if row.startswith("end "))
    assert end["held"] == held == before["total"] - end["sold"]
    if legacy and name.startswith("PackChanged") and end["competitor"] == "True":
        # The first two versions asserted rival cash inside the process, without an independent row.
        assert room == 4 and not sale and end["remainingRoom"] == 0 and end["gold"] == 988
        assert end["offer"] == held and not end["charges"] and rival is None
        return "posted-rival-unmeasured", paid
    assert end["remainingRoom"] == room and end["gold"] == cash + bank == 988 + paid
    assert (end["competitor"] == "True") == (rival is not None)
    charges = [fields(row) for row in output if row.startswith("field ")]
    if end["charges"]:
        charge, = charges
        assert charge["tool"] == before["tool"] and charge["units"] > 0
        assert end["charges"] == before["uses"]-charge["remaining"] and end["ore"] > 0
        assert bank == paid > 0 and held == 2 and not end["offer"] and end["travel"]
        return "charged", paid
    assert not charges and not end["ore"] and not bank and 0 <= end["offer"] <= held
    assert bool(end["offer"]) == bool(held)
    return ("posted" if held else "cleared"), paid


def report(data):
    assert data["cases"] == list(data["attempts"]) and len(set(data["cases"])) == len(data["cases"])
    legacy = data["stages"]["IronLots.cs"] in {
        "94ba4b03c84c15abe2883b285ca3daccdbfc5c31932241f2f3a79e6803d78653",
        "0d2068dce4f1fc0c124cdd37f16f4be8a7a5ef7e28e01ae22b011abf71c26bc2"}
    outcomes = {k: outcome(k, v, legacy) for k, v in data["attempts"].items()}
    assert data["success"] == all(case["accepted"] for case in data["attempts"].values())
    print(data["label"], Counter(s for s, _ in outcomes.values()), "paid", sum(n for _, n in outcomes.values()))
    for name, (state, gold) in outcomes.items():
        if name.endswith("Control"):
            other = outcomes[name[:-7]+"Loose"]
            if (state, gold) != other:
                print(name[4:-7], state, gold, *other)
    return data["success"]


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]
    sys.exit(0 if all([report(read(name)) for name in sys.argv[1:]]) else 1)
