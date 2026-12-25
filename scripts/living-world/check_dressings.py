"""Distinguish serialized backing state from the public value and the two native backpack updates."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import check_boundaries
import check_custody
import check_machine
import check_scale
from check_scale import read, row

fields = "case kind amount art stored public legacy modern graphic label charges same cross".split()


def check(data):
    assert data["args"]["probe"] == "Dressings" and data["args"]["world"] == "empty" and data["success"]
    assert check_machine.check(data)
    assert len(data["boots"]) == 3 and [x["save"] for x in data["boots"]] == [True, True, False]
    initial = (0, 1321, 2213, 2213, 0, 1123)
    records = []
    for b in data["boots"]:
        # Session sets ended and uses Core.Kill(false). The supervisor requires its shutdown marker.
        assert b["exit"] == 0xffffffff and b["forceCompile"] and b["audited"] and not b.get("forced")
        assert all(x["clients"] == x["accounts"] == 0 for x in b["rows"])
        run = [row(fields, x.split("\t")) for x in b["dressings"]]
        assert len(run) == 6 and b["index"] == len(records)
        for i, entry in enumerate(run):
            assert entry["case"] == i and entry["kind"] == ("Bandage" if i < 2 else "EnhancedBandage")
            assert entry["amount"] == (3, 7, 5, 9, 4, 2)[i] and entry["art"] == 0xE21
            assert entry["public"] == entry["legacy"] == entry["modern"] == entry["charges"] == 0
            assert entry["graphic"] == 0 and entry["label"] == int(i >= 2)
            assert entry["same"] == "True" and entry["cross"] == "False"
        records.append(tuple(x["stored"] for x in run))
    assert records[0] == initial and records[1] == records[2] and records[1][:2] == (0, 0)
    print("stored", records, "18/18 public and packet hues zero, type, amount, parent and stack controls intact")
    return records[0][2:] == records[-1][2:]


def paired(control, candidate, local):
    changed = "Data/Scripts/Items/Trades/Misc/Bandage.cs"
    assert not control["edits"] and set(candidate["edits"]) == {changed}
    for name in ("source", "dataTree", "helperPins", "runner", "probes", "coreInputs", "logical", "buildTool"):
        assert control[name] == candidate[name], name
    for name in ("arch", "cpu", "periods", "seconds", "world"):
        assert control["args"][name] == candidate["args"][name]
    for i, (before, after) in enumerate(zip(control["boots"], candidate["boots"])):
        for a, b in zip(before["dressings"], after["dressings"]):
            a, b = row(fields, a.split("\t")), row(fields, b.split("\t"))
            raw, saved = a.pop("stored"), b.pop("stored")
            assert a == b
            if i == 0 or b["kind"] == "Bandage":
                assert raw == saved
            else:
                assert raw == 0
    if local:
        source = Path(changed).read_bytes()
        assert sha256(source).hexdigest() == candidate["edits"][changed]
        original = subprocess.check_output(["git", "show", control["source"] + ":" + changed])
        # Check the entire source outside the v0 post-read normalization.
        old = original.decode().splitlines()
        new = source.decode().splitlines()
        index = old.index("            int version = reader.ReadInt();") + 1
        assert old[:index] == new[:index] and old[index+1:] == new[index+5:]
        assert old[index].strip() == new[index+4].strip() == "Hue = 0;"
        assert new[index+3].strip() == "if (!(this is EnhancedBandage))"
    print("Matched enhanced backing preservation with unchanged ordinary and packet controls")


def populated(before, after, edits):
    assert not before["edits"] and after["edits"] == edits
    for name in ("source", "dataTree", "helperPins", "runner", "probes", "coreInputs", "logical", "buildTool"):
        assert before[name] == after[name], name
    for key in (set(before["args"]) | set(after["args"])) - {"label", "overlay"}:
        assert before["args"][key] == after["args"][key]
    assert after["args"]["twice"] and after["args"]["world"] == "frozen"
    for data in (before, after):
        assert check_machine.check(data) and check_scale.check(data)
        check_custody.check(data)
    cases = [d["boots"][1]["custody"] for d in (before, after)]
    hues = [dict(d["commonTypes"].get("item-hue", [])) for d in cases]
    assert all(sum(h.values()) == d["counts"].get("item-hue", 0) for h, d in zip(hues, cases))
    assert hues[0].get("Server.Items.EnhancedBandage") == 2
    assert hues[0] == dict(hues[1], **{"Server.Items.EnhancedBandage": 2})
    assert "Server.Items.EnhancedBandage" not in hues[1]
    # Exclude personal data. This compares two anonymous populations and counts of changes,
    # not a serial-level identity match across independently timed runs.
    assert cases[0]["bags"] == cases[1]["bags"]
    for case in cases:
        for key in ("playerInventory", "cloneInventory", "secured"):
            assert set(case["changed"].get(key, {})).issubset({"art", "hue"})
    assert cases[0]["changed"]["secured"] == {"hue": 2}
    assert not cases[1]["changed"].get("secured")
    print("populated hue transitions", hues, flush=True)
    for data in (before, after):
        check_boundaries.check(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="+")
    parser.add_argument("--pair", action="store_true")
    parser.add_argument("--source-check", action="store_true")
    parser.add_argument("--populated", nargs=2)
    args = parser.parse_args()
    results = [read(f) for f in args.paths]
    retained = [check(data) for data in results]
    if args.pair:
        assert retained == [False, True]
        paired(*results, args.source_check)
        if args.populated:
            populated(*[read(path) for path in args.populated], results[1]["edits"])
    else:
        assert not args.source_check and not args.populated
        print("enhanced backing retained", retained)
