"""Read the two merchant clocks and the documented physical obstacles. Never launch."""
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

import umbra
from check_tool_access import observe

ROOT = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"
TICKS = 10_000_000
SHOP = "65610"
LIVES = (300, 305, 306, 307, 311, 312, 314)


def read(n):
    payload = gzip.decompress((ROOT / ("lw%d.json.gz" % n)).read_bytes())
    data = json.loads(payload)
    assert data["args"]["label"] == "lw%d" % n
    print(n, hashlib.sha256(payload).hexdigest(), "clean" if data["success"] else "incomplete")
    return data


def history(data, trips):
    limit, clock, last, contacts, withdrawals, refills = 65, None, 0, [], 0, 0
    for b in data["boots"]:
        stream = umbra.rows(b)
        info, = [x for x in stream if x[1:3]==["opened",SHOP]]
        order, = [x for x in stream if x[1:4]==["ironorder","read",SHOP]]
        if not b["index"]:
            clock = info[5]
        assert info[3:7]==["Blacksmith", "5" if b["index"] else "1", clock, "Local"]
        assert order[6:]==[clock, "deficit", str(limit), "65", "0", "False"]
        last = (int(info[7])-int(clock))/TICKS
        public = [x for x in stream if x[1]=="counter" and x[3:6]==[SHOP,"Blacksmith","public"]]
        calls = [x for x in stream if x[1]=="refresh" and x[3]==SHOP]
        for a,c in zip(public,calls,strict=True):
            assert c[2]==a[2] and c[5:]==[clock,clock] and a[6:8]==["0","UmbraRegion"]
            assert a[16:18]==[clock,"Local"]
            contacts.append((int(a[18])-int(clock))/TICKS)
        # The same fungible shelf is observed on other transactions too.
        pending = None
        for r in stream:
            if r[1]=="shelf" and r[4]==SHOP and r[7]=="IronIngot":
                assert r[10:14] == [str(limit),"65","5",clock]
            if r[1]!="cash" or r[5]!=SHOP:
                continue
            if r[3]=="before":
                assert pending is None
                pending = r
                continue
            assert pending and pending[2]==r[2] and pending[4:7]==r[4:7] and pending[8:11]==r[8:11]
            if pending[7]=="IronIngot" and r[3]=="after":
                units = int(r[8])
                if r[4]=="Training":
                    assert r[2] in ("530","547") and int(r[9])==units*5
                    withdrawals += units
                    limit -= units
                else:
                    assert r[2]=="521" and r[4]=="Sale" and int(r[9])==units
                    refills += units
                    limit += units
                assert 0<=limit<=65
            pending = None
        assert pending is None
        if b.get("workSeconds")==480 and b.get("access"):
            for actor in (521,530,542,547):
                view = observe(b,actor,480000)
                trips.update(view["stages"])
    assert contacts and min(contacts)>=0 and max(contacts)<7200
    print("calls",len(contacts),"oldest contact",round(max(contacts),4),
          "last load",round(last,4),"bought/refilled/left",withdrawals,refills,limit)
    return len(contacts)


def outlets(data):
    phases = [(3,202370,480000), (4,0,319074), (4,319074,480000)]
    reference = None
    all_checks = Counter()
    for i,a,z in phases:
        stream = umbra.rows(data["boots"][i])
        for lot,units in [("1073756994","10"), ("1073757000","8")]:
            bids = [r for r in stream if r[1:3]==["bid","521"] and r[5]==lot and a<int(r[0])<z]
            assert all(r[6:]==["IronIngot",units,"0",
                                 "insufficientRoom" if r[3]==SHOP else "noSellableLine"] for r in bids)
            shops = {r[3] for r in bids}
            if reference is None:
                reference = shops
            assert len(shops)==24 and shops==reference and SHOP in shops
            counts = Counter(r[9] for r in bids)
            all_checks.update(counts)
            print(i,a,lot,dict(counts))
    assert all_checks == {"insufficientRoom":36, "noSellableLine":242}
    last = umbra.rows(data["boots"][-1])
    shop, = [r for r in last if r[1:3]==["opened",SHOP]]
    print("Local shop age at cold", (int(shop[7])-int(shop[5]))/TICKS)
    assert not any(r[1]=="swing" and r[2]=="521" for b in data["boots"][3:]
                   for r in umbra.rows(b) if b["index"]>3 or int(r[0])>202370)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    trips = Counter()
    contacts = 0
    for world in LIVES:
        d = read(world)
        contacts += history(d,trips)
        if world==314:
            outlets(d)
        del d
    print(contacts,trips)
    assert contacts==197 and (trips["bought"],trips["returned"],trips["stopped"])==(20,19,1)
