"""Bounded read-only controls for the two-resident visit. No shard or new connection."""
from copy import deepcopy
import gzip
import json

import visit_care
import visit_display
from check_handle_lifetime import EVIDENCE


def refuses(check, *values):
    try:
        check(*values)
    except (AssertionError, KeyError, IndexError, ValueError):
        return
    raise AssertionError("damaged history accepted")


def owner_cases():
    phases = [(1, "accepted verified member dispose closed queueing retired")]
    phases.extend((key, "opened shut") for key in range(2, 8))
    phases.extend([(8, "start joined"), (0, "allclosed drained")])
    raw = [(name, key) for key, steps in phases for name in steps.split()]

    def owned(events):
        n = len(events)
        header = ["owner", "0", "saved", "100", "123000", str(n), "8", str(n+1), "8"]
        return visit_care.ledger(dict(index=1, save=True, rows=[dict(kind="saved")],
            owners=[f"life\t{i}\t{step}\t{key}\t{i}" for i, (step, key) in enumerate(events, 1)]
                   + ["\t".join(header)]))

    assert len(owned(raw)["closed"]) == 8
    for skip in range(len(raw)):
        refuses(owned, raw[:skip]+raw[skip+1:])
    wrong = raw.copy()
    wrong[4] = ("closed", 2)
    refuses(owned, wrong)
    early = raw.copy()
    early[-3], early[-2] = early[-2], early[-3]
    refuses(owned, early)
    print("ownership", len(raw)+2, "refusals")


def custody_cases():
    # Two saved endpoints with the same synthetic receipt and an empty cold viewer.
    def cut(tag):
        words = [
            "cut T 1 1 3 4 5 20 True 0 False True",
            "role T 1 101 100 0 0 0 1 0 0 0 100 100 0 0", "bag T 1 pack 104 Gold 100 0 True -1",
            "role T 3 102 980 0 3 1 1 1 0 0 100 100 0 48", "bag T 3 pack 105 Gold 980 0 True -1",
            "bag T 3 pack 110 Cloth 48 0 True -1", "lot T 3 110 Gather 48 0 20 True", "shift T 3 30",
            "bill T 3 Grant Settled 0 0 1 1000 0 1", "bill T 3 Practice Settled 5 111 1 9 0 2",
            "bill T 3 Practice Settled 5 112 1 11 0 3",
            "role T 4 103 1000 0 1 0 1 0 1 0 100 100 0 0", "bag T 4 pack 106 Gold 1000 0 True -1",
            "bill T 4 Grant Settled 0 0 1 1000 0 4",
            "slot T Bandage 0 2", "slot T Cloth 12 2", "slot T Scissors 2 11", "slot T SewingKit 2 9"]
        return [line.replace(" T ", " "+tag+" ").replace(" ", "\t") for line in words]

    parent = dict(index=1, save=True, care=cut("saved"))
    child = dict(index=2, save=False, care=cut("loaded")+cut("end"))
    visit_care.continuity(child, parent)
    changes = [("110", "108"), ("111", "112"), ("980", "981"), ("True", "False"),
               ("Gather", "Sample"), ("Practice", "Purchase"), ("Scissors", "SewingKit"), ("Grant", "Sale")]
    for old, new in changes:
        sample = deepcopy(child)
        sample["care"] = [r.replace(old, new) for r in child["care"]]
        refuses(visit_care.continuity, sample, parent)
    for field in ("bill", "bag", "role", "shift", "lot", "slot"):
        sample = deepcopy(child)
        sample["care"] = [r for r in child["care"] if not r.startswith(field+"\t")]
        refuses(visit_care.continuity, sample, parent)
    print("custody", len(changes)+6, "refusals")


def pressure_cases():
    saved = json.loads(gzip.decompress((EVIDENCE/"lw338.json.gz").read_bytes()))
    for b in saved["boots"]:
        visit_display.pressure(b)
        changed = deepcopy(b)
        changed["guard"] = [r.replace("\tpulse\t", "\tend\t") for r in b["guard"]]
        refuses(visit_display.pressure, changed)
        refuses(visit_display.pressure, b, 2)
    print("guard", len(saved["boots"])*2, "refusals")


if __name__ == "__main__":
    owner_cases()
    custody_cases()
    pressure_cases()
