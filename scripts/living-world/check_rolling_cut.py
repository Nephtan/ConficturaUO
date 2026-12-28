"""Offline only. Read the incomplete interval without supplying any absent end or return."""
from collections import Counter
import gzip
from hashlib import sha256
import json

import lab
import timer_delay
import umbra
import umbra_life as life
import workshop_trial as trial
from check_cycle import samples
from check_market_return import field, market_inputs
from check_offers import book, outcome
from check_umbra import windows
from check_umbra_return import balance
from check_workshop_results import seller_task, use_chain

SOURCE = "417e4b7eaab98c1db8c4b4dc83802965ad416f87"
RAW = "c17a66e83887fbf4ed12bd72ea58611f8bac0514e463136324e793da5128782c"
COMPRESSED = "71508924ec9ef9a84a1d3ec56fe0166fdd743938011cb59b15ab084f9fd3f3f5"


def dispatch(b):
    headers, packed = timer_delay.decode(b)
    q = list(timer_delay.RECORD.iter_unpack(packed))
    assert len(q) == 174723 and len(headers) == len(b["rows"]) == 94
    hz = b["timerHz"]
    assert hz == 10_000_000 and [r[13] for r in q] == list(range(1,len(q)+1))
    assert all(r[0] < r[1] and r[10] <= r[1] and 0 < r[11] <= r[12] <= r[2] <= r[3] <= r[16] for r in q)
    assert all(r[16] <= r[14] <= r[7] <= r[8] <= r[17] for r in q[:174491])
    tail = q[174491]
    assert 0 < tail[16] <= tail[14] <= tail[7] and not tail[8] and not tail[17]
    assert all(not any(r[4:9]+r[14:16]+r[17:]) for r in q[174492:])
    assert tail[15] == 8893 and tail[4:6] == (253,231)
    assert sum(r[15]==8893 for r in q) == 22
    done = [list(map(int,row.split("\t")[1:])) for row in b["timerAudit"] if row.startswith("done\t")]
    assert len(done)==8852 and all(x[0]==n and x[1]==x[2] and x[3]==0 for n,x in enumerate(done,1))
    assert sum(x[1] for x in done) == 174365 and q[174364][15] == headers[-1][1] == 8852
    # Stopwatch origin must explain every unrounded interval within which
    # Session read its integer milliseconds, including the first report.
    lo, hi = 0, headers[0][6]
    for n,(h,row) in enumerate(zip(headers, b["rows"], strict=True),1):
        assert n == h[0] == h[15] and h[6] <= h[7] <= h[8] and h[10]==hz
        lo = max(lo,h[7]-(row["ms"]+1)*10000+1)
        hi = min(hi,h[8]-row["ms"]*10000)
    assert lo <= hi
    early = [(start+480*hz-tail[7])/10000 for start in (lo,hi)]
    assert 62 < early[0] <= early[1] < 65
    print("Unreturned dispatch",tail[13],"ms before work limit",early)
    pulse = q[headers[1][3]-1]
    assert pulse[9] == 4 and pulse[7] <= headers[1][6] <= headers[1][14] <= pulse[8]
    anchor = pulse[0]-5*hz
    assert anchor-headers[0][9] == 15023
    assert [r[13] for r in q if r[0]==anchor+480*hz] == [tail[13]] and tail[9] == 6
    print("Unique nominal End match. Selection past due ms", (tail[1]-tail[0])/10000,
          "wall difference from dispatch clock ms", (tail[6]-headers[0][9]-tail[7]+headers[0][8])/10000)
    jumps = [(v[13],(v[6]-u[6])/10000,(v[7]-u[7])/10000) for u,v in zip(q,q[1:])
             if v[7] and abs(v[6]-u[6]-v[7]+u[7])>hz]
    assert len(jumps)==1 and jumps[0][0]==154680
    before, after = q[154678:154680]
    assert abs(after[1]-before[1]-after[11]+before[11]) > hz
    frames = list(samples(umbra.rows(b)))
    changes = [(a["ms"],z["ms"],(z["utc"]-a["utc"])/10000-z["ms"]+a["ms"])
               for a,z in zip(frames,frames[1:]) if abs((z["utc"]-a["utc"])/10000-z["ms"]+a["ms"])>1000]
    assert len(changes)==1 and 1524 < changes[0][2] < 1526
    print("Adjacent start wall/timer intervals ms",jumps,"Town UTC vs elapsed",changes)
    print("No credit for callback identity, terminal return or unreported slices.")


def trade(d, b):
    rows = umbra.rows(b)
    end = list(samples(rows))[-1]
    assert end["mark"]=="pulse" and end["ms"]==476595 and rows[-1][:2]==["476596","flush"] and len(end["assets"])==45 and len(end["lots"])==17
    seen = set()
    liquid, peer, moves = balance(b,seen,35)
    assert len(seen)==35 and len(moves)==33 and all(ok for _,ok,*_ in moves)
    assert liquid == {521:(998,17),530:(915,31),542:(1000,0),547:(933,0)}
    assert sum(sum(v) for v in liquid.values()) == 3894
    field(rows,"521")
    assert end["assets"][1073757395][0:5]==("521","pack","1073757395","Shovel","1")
    assert end["assets"][1073757395][-1]=="20"
    miner = [r for r in rows if r[1:3]==["made","521"]]
    assert sum(int(r[5]) for r in miner if r[7]=="Gather")==30
    assert sum(int(r[5]) for r in miner if r[7]=="Smelt")==34
    assert end["assets"][1073775559][:5] == ("521","pack","1073775559","IronIngot","7")
    stock = [(m["id"],m["kind"],m["units"],m["gold"],delta) for m,ok,delta,*_ in moves
             if ok and m["counterparty"]==65610 and m["product"]=="IronIngot"]
    assert [r for r in stock if r[0]==521]==[(521,"Sale",i,i,i) for i in (10,4,3)]
    assert Counter((who,n,c,k) for who,t,n,c,k in stock if who!=521)=={(530,5,25,-5):2,(547,1,5,-1):12}
    shelf = [r for r in rows if r[1]=="ironorder" and r[3]=="65610"]
    assert len({r[6] for r in shelf}) == 1
    assert shelf[0][7:]==["deficit","65","65","0","False"] and shelf[-1][7:]==["deficit","60","65","0","False"]
    assert 65+sum(r[-1] for r in stock)==60
    offers,ms,utc = book(b)
    first, second = offers
    assert outcome(first,ms,utc)["end"]=="terms" and first["item"]==1073761784
    veto, = [r for r in first["events"] if r["stage"]=="terms"]
    assert veto["clock"]-first["opened"] == 558793319 and not first["deals"]
    assert ["202388","bid","521","65610","Blacksmith","1073761784","IronIngot","4","4","refillLine"] in rows
    assert peer==[(530,521,1073774429,"IronIngot",10,10)] and outcome(second,ms,utc)["end"]=="settled"
    sale, = [r for r in rows if r[1:3]==["bill","521"] and r[7]=="1073774429"]
    paid, = [r for r in rows if r[1:3]==["direct","530"] and r[8]=="paid"]
    assert int(sale[11])-second["opened"]==643161889 and int(paid[0])-second["posted"]==62798
    seller_task(b,second)
    purchases, goods = use_chain(d,{1073774429:(10,10)})
    assert purchases[0]["uses"]==[(1,450488,"WoodenKiteShield",6,1073778162)]
    assert [(r[3],r[4],r[6]) for r in rows if r[1:3]==["input","530"] and int(r[0])>443109]==[
        ("try","1073777140","2"),("try","1073774429","10"),("end","1073774429","4")]
    _,at,kind=goods[1073778162]
    assert kind=="WoodenKiteShield" and any(r[1:10]==["cash","530","after","Sale","65609","1073778162","-","1","21"]
                                            for r in rows[at+1:])
    assert end["assets"][1073774429][:5] == ("530","pack","1073774429","IronIngot","4")
    assert sum(r[1:4]==["reason","542","tool-search"] for r in rows)==5
    assert sum(r[1:4]==["recipe","547","try"] for r in rows)==12
    print("17 refilled, 10 peer (six used), seven retained. No saved work or further renewal.")


def check(d):
    assert d["head"]==d["source"]==SOURCE and not d["edits"] and d["args"]["label"]=="lw318"
    assert d["rollingReader"]==trial.READER==d["livelihood"]["drivers"]["work_window.py"]
    z = market_inputs(d)
    first, b = d["boots"]
    assert not d["success"] and d["failure"]=="RuntimeError" and d["stop"]=="Missing strict work cutoff"
    assert z["suspect"] and z["blockedAt"]==1 and not z["custodyCredit"] and z["alarms"]==[]
    assert z["originalIntact"] and z["unchangedOnDisk"] and z["unchangedLastImage"]
    assert z["beforeLoad"]==[z["finalHashes"]] and len(z["finalHashes"])==43
    assert first["verified"] == umbra.evidence(lab,first,True)
    assert first["book"]["reader"] == trial.READER
    assert not b["writeReturned"] and not {"pair","publication","book","boundary","workProof"}.intersection(b)
    assert b["workSeconds"]==480 and b["exit"]==4294967295 and b["rows"][-1]["kind"]=="pulse"
    assert not b.get("forced") and not b.get("damagedBoundary")
    actual = umbra.evidence(lab,b,False)
    assert actual["surveys"]==93 and not actual["drops"] and len(b["guard"])==94
    assert not windows(first) and not windows(b)
    assert sum(n*max(0,len(x[k])-4*stride) for x in d["boots"] for stride in (1,3)
               for k,n in (("rows",2),("queues",3)))==854
    try:
        life.limit(d)
    except RuntimeError as e:
        assert str(e)=="Closed enrollment"
    else:
        raise AssertionError("Closed enrollment could continue")
    dispatch(b)
    trade(d,b)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    data = (lab.root/"docs/living-world/evidence/lw318.json.gz").read_bytes()
    assert sha256(data).hexdigest()==COMPRESSED
    body = gzip.decompress(data)
    assert sha256(body).hexdigest()==RAW
    check(json.loads(body))
