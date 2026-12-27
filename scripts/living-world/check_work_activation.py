"""Offline checks for the exact selector marker and the two interrupted admission attempts."""
import ast
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import MagicMock

import iron_inputs
import lab
import work_first_town as selector
from check_window import orders


def lock(runner, current):
    for label in ("lw265", "lw266", "lw267"):
        if label == current["args"]["label"]:
            break
        prior = json.loads((runner.scratch / (label + ".json")).read_bytes())
        runner.require(prior["dataTree"] == current["dataTree"] and prior["workFirst"] == current["workFirst"]
                       and prior["probes"] == current["probes"] and prior["input"] == current["input"]
                       and dict(prior["args"], label=current["args"]["label"]) == json.loads(json.dumps(current["args"])),
                       "Changed work-first candidate after admission recovery")
        if label == "lw267":
            runner.require(prior["head"] == current["head"] and prior["runner"] == current["runner"],
                           "Different registered work build")
        else:
            runner.require(len(prior["boots"]) == 1 and not prior["success"] and "pair" not in prior["boots"][0]
                           and prior["stop"] == ("Missing or extra listener" if label == "lw265" else "Unexpected observation"),
                           "Unexpected work before admission recovery")


def parse(reader, data, enabled=True):
    folder = MagicMock()
    people, slices = MagicMock(), MagicMock()
    folder.__truediv__.side_effect = [people, slices]
    slices.exists.return_value = False
    people.read_text.return_value = "\n".join(data)
    b = dict(index=0, work_first=enabled, paid_unit=True, remnant=True, defer=True, termsHeld=2)
    try:
        reader(b, folder)
    except RuntimeError as error:
        assert str(error) == "Unexpected observation"
        return None
    return b


def verify(path, number, digest):
    raw = Path(path).read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        raw = gzip.decompress(raw)
    assert sha256(raw).hexdigest() == digest
    d = json.loads(raw)
    assert not d["success"] and d["args"]["label"] == "lw" + str(number)
    assert d["head"] == "0219e501dd4a502db828370a7538e96ba1ba85ce"
    assert d["input"]["originalAccounts"] == 0 and d["input"]["included"] == 19
    selector.verify(d)
    b, = d["boots"]
    sample, = b["rows"]
    assert b["index"] == 0 and b["save"] and b["workSeconds"] == 6
    assert sample["kind"] == "started" and sample["residents"] == sample["bodies"] == sample["saves"] == 0
    assert "town" not in b and "pair" not in b and "workPair" not in d
    assert (d["stop"], b["audited"], b.get("forced", False)) == (
        ("Missing or extra listener", 0, True) if number == 265 else ("Unexpected observation", 2, False))
    return d


def modes():
    def markers(cut):
        return ["1\t%s-mode\t%s\tTrue" % (name, cut) for name in ("remnant", "paid")] + [
            "1\tterms-mode\t%s\t2" % cut, "1\twork-first\t%s\tTrue\t9" % cut]
    start, end = markers("opening"), markers("end")
    old = subprocess.check_output(["git", "show", "0219e501:scripts/living-world/lab.py"]).decode()
    node, = [n for n in ast.parse(old).body if isinstance(n, ast.FunctionDef) and n.name == "town_observations"]
    methods = dict(re=re, require=lab.require)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "old", "exec"), methods)
    previous = methods["town_observations"]
    assert parse(previous, start[:-1]+end[:-1])
    assert parse(previous, start+end) is None
    history = json.loads(gzip.decompress(Path("docs/living-world/evidence/lw242.json.gz").read_bytes()))
    opening = history["boots"][0]["town"]
    assert parse(previous, opening, False)["town"] == parse(lab.town_observations, opening, False)["town"] == opening
    replay = []
    for line in opening:
        replay.append(line)
        if "\tpaid-mode\t" in line:
            replay.extend(markers(line.split("\t")[2])[2:])
    assert parse(previous, replay) is None
    assert selector.observed(parse(lab.town_observations, replay), True)
    print(len(opening), "earlier admission rows preserved")
    assert parse(lab.town_observations, start+end, False) is None
    for changed in ("True\t8", "False\t9", "True", "True\t9\textra", "True\t9\t"):
        assert parse(lab.town_observations, start[:-1]+[start[-1].replace("True\t9", changed)]+end) is None
    for lines in (end+start, start+start+end, start+end[:-1], start[:-1]+end):
        assert not selector.observed(parse(lab.town_observations, lines), True)
    compare = "1\tcontact\t530\t521\t1000000\t701000000\tcompare\t915\tIronIngot\t7\t7"
    for held in (2, 3):
        gates = [("begin", 3), ("basic", 3-held), ("unmixed", held), ("valued", 5*held)]
        record = [compare] + ["1\tbatchstep\t530\t%s\tIronIngot\t7\t7\t%d" % step for step in gates] + [
            "1\tbatchterms\t530\t7\t7\tWoodenKiteShield\t8\t65609\t17\t4607182418800017408\t13\t48",
            "1\tbatch\t530\tIronIngot\t7\t7\t3\tWoodenKiteShield\tTrue", compare.replace("compare", "order")]
        sample = parse(lab.town_observations, start+record+end)
        assert selector.observed(sample, True) and iron_inputs.observed(sample, True)
        report = orders(sample, True)
        assert report["windowCounts"] == {"chosen": 1}
        term, = report["calls"][0]["terms"]
        assert abs(term["gain"] - 227/48) < 1e-9
    print("previous rejects selector marker, exact pair accepted, ten invalid cases rejected, both recipe reads verified")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Requires assertions")
    a = verify(sys.argv[1], 265, "ef8ccd1e96ceb28daba6acfc7b3e0c691097dd54b92528240a6b2d170a113a2a")
    b = verify(sys.argv[2], 266, "46c34f4aee78009bd8a8e5759986b5d1d08ef5abf2bac78478e012ae4c1b41e6")
    assert a["workFirst"] == b["workFirst"] and a["probes"] == b["probes"]
    print("two startup failures, zero verified G1, zero work periods")
    modes()
