"""Reconcile the single registered Britain community from its closed, anonymous receipt."""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path

import lab
import timer_delay
import tool_town as town
import umbra
import work_boundary
import work_window
import workshop_trial
from check_cycle import difference, mining_generation, samples
from check_umbra import windows
from check_umbra_return import balance


def stock(boot, mark):
    entries = [(r[2], r[3], r[4].split("/",1)[1]) for r in umbra.rows(boot) if
               r[1] == "reason" and r[3] in ("tools","tool-goal","tool-share") and r[4].startswith(mark+"/")]
    if mark == "end":
        assert boot["toolSeal"] == town.digest(entries)
    return entries


def timeline(meta):
    assert __debug__ and town.combined(meta) and meta["args"]["label"] == town.COMMUNITY
    assert meta["source"] == meta["head"] and meta["args"]["cpu"] == "dual"
    assert town.pilot(meta) == town.COMMUNITY_PILOT and meta["registryProof"]["inputs"] == town.COMMUNITY_COMPAT
    assert meta["listenerPreflight"] == dict(exclusive=True, observed=1, released=True)
    assert "priorAdmission" not in meta and "miningCut" not in meta and not meta["edits"]
    assert meta["input"]["originalAccounts"] == 0 and meta["registryProof"]["files"] == 6775
    chain = meta["umbra"]
    assert chain["roster"] == umbra.ARTISAN_JOBS and chain["starts"] == 1
    assert meta["success"] and not chain.get("suspect") and chain["workClean"] and chain["coldFiles"] == 66
    assert [len(batch) for batch in chain["beforeLoad"]] == [43,66,66]
    boots = meta["boots"]
    assert [b["workSeconds"] for b in boots] == [6,480,480,8]
    assert boots[0]["pair"]["manifest"] == chain["admission"]["manifest"]
    assert chain["beforeLoad"][-1] == chain["finalHashes"]
    previous, totals, tickets, tests = None, {}, set(), 0
    for i, b in enumerate(boots):
        assert b["index"] == i and b["save"] == b["writeReturned"] == (i < 3)
        assert not b["prepared"] and not b["gapCut"] and b["workshops"] and b["work_first"] and b["paid_unit"]
        assert b["audited"] and b["forceCompile"] and not any(r["clients"] for r in b["rows"])
        assert not windows(b) and umbra.evidence(lab,b) == b["verified"] and b["verified"]["drops"] == 0
        assert timer_delay.verify(b, True, before_dequeue=i in (1,2)) == b["timingProof"]
        assert work_boundary.verify(b) == b["workProof"]
        tests += sum(max(0,len(b[key])-4*stride)*n for stride in (1,3) for key,n in (("rows",2),("queues",3)))
        if i < 3:
            mining_generation(meta, b)
            assert b["book"]["reader"] == workshop_trial.READER
            if i:
                assert b["savedHashes"] == chain["beforeLoad"][i]
        if i:
            # The last read-only boot reports the preceding manifest of its unchanged HEAD.
            assert b["previous"] == boots[i-1 if i < 3 else 1]["pair"]
            assert stock(boots[i-1],"end") == stock(b,"opening")
            assert b["skillCuts"]["opening"] == boots[i-1]["skillCuts"]["end"]
        stream = umbra.rows(b)
        first, last = umbra.frames(b)
        if previous:
            delta = difference(previous,first)
            assert delta == b["coldDelta"] and all(k in ("resting","outings") or v==0 for k,v in delta.items())
            assert previous["assets"] == first["assets"] and previous["lots"] == first["lots"]
        if i == 3:
            assert stock(b,"end") == stock(b,"opening")
            assert first["assets"] == last["assets"] and first["lots"] == last["lots"]
            assert b["skillCuts"]["opening"] == b["skillCuts"]["end"]
        if i in (1,2):
            assert not any(int(v[0]) >= 480000 and v[1] in ("act","walk","recipe","cash","made","direct") for v in stream)
        totals, trades, _ = balance(b, tickets, sum(v[1]=="bill" for v in stream))
        assert not trades
        previous = last
    assert chain["coldBook"] == workshop_trial.cold_book(boots)
    assert len(tickets) == len(work_window.replay(boots[:-1])) == chain["coldBook"]["total"]
    print("Window checks", tests, "tickets", len(tickets), "assets", len(last["assets"]), "lots", len(last["lots"]))
    assert tests == 1736 and len(tickets) == 47
    return totals


def activity(meta):
    for boot in meta["boots"][1:3]:
        stream = umbra.rows(boot)
        print("Period", boot["index"])
        seen = {}
        for r in stream:
            if r[1] == "recipe":
                who = r[2]
                if r[3] == "try":
                    assert who not in seen
                    seen[who] = r
                else:
                    begin = seen.pop(who)
                    assert r[3] == "end" and begin[4:6] == r[4:6] and begin[7:9] == r[7:9]
                    assert int(r[6])+1 == int(begin[6])
        assert not seen
        for actor, role in sorted(boot["verified"]["people"].items()):
            entries = [r for r in stream if r[2] == actor]
            print(role, actor, "steps",sum(v[1]=="walk" and v[20]=="True" for v in entries),
                  "production",Counter((v[4],v[7]) for v in entries if v[1]=="made" and v[7] in ("Craft","Sample")),
                  "attempts", Counter(v[4] for v in entries if v[1]=="recipe" and v[3]=="try"))
            print("cash", Counter((v[4],v[7],int(v[9])) for v in entries if v[1]=="cash" and v[3]=="before"))
            print("public", Counter((v[7],v[9],v[11]) for v in entries if v[1]=="listing"))


def supply(meta):
    """Pair each attempt with paid input and wear, then follow the surviving tool by identity."""
    boots = meta["boots"][1:3]
    first, second = (umbra.rows(b) for b in boots)
    events = first + second
    paid = {v[6]:v for v in events if v[1]=="cash" and v[3]=="after" and v[4]=="Practice"}
    bills = {v[7]:v for v in events if v[1:3]==["bill","547"] and v[4]=="Practice" and v[6]=="65064"}
    funded = [v[4].split("/") for v in events if v[1:4]==["reason","547","tool-funded"]]
    tries = [v for v in events if v[1:5]==["recipe","547","try","Hammer"]]
    ends = [v for v in events if v[1:5]==["recipe","547","end","Hammer"]]
    assert len({r[0] for r in funded}) == len(funded) == len(bills) == len(tries) == len(ends)
    gear, = [v for v in paid.values() if v[7]=="TinkersTools"]
    hits = []
    for i,(f,start,end) in enumerate(zip(funded,tries,ends)):
        cash, ticket = paid[f[0]], bills[f[0]]
        assert cash[2]=="547" and cash[5]=="65064" and cash[7:10]==["IronIngot","1","5"]
        assert int(cash[0]) <= int(start[0]) < int(end[0])
        assert f==[ticket[7],"Hammer","1","5",ticket[11]]
        assert start[5]==gear[6]==end[5] and int(start[6])==35-i==int(end[6])+1
        assert start[7:]==[f[0],"1","1","5"] and end[7:]==[f[0],"1","0","5"]
        rows = first if i<9 else second
        made = [v for v in rows if v[1:3]==["made","547"] and v[4]=="Hammer" and
                int(start[0])<=int(v[0])<=int(end[0])]
        if made:
            result, = made
            assert result[5:9]==["1","4138","Craft","5"]
            hits.append((i+1, result[3]))
    assert len(funded)==12 and [i for i, serial in hits]==[9,10]
    print("Hammer attempt numbers and outputs",hits, "spent on iron",5*len(funded))
    nail, = [v for v in paid.values() if v[7]=="Nails"]
    assert nail[2]=="521" and nail[8:10]==["1","3"]
    assert not any(v[1] in ("direct","contact") or v[1:4]==["reason","547","tool-request"] for v in events)
    for b,rows in zip(boots,(first,second)):
        allrows = [r for r in rows if r[1]=="listing"]
        starts = [i for i,r in enumerate(allrows) if r[11]=="published"]
        assert starts and not starts[0]
        for lo,hi in zip(starts,starts[1:]+[len(allrows)]):
            listing = allrows[lo:hi]
            lead = listing[0]
            assert all(v[2:5]==lead[2:5] and v[6:11]==[lead[6],"Hammer","1","6","False"] for v in listing)
            assert lead[2]=="547" and lead[11]=="published" and lead[3]==lead[5]
            assert int(lead[4])-int(lead[3])==300*10**7
            assert any(item==lead[6] for _,item in hits)
            assert int(lead[5]) <= int(listing[-1][5])
            if listing[-1][11]=="withdrawn":
                assert listing[-2][11]=="expired" and int(listing[-2][5])>=int(lead[4])
            endms = int(listing[-1][0]) if listing[-1][11]!="current" else 480000
            overlap = [s for s in samples(rows) if int(lead[0]) <= int(s["ms"]) <= endms]
            for s in overlap:
                held = s["assets"][int(nail[6])]
                assert held[:4]==("521","pack",nail[6],"Nails") and int(held[7])>0
                assert s["assets"][int(lead[6])][:4]==("547","pack",lead[6],"Hammer")
            print("Publication",lead[6],lead[0],listing[-1][0],listing[-1][11],"observations with Nails",len(overlap))
    sales = [v for v in second if v[1:6]==["cash","547","before","Sale","65068"]]
    assert len(sales)==2
    for i,sold in enumerate(sales):
        assert sold[6]==hits[i][1] and sold[7:10]==["Hammer","1","7"]
        assert sold[13:16]==["1","True",("54","28")[i]]
        shelf = [r[3:4]+r[10:12] for r in second if r[1]=="shelf" and r[5]==sold[6] and r[7]=="Hammer"]
        assert shelf==[["before","13","13"],["after","13","13"]]
    expired, = [v for v in second if v[1]=="listing" and v[11]=="expired"]
    assert expired[6]==sales[1][6]
    assert int(sales[0][0]) < int(paid[funded[9][0]][0]) < int(expired[0]) < int(sales[1][0])
    assert all(int(paid[f[0]][0])>int(sales[1][0]) for f in funded[10:])
    assert not any(int(item) in umbra.frames(boots[-1])[1]["assets"] for _, item in hits)
    receipts = set(bills) | {x[6] for x in first if x[1]=="cash" and x[4]=="Training" and x[2]=="530"}
    iron = [r for r in events if r[1]=="shelf" and r[4]=="65064" and r[7]=="IronIngot" and
            r[5] in receipts]
    previous = 27
    for a,z in zip(iron[::2],iron[1::2]):
        assert a[3]=="before" and z[3]=="after" and a[4:10]==z[4:10] and a[11:]==z[11:]
        assert int(a[10])==previous and a[11:13]==["27","5"]
        previous -= 5 if a[2]=="530" else 1
        assert int(z[10])==previous
    assert len(iron)==2*(len(funded)+2)
    assert previous==5
    for b in boots:
        goal, = [value for _,kind,value in stock(b,"end") if kind=="tool-goal" and value.startswith("Server.Items.Hammer/")]
        assert goal.split("/")[1:3]==["5","0"]
    print("Remaining at shared iron counter",previous,"of 27")


def timber(meta):
    """Independently conserve gathered logs and boards, separate from the two purchased lessons."""
    for b in meta["boots"][1:3]:
        rows = [r for r in umbra.rows(b) if r[2]=="521"]
        opening, end = umbra.frames(b)
        def inventory(frame):
            out = Counter()
            for item in frame["assets"].values():
                if item[0]=="521":
                    out[item[3]] += int(item[4])
            return out
        old, now = inventory(opening), inventory(end)
        cut = sum(int(r[5]) for r in rows if r[1]=="made" and r[4]=="Log" and r[7]=="Gather")
        mills = [r for r in rows if r[1:4]==["use","521","mill"]]
        assert len(mills)%2==0
        spent = produced = 0
        for a,z in zip(mills[::2],mills[1::2]):
            assert (a[4],z[4])==("before","after") and a[5:7]==z[5:7]
            used, yield_count = int(a[7])-int(z[7]), int(z[9])-int(a[9])
            assert 0<=yield_count<=used
            spent += used
            produced += yield_count
        assert old["Log"]+cut-spent==now["Log"]
        products = {r[3]:r[4] for r in rows if r[1]=="made" and r[7]=="Craft"}
        sales = {r[6]:r[7] for r in rows if r[1]=="cash" and r[3:5]==["before","Sale"]}
        assert sales.items() <= products.items()
        assert all(r[8:10]==["1","3"] and r[5]=="65068" for r in rows if r[1]=="cash" and r[3:5]==["after","Sale"])
        for serial, name in products.items():
            if serial in sales:
                assert int(serial) not in end["assets"]
            else:
                assert end["assets"][int(serial)][3]==name
        assert all(name in ("Stool","FootStool") for name in products.values())
        assert old["Board"]+produced==9*len(products)+now["Board"]
        if b["index"]==2:
            first = next(r for r in rows if r[1:5]==["recipe","521","try","FootStool"])
            assert int(first[0]) < min(int(r[0]) for r in rows if r[1]=="made" and r[4]=="Log")
            assert old["Log"]==15 and old["Board"]==1 and first[9]=="10"
        print("Logs cut, milled, boards produced, wood loss", cut,spent,produced,spent-produced,
              "retained",now["Log"],now["Board"], "sales",Counter(sales.values()))


def retail(meta):
    """Distinguish positive public rows from physical stock and a price from permission to sell."""
    snapshots = []
    for boot in meta["boots"]:
        rows = umbra.rows(boot)
        count = 0
        for index, shop in enumerate(rows):
            if shop[1:3]!=["shop","65068"]:
                continue
            assert shop[3:8]==["Carpenter","1","3042","1049","5"]
            assert shop[-3:]==["True","True","639340715320198750"]
            items = {}
            for v in rows[index+1:]:
                if v[1]!="retail":
                    break
                assert v[2]==shop[2] and v[3] not in items and int(v[4])>0
                items[v[3]] = tuple(map(int, v[4:6]))
            snapshots.append(items)
            count += 1
        assert count==2
    assert [len(s) for s in snapshots]==[10,10,12,12,9,9,8,8]
    assert [s.get("Hammer") for s in snapshots]==[(13,17)]*6+[None]*2
    assert [s["Nails"] for s in snapshots]==[(14,3)]*3+[(13,3)]*5
    assert [s["Board"] for s in snapshots]==[(17,5)]*3+[(7,5)]*5
    assert [s["Hatchet"] for s in snapshots]==[(12,25)]*3+[(11,25)]*5
    assert snapshots[5].keys()-snapshots[6].keys()=={"Hammer","Inshave","MouldingPlane","SmoothingPlane"}
    assert snapshots[6].keys()-snapshots[5].keys()=={"DrawKnife","Scorp","Saw"}
    rows = umbra.rows(meta["boots"][1])
    assert all(v[5:7]==["Crafter","Carpentry"] for v in rows if v[1:3]==["state","521"])
    lots = {}
    quotes = []
    for r in rows:
        if r[1:3]==["made","521"] and r[7]=="Gather":
            lots[r[3]] = r[4]
        if r[1:4]==["bid","521","65068"] and r[6] in ("Log","Board") and r[-1]=="pricedLine":
            assert lots[r[5]]==r[6] and r[7]==r[8]
            quotes.append(r)
    assert len(quotes)==24 and len({r[5] for r in quotes})==13
    print("Positive hammer listings at paired reads", [s.get("Hammer") for s in snapshots])
    print("Raw timber evaluations outside resident sale authority",Counter(v[6] for v in quotes))


def main():
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw347.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert __debug__ and sha256(raw).hexdigest()=="b2193a3a2d3da465ba8df5f6c4a28be6687a9f46c8582a25dd29fe0a06e7452c"
    m = json.loads(raw)
    assert m["head"]=="a5f459736bb301b6130d0ab425f5b4d799eaf057"
    totals = timeline(m)
    activity(m)
    supply(m)
    timber(m)
    retail(m)
    assert totals=={521:(922,19),530:(937,10),542:(943,0),547:(933,14)}
    cash = Counter()
    for boot in m["boots"][1:3]:
        for row in umbra.rows(boot):
            if row[1]=="cash" and row[3]=="after":
                cash[row[4]] += int(row[9])
    assert cash==dict(Grant=4000,Training=148,Practice=92,Purchase=25,Sale=29,Recovery=14,Deposit=43)
    assert sum(sum(p) for p in totals.values())==4000-148-92-25+29+14
    print("Cold gold", sum(sum(p) for p in totals.values()))


if __name__=="__main__":
    main()
