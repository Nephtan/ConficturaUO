"""Offline only. Exercise the strict wire allow-list before semantic checks."""
from copy import deepcopy
from hashlib import sha256
import gzip
import json
from fractions import Fraction
from pathlib import Path
import re

import lab
import umbra
import umbra_life
import tool_town
from check_tool_town import refused


def receipt(name, expected):
    path = lab.root / "docs/living-world/evidence" / (name + ".json.gz")
    raw = gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest() == expected
    return json.loads(raw)


def stopped():
    m = receipt("lw332", "7244e6bd35fa564e51892cc916cfadad7f216da7231bfa93f46bd6ca0f37c4be")
    assert not m["success"] and m["stop"] == "Unexpected observation"
    assert m["umbra"]["blockedAt"] == 0 and not m["umbra"]["custodyCredit"]
    b, = m["boots"]
    assert b["workshops"] and b["workSeconds"] == 6 and b["writeReturned"] and b["index"] == 0
    assert "town" not in b and "pair" not in b and "admission" not in m["umbra"]
    assert [r.split("\t")[2] for r in b["guard"]] == ["started","pulse","end","saved"]
    assert all(r.endswith("\t-") for r in b["guard"]) and len(b["closedCounts"]) == 4 and len(b["rows"]) == 3
    assert all(v[1:] == [4,0,0] for v in b["queues"])
    assert tool_town.pilot(m) == tool_town.CENTRE_PILOT
    assert m["registryProof"]["inputs"] == tool_town.CENTRE_COMPAT
    print("lw332 stopped during admission after the writer returned. No approved image.")
    refused(tool_town.enrollment, lab, tool_town.REJECTED)
    refused(tool_town.authorize, lab, tool_town.REJECTED)
    _, fresh = tool_town.enrollment(lab,tool_town.ARTISANS)
    test = dict(m, **fresh)
    tool_town.same_workshops(lab, test)
    for key in ("config","configuration","coreInputs","input","dependencies","helperPins","probes","dataTree"):
        refused(tool_town.same_workshops, lab, dict(test, **{key:"different"}))
    print("Registration accepts the projected pinned stage only")


def projected(b):
    # Only model the shape of the new admission. No simulated activity credit.
    v = umbra.rows(b)
    for r in v:
        if r[1:3] == ["admission","0"]:
            r[3] = "carpenter"
        if r[1] == "state" and r[4] == "lw-0":
            r[5:7] = ["Crafter","Carpentry"]
        if r[1:3] == ["skills","521"]:
            r[4:8] = ["0","0","0","500"]
        if r[1] == "opening-skills":
            r.append("500" if r[2]=="521" else "0")
    return ["\t".join(r) for r in v]


def materials():
    """Historical local screen only. A price ceiling is never a customer."""
    tools = receipt("lw321", "620cdb161cc754232a3c4226ae58cfe2b1f71ff8cf1fd9268c050f24b200c104")
    town = receipt("lw325", "8d0f3739be04d3358bbd83610dae6487cb3af562007ece73eadf97c13f15f69d")
    ceiling = {}
    for row in umbra.rows(town["boots"][1]):
        if row[1:3] == ["stamp", "pulse"]:
            break
        if row[1] == "retail" and int(row[4]) > 0:
            price = int(row[5])
            ceiling[row[3]] = min(ceiling.get(row[3], price), price)
    source = (lab.root/"Data/Scripts/Trades/Crafting/DefTinkering.cs").read_text("utf-8-sig")
    assert sha256(source.encode()).hexdigest() == "1e59b458e9027167b0f541d74e1e98ae1890d2df54e7aef869e097c0565057a6"
    lines = [s.split() for s in tools["attempts"]["ToolLevels"]["output"] if s.startswith("line ")]
    assert len(lines) == len({v[1] for v in lines}) == 20
    score, omitted = {}, set()
    for _, product, material, units, minimum in lines:
        rule = (r"AddCraft\(\s*typeof\("+product+r"\),\s*\d+,\s*([^,]+),\s*([0-9.]+),\s*([0-9.]+),"
                r"\s*typeof\("+material+r"\),\s*\d+,\s*(\d+),")
        (number, lo, hi, cost), = re.findall(rule, source)
        assert number not in ("1044258", "1046445") and units == cost and Fraction(lo) == int(minimum)
        if product not in ceiling:
            omitted.add(product)
            continue
        chance = max(0, min(1, (50-Fraction(lo))/(Fraction(hi)-Fraction(lo))))
        score[product] = ceiling[product]*chance - int(units)*ceiling[material]
    assert omitted == {"MouldingPlane", "TinkerTools", "SledgeHammer"}
    assert {k:v for k,v in score.items() if v>0} == {"Hammer":Fraction(9,5)}
    assert score["SewingKit"] == -4 and score["Scissors"] == Fraction(-1,10)
    print("Britain opening retail ceiling minus materials, before wear at 50",
          {k:round(float(v),3) for k,v in score.items()})


def wire():
    previous = None
    a = receipt("lw325", "8d0f3739be04d3358bbd83610dae6487cb3af562007ece73eadf97c13f15f69d")
    for b in a["boots"]:
        old = deepcopy(b)
        lab.town_observations(old, Path("."), b["town"], b["ticks"])
        assert umbra.evidence(lab,old) == b["verified"]
        x = dict(b, workshops=True)
        rows = projected(b)
        for key in ("town","ticks","skillCuts","verified"):
            del x[key]
        for what in (dict(b), dict(x,openingSkills=False), dict(x,toolTown="Kuldara")):
            refused(lab.town_observations, what, Path("."), rows, [])
        refused(lab.town_observations, dict(x), Path("."), b["town"], [])
        lab.town_observations(x, Path("."), rows, b["ticks"])
        assert umbra.evidence(lab,x) == b["verified"]
        umbra_life.check_skills(x, previous)
        line, = [s for s in rows if "\topening-skills\t521\topening\t" in s]
        assert line.endswith("\t500")
        for suffix in ("", "\t500\t0", "\t-1", "\tx"):
            refused(lab.town_observations, dict(x), Path("."), [line[:-4]+suffix], [])
        for skill in ("499", "501"):
            altered = dict(x)
            lab.town_observations(altered, Path("."), [s if s != line else s[:-3]+skill for s in rows], b["ticks"])
            umbra.evidence(lab, altered)
            refused(umbra_life.check_skills, altered, previous)
        previous = x
        print("Wire, crew and skill controls", b["index"], len(rows))


if __name__ == "__main__":
    assert __debug__
    stopped()
    wire()
    materials()
