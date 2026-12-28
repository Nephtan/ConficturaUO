"""Offline replay of the closed town markets, payments and custody. No lab entry."""
from collections import Counter
import gzip
import json
from hashlib import sha256
from pathlib import Path

import lab
import timer_delay
import tool_town
import umbra
import workshop_trial
import work_window
from check_cycle import difference, mining_generation, samples
from check_tool_access import observe
from check_umbra import windows
from check_umbra_return import balance


def replay(name, digest):
    data = gzip.decompress((Path(__file__).resolve().parents[2]/"docs"/"living-world"/"evidence"/
                            (name+".json.gz")).read_bytes())
    m = json.loads(data)
    assert __debug__ and sha256(data).hexdigest() == digest
    assert m["success"] and m["args"] == tool_town.expected(name)
    workshops = name == tool_town.ARTISANS
    if workshops:
        assert m["priorAdmission"] == tool_town.STOP_SHA
        assert m["umbra"]["roster"] == umbra.ARTISAN_JOBS and all(b["workshops"] for b in m["boots"])
        tool_town.same_workshops(lab, m)
    else:
        assert tool_town.pilot(m) == tool_town.PILOT and m["registryProof"]["inputs"] == tool_town.COMPAT
    first, work, cold = m["boots"]
    chain = m["umbra"]
    assert chain["workClean"] and not chain.get("suspect") and chain["coldFiles"] == 66
    assert [len(batch) for batch in chain["beforeLoad"]] == [43, 66]
    assert first["pair"]["manifest"] == chain["admission"]["manifest"]
    assert work["savedHashes"] == chain["beforeLoad"][1] == chain["finalHashes"]
    for b in m["boots"]:
        assert not windows(b) and umbra.evidence(lab, b) == b["verified"]
        if b["save"]:
            mining_generation(m, b)
        assert timer_delay.verify(b, True, before_dequeue=b is work) == b["timingProof"]
    tested = sum(max(0,len(work[k])-4*stride)*n for stride in (1,3)
                 for k,n in (("rows",2),("queues",3)))
    print(name, m["toolTown"]["name"], "windows", tested, work["workProof"])
    stream = umbra.rows(work)
    frames = list(samples(stream))
    old = list(samples(umbra.rows(first)))[-1]
    restored = list(samples(umbra.rows(cold)))
    for before, after in ((old, frames[0]), (frames[-1], restored[0]), (frames[-1], restored[-1])):
        change = difference(before, after)
        assert not any(n for k,n in change.items() if k not in ("outings","resting"))
        assert before["assets"] == after["assets"] and before["lots"] == after["lots"]
    assert workshop_trial.cold_book(m["boots"], True) == chain["coldBook"]
    assert len(work_window.replay([first, work])) == chain["coldBook"]["total"]
    totals, trades, _ = balance(work, set(), sum(r[1]=="bill" for r in stream))
    print("cold",len(restored[0]["assets"]),len(restored[0]["lots"]),sum(sum(pair) for pair in totals.values()))

    def inventory(b, cut):
        return [(row[2],row[3],row[4].split("/",1)[1]) for row in umbra.rows(b) if row[1]=="reason" and
                row[3] in ("tools","tool-goal","tool-share") and row[4].startswith(cut+"/")]

    stock = inventory(work,"end")
    assert stock == inventory(cold,"opening") == inventory(cold,"end")
    assert tool_town.digest(stock) == work["toolSeal"] == cold["toolSeal"]
    goals = {detail.split("/")[0]:detail.split("/")[1:] for _,key,detail in stock if key=="tool-goal"}
    assert len(goals)==20
    if not workshops:
        assert all(g==["5","0","0"] for g in goals.values())
        assert not any(key=="tool-share" for _,key,_ in stock)
    print("goals",len(goals),Counter(tuple(g) for g in goals.values()))
    print("activity",Counter(v[1] for v in stream if v[1] in
                             ("recipe","direct","contact","made","listing","swing","batch")))
    for actor, role in sorted(work["verified"]["people"].items()):
        rows = [v for v in stream if v[2]==actor]
        access = observe(work, int(actor), 480000)
        print(role, actor, "no prospect",sum(v[1:4]==["notice",actor,"no-prospect"] for v in rows),
              "tool trips", {k:v for k,v in access["stages"].items() if v})
        preview = [p for road in access["checks"] for p in road["preview"] if p[4]!="open"]
        print("routes",Counter((p[1],p[2],p[4]) for p in preview), "nodes",sum(p[3] for p in preview))
        print("primary",Counter((v[6],v[7],v[9]) for v in rows if v[1]=="primary" and v[3]=="search"))
        print("stock",Counter(v[3] for v in rows if v[1]=="reason" and v[3] in ("tool-request","tool-funded")))
        for item in access["purchases"]:
            held = restored[0]["assets"].get(item["serial"])
            print(item["vendor"],item["price"],item["kind"],item["serial"],item["uses"],"cold",held,
                  "later events",len(item["use"]))
    return stream, totals, trades


if __name__ == "__main__":
    left, cash, trades = replay("lw324","75e616d026e2c2259de8710eb8d737a02366f44ff56adc4da038e9d4d4fd54ce")
    assert not trades and cash == {521:(1000,0),530:(977,0),542:(991,0),547:(1000,0)}
    for phase, kits in (("before",12),("after",11)):
        stock = {int(r[6]):(r[7],int(r[9]),int(r[10]),int(r[12])) for r in left
                 if r[1:6]==["shelf","542",phase,"65251","1073760002"]}
        assert stock[1] == ("SewingKit",2913,kits,9)
        assert stock[43] == ("Cloth",259,5,2) and stock[46] == ("UncutCloth",5,457,3)
    assert not any(r[1:5]==["primary","542","search","65251"] and r[7]=="input" for r in left)

    right, cash, trades = replay("lw325","8d0f3739be04d3358bbd83610dae6487cb3af562007ece73eadf97c13f15f69d")
    assert not trades and cash == {521:(1000,0),530:(929,0),542:(943,30),547:(993,0)}
    for stream in (left, right):
        assert not any(r[1] in ("listing","direct","swing") or
                       (r[1]=="reason" and r[3] in ("tool-request","tool-funded")) for r in stream)
        assert not any(int(r[0])>=480000 and r[1] in ("act","recipe","cash","walk") for r in stream)
    for actor, tool, charges, count in (("530","1073757372",74,2),("542","1073757900",56,2),("547","1073757901",27,0)):
        rows = [r for r in right if r[2]==actor]
        paid, = [r for r in rows if r[1]=="cash" and r[3:5]==["after","Practice"]]
        assert paid[6] == tool and int(paid[15]) == charges
        tries = [r for r in rows if r[1]=="recipe"]
        assert len(tries)==2*count
        for i in range(count):
            entry, end = tries[2*i:2*i+2]
            assert (entry[3],end[3])==("try","end") and entry[5]==end[5]==tool
            assert entry[4]==end[4] and int(entry[6])==charges-i==1+int(end[6])
            assert entry[7:9]==end[7:9] and int(end[9])==0
            bill, = [r for r in rows if r[1]=="cash" and r[3:5]==["after","Training"] and r[6]==entry[7]]
            assert int(paid[0])<int(bill[0])<int(entry[0])<int(end[0])
            assert bill[8:10]==entry[9:11]
        assert int(list(samples(right))[-1]["assets"][int(tool)][7])==charges-count
    pairs = [r for r in right if r[1:3]==["made","542"] and r[4]=="LeatherSandals"]
    returned = [r for r in right if r[1:6]==["cash","542","before","Recovery","65001"]]
    assert len(pairs)==len(returned)==2
    for product, sale in zip(pairs,returned):
        assert product[3]==sale[6] and product[7:9]==["Sample","24"]
        assert int(product[0])<int(sale[0]) and sale[7:10]==["LeatherSandals","1","15"]
    searches = Counter(r[4] for r in right if r[1:4]==["primary","547","search"] and r[7]=="input")
    assert len(searches)==13 and set(searches.values())=={14} and "65064" not in searches
    assert [int(r[10]) for r in right if r[1:3]==["shelf","530"] and r[4]=="65064" and
            r[7]=="IronIngot"]==[27,27,27,22,22,17]
    print("Two paid training samples, no resident tool sale")
