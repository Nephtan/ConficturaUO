"""Offline only. Check the wire and independently reconcile the four workshops."""
from collections import Counter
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
from check_market_service import replay
from check_cycle import samples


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


def production(stream):
    """Check the actual shelf, paid items, native charge and input order across all professions."""
    actors = {"521":"Nails", "530":"SmithHammer", "542":"SewingKit", "547":"TinkersTools"}
    paid, tools, used, products, open_work = {}, {}, set(), [], {}
    for r in stream:
        action, who = r[1:3]
        if action == "cash" and r[3]=="after" and r[4] in ("Practice","Training"):
            serial, item = r[6:8]
            assert serial not in paid and r[14]=="True" and r[13]==r[8]
            before, after = [v for v in stream if v[1:3]==["shelf",who] and v[4:6]==r[5:7] and v[7]==item]
            assert before[3]=="before" and after[3]=="after"
            assert before[4:10]+before[11:] == after[4:10]+after[11:]
            assert int(before[10])-int(after[10])==int(r[8])>0
            assert int(before[12])*int(r[8])==int(r[9])>0 and r[10]=="0"
            paid[serial] = r
            if item==actors[who]:
                assert who not in tools and int(r[15])>0
                tools[who] = [serial,int(r[15])]
        if action=="made" and r[7] in ("Sample","Craft"):
            assert r[9]=="True" and r[4]==open_work[who][4]
            products.append(r)
        if action!="recipe":
            continue
        if r[3]=="try":
            assert who not in open_work and tools[who]==[r[5],int(r[6])]
            if r[7]!="0":
                assert r[7] not in used
                material = paid[r[7]]
                assert material[2]==who and material[8:10]==r[9:11] and int(material[0])<int(r[0])
                used.add(r[7])
            else:
                assert who=="521" and r[4]=="Stool" and r[8:]==["0","0","0"]
            open_work[who] = r
        else:
            start = open_work.pop(who)
            assert r[3]=="end" and r[4:6]==start[4:6] and r[7:9]==start[7:9] and r[9]=="0"
            tools[who][1] -= 1
            assert int(r[6])==tools[who][1] and int(r[0])>int(start[0])
    assert not open_work and tools.keys()==actors.keys()
    assert used.isdisjoint(t[0] for t in tools.values()) and used.union(t[0] for t in tools.values())==paid.keys()
    final = list(samples(stream))[-1]
    for who,(serial,left) in tools.items():
        current = final["assets"][int(serial)]
        assert current[0]==who and current[3]==actors[who] and int(current[7])==left
    print("paid",len(paid),"consumed",len(used),"tool uses left",tools)
    print("recorded output", Counter((v[2],v[4],v[7]) for v in products))
    return paid, products


def market():
    stream, cash, trades = replay("lw333", "5ac6aa1deccb6c860075cd71bdd2fd9d23ce741d1a5ea0c9a79e3f1e14222dfc")
    assert not trades and cash == {521:(922,8),530:(929,10),542:(943,0),547:(983,0)}
    assert not any(int(r[0])>=480000 and r[1] in ("act","recipe","cash","walk") for r in stream)
    paid, products = production(stream)
    recovered = {s[6]:int(s[9]) for s in stream if s[1]=="cash" and s[3:5]==["after","Recovery"]}
    assert recovered == {v[3]:{"Leafblade":5,"Club":4}[v[4]] for v in products if v[7]=="Sample"}
    assert sum(recovered.values())==18 and sum(int(r[9]) for r in paid.values())==198
    assert Counter(v[2] for v in stream if v[1]=="notice" and v[3]=="training-repeat")=={"530":3}

    steps = list(samples(stream))
    end = steps[-1]["assets"]
    hatchet, = [r for r in stream if r[1:5]==["cash","521","after","Purchase"]]
    assert hatchet[5:10]==["65068","1073774944","Hatchet","1","25"]
    axes = [r for r in stream if r[1:3]==["wear","521"] and r[4]==hatchet[6]]
    assert axes[0][6:8]==["48","48"] and axes[-1][6:8]==["45","48"]
    swings = [r for r in stream if r[1]=="swing"]
    assert len(swings)==9 and all(v[3:6]==[hatchet[6],"150","150"] for v in swings)
    assert sum(v[10]=="False" for v in swings)==7
    logs = {r[3]:int(r[5]) for r in stream if r[1:3]==["made","521"] and r[4]=="Log" and r[7]=="Gather"}
    assert len(logs)==7 and set(logs.values())=={5}
    assert any({z[2]:int(z[4]) for z in f["assets"].values() if z[3]=="Log"}==logs for f in steps)
    wood = [int(v[6]) for v in stream if v[1:3]==["input","521"] and v[4:6]==["1073778244","Board"]]
    assert wood==[10,1,11,2,12,3]
    milling = [r for r in stream if r[1:4]==["notice","521","continue-mill"]]
    assert len(milling)==4
    # Match both sides of each mill call to the birth. The event identifies
    # a zero yield independently of the interval balances, never the dice roll.
    cuts = [r for r in stream if r[1:4]==["use","521","mill"]]
    assert len(cuts)==14 and {r[5] for r in cuts[::2]}==logs.keys()
    for before,after in zip(cuts[::2],cuts[1::2]):
        assert before[4]=="before" and after[4]=="after" and before[5:7]==after[5:7]
        assert before[6:8]==["Log","5"] and after[7]=="0"
        if before[5]=="1073777125":
            assert before[9]==after[9]=="6"
        else:
            assert int(after[9])-int(before[9])==5
    timber = []
    for r in stream:
        if r[1:3]==["recipe","521"] and r[4]=="Stool":
            timber.append({})
        if r[1:3]==["input","521"] and r[5]=="Log":
            assert r[4] in logs and r[4] not in timber[-1] and int(r[6])==logs[r[4]]
            timber[-1][r[4]] = int(r[6])
    assert [sum(t.values()) for t in timber]==[25,25,10,10,0,0]
    assert timber[::2]==timber[1::2] and timber[2].items() < timber[0].items() < logs.items()
    stools = [v for v in products if v[4]=="Stool"]
    assert len(stools)==3 and sorted(end[int(v[3])][1] for v in stools)==["bank","bank","pack"]
    assert not any(z[3]=="Log" for z in end.values()) and end[1073778244][3:5]==("Board","3")
    assert sum(logs.values())-9*len(stools)-3==5

    output, = [v for v in products if v[2]=="547"]
    assert output[3:9]==["1073766248","Hammer","1","4138","Craft","5"]
    funding = [v[4].split("/") for v in stream if v[1:4]==["reason","547","tool-funded"]]
    bills = [v for v in stream if v[1:3]==["bill","547"] and v[6]=="65064"]
    attempts = [v for v in stream if v[1:5]==["recipe","547","try","Hammer"]]
    assert len(funding)==len(bills)==len(attempts)==2
    for r,b,t in zip(funding,bills,attempts):
        assert r==[b[7],"Hammer","1","5",b[11]] and b[7]==t[7] and b[4]=="Practice"
    assert int(attempts[1][0])<int(output[0])
    shares, = [v[4].split("/") for v in stream if v[1:4]==["reason","547","tool-share"]]
    assert shares[:7]==["end","active",output[3],"Server.Items.Hammer","Craft","1","5"]
    assert shares[8:]==[bills[1][7],"1","5","0","1",bills[1][11],"Practice","True"]
    assert end[int(output[3])][:5]==("547","pack",output[3],"Hammer","1")
    assert end[int(output[3])][7]=="45"
    listing = [v for v in stream if v[1]=="listing"]
    first = listing[0]
    assert [v[11] for v in listing]==["published"]+["current"]*41+["expired","withdrawn"]
    assert all(v[2:5]==first[2:5] and v[6:11]==[output[3],"Hammer","1","6","False"] for v in listing)
    assert first[2]=="547" and int(first[4])-int(first[3])==300*10**7 and int(shares[7])<=int(first[3])
    assert int(listing[-3][5])<int(first[4])<=int(listing[-2][5])
    assert first[3]==first[5] and all(int(r[5])<int(s[5]) for r,s in zip(listing,listing[1:]))
    goals = [v[4].split("/") for v in stream if v[1:4]==["reason","547","tool-goal"]]
    assert len(goals)==20 and all(v[2:]==["5","0",first[4] if v[1]==shares[3] else "0"] for v in goals)
    assert sum(v[1]==shares[3] for v in goals)==1
    assert not any(v[1] in ("direct","contact") or v[1]=="reason" and v[3]=="tool-request" for v in stream)
    nail, = [v for v in paid.values() if v[7]=="Nails"]
    assert int(nail[0])<int(first[0]) and nail[8:10]==["1","3"]
    for f in steps:
        if int(f["ms"])>=int(first[0]):
            held = f["assets"][int(nail[6])]
            assert held[:4]==("521","pack",nail[6],"Nails") and int(held[7])>=37
            assert f["assets"][int(output[3])]==end[int(output[3])]
    print("One funded public Hammer, no unmet compatible need, exact cold stock. No sale.")


if __name__ == "__main__":
    assert __debug__
    stopped()
    wire()
    materials()
    market()
