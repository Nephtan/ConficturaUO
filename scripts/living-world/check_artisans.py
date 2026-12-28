"""Offline only. Exercise the strict wire allow-list before semantic checks."""
from copy import deepcopy
from hashlib import sha256
import gzip
import json
from pathlib import Path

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
