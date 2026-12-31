"""Read-only verification of the service-side mixed run and its actual outcomes."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
import sys

import lab
import mixed_town as mixed
import umbra
from check_mixed_activity import report

PIN = "c39cc2f851d323019d1ff839c82d5369616be12cc2be8d7e3e211ef8785f803f"
REGISTER = "cb776e21ef18f3e9d3644a2851beceab3a5c6426cbc6499ce3957dade165c400"
DISTRICTS = [0]*5 + [1]*5 + [2]*4 + [0] + [3]*5 + [4,4,1,4,4]
NEAR = dict(blacksmith="Blacksmith Armorer Weaponsmith",tailor="Tailor",carpenter="Carpenter",tinker="Tinker",
            bowyer="Bowyer",Miner="Miner Blacksmith",Woodcutter="Carpenter Bowyer",
            Adventurer="Weaponsmith Armorer Bowyer",Mage="Mage Scribe",
            Socialite="Bard InnKeeper Barkeeper TavernKeeper TavernPatronEast TavernPatronNorth TavernPatronSouth TavernPatronWest",
            Merchant="Banker Provisioner")


def read():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw403.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == PIN
    data = json.loads(raw)
    assert data["dataTree"] == "9f1f53ec0af363ba1631f01dbbf98ebd6e918408"
    assert data["firstStep"]["plan"]["districts"] == DISTRICTS
    assert data["source"] == data["head"] == "6c1c52f53cfb296b1628d308dd82f5d706649ed8"
    assert data["success"] and not data["edits"]
    assert data["testPolicy"] == lab.TEST_POLICY and data["input"] == umbra.reference()["input"]
    assert data["registryProof"]["inputs"] == REGISTER
    assert data["args"]["probe"] == "Town" and data["args"]["people"] == 25
    start, work, cold = boots = data["boots"]
    result = report(data)["windows"]
    for i,b in enumerate(boots):
        assert b["index"] == i and b["neighborhoods"] == "streets-v1"
        assert b["audited"] > 0 and not b.get("forced") and b["save"] == (i < 2)
        assert b["rawGrowth"] == list(umbra.alarms(b))
        fresh = dict(b)
        mixed.verified(fresh,boots[i-1] if i else None,first_step=True)
        assert fresh == b
        if i:
            assert b["entryTickets"] == boots[i-1]["savedTickets"]
            assert b["previous"] == start["pair"]
        if i < 2:
            assert b["pair"]["sequence"] == i + 1 and len(b["savedHashes"]) == 43+23*i
        assert all(not row["clients"] and not row["carry"] and row["accounts"]==1486 for row in b["rows"])
        print(i,"health",len(b["rows"]),"trends",Counter(r["metric"] for r in b["rawGrowth"]),
              "global items",[(v["kind"],v["items"]) for v in b["rows"] if v["kind"]!="pulse"])
    history=data["growth"]
    assert history["workClean"] and history["finalHashes"] == work["savedHashes"] and history["coldFiles"]==66
    assert history["beforeLoad"]==[start["savedHashes"],work["savedHashes"]]
    assert not cold["writeReturned"] and work["homes"] == cold["homes"] and len(work["homes"])==25
    assert not result[2]["grants"] and not result[2]["settlements"]
    assert len(result[1]["grants"]) == len(set(result[1]["grants"])) == 25
    rows = umbra.rows(work)
    end = rows[max(i+1 for i,v in enumerate(rows[:-1]) if v[1]=="flush"):]
    opening = umbra.rows(cold)
    opening = opening[:next(i for i,v in enumerate(opening) if v[1]=="flush")]
    def observations(cut,kind):
        return Counter(tuple(v[2:]) for v in cut if v[1]==kind)
    shops = observations(end,"shop")
    assert shops == observations(opening,"shop") and len(shops)==168
    names = {v[0]:v[1] for v in shops}
    a,b = observations(end,"retail"),observations(opening,"retail")
    changed = {v[0] for v in (a-b)+(b-a)}
    assert not {names[k] for k in changed}.intersection(
        ("Blacksmith","IronWorker","Miner","Weaponsmith","Armorer","Tinker"))
    personal = {v[5] for v in mixed.reason(end,"personal") if v[4]=="end"}
    assets = {v[4] for v in end if v[1]=="asset"}
    print("cold distinct",len(personal|assets),"overlap",len(personal&assets))
    print("retail",sum(a.values()),sum(b.values()),sum((a&b).values()),Counter(names[k] for k in changed))
    return work,result


def commerce(rows, who, facts):
    # Real custody and both balances on each side of a peer exchange.
    directs = [v for v in rows if v[1]=="direct"]
    assert len(directs)==4
    for left,right in zip(directs[::2],directs[1::2]):
        buyer,seller,item,kind,qty,price=right[2:8]
        assert left[2:8]==right[2:8] and left[8:11]==["before","False","True"]
        assert right[8:11]==["paid","True","False"]
        assert int(left[11])-int(right[11])==int(right[12])-int(left[12])==int(price)>0
        assert {(t["id"], t["kind"], t["units"], t["gold"]) for t in facts["settlements"]
                if t["item"]==int(item)} == {(int(buyer),"Listing",int(qty),int(price)),
                                              (int(seller),"Sale",int(qty),int(price))}
        print("peer sale",who[seller],"to",who[buyer],qty,kind,price,"gold")

    # One naturally followed chain. This sale is for the actual product, not the issued tool.
    order = [v for v in directs if v[5:9]==["IronIngot","6","2","paid"]]
    received, = order
    smith,lot = received[2],received[4]
    assert who[smith]==11 and who[received[3]]==10
    recipe = [v for v in rows if v[1:3]==["recipe",smith] and v[4]=="AssassinSpike"]
    start,end=recipe
    tool=start[5]
    assert start[3:] == ["try","AssassinSpike",tool,"37",lot,"6","6","2"]
    assert end[3:] == ["end","AssassinSpike",tool,"36",lot,"6","3","2"]
    opened,closed = [v for v in mixed.reason(rows,"personal") if v[5]==tool]
    assert all(v[2]==smith and v[6]=="Tongs" and v[13]=="13" for v in (opened,closed))
    assert (opened[14],closed[14])==("39","35")
    made, = [v for v in rows if v[1:3]==["made",smith] and v[4:8]==["AssassinSpike","1","9844","Craft"]]
    sold, = [v for v in rows if v[1:3]==["bill",smith] and v[4:6]==["Sale","Settled"] and v[7]==made[3]]
    assert sold[8:10]==["1","5"] and int(received[0])<int(start[0])<int(made[0])==int(end[0])<int(sold[0])
    print("smith",smith,"ingots",lot,"tongs",tool,"product",made[3],"sale",sold[9],"gold")


def activity(work, result):
    r = umbra.rows(work)
    who = {k:int(v[0]) for k,v in work["homes"].items()}
    assert sorted(who.values()) == list(range(25))
    admissions = {int(x[2]):int(x[0]) for x in r if x[1]=="admission" and x[4]=="True"}
    origins = {int(x[2]):x for x in mixed.reason(r,"street")}
    assert origins.keys()==admissions.keys()==set(who.values())
    now = int(mixed.reason(r,"stage")[-1][0])
    builds = {x[2]:x[5:] for x in mixed.reason(r,"build") if x[4]=="admit"}
    assert builds.keys()==who.keys() and all(sum(map(int,b[2:5]))==175 for b in builds.values())
    assert len({b[0] for b in builds.values()})==len({b[1] for b in builds.values()})==25
    prices = Counter()
    for x in mixed.reason(r,"personal"):
        if x[4]=="admit":
            prices[x[2]]+=int(x[13])
    assert all(prices[k]==int(b[5]) for k,b in builds.items())
    assert sum(prices.values())==result[1]["kitBasis"] and sum(prices.values())+result[1]["grantCash"]==25000
    print("cash/kit",result[1]["grantCash"],sum(prices.values()),"builds",len(set(tuple(b[2:5]) for b in builds.values())))
    print("settled",result[1]["goldByKind"],"packed",result[1]["packedLots"])
    print("stages",[(s["count"],s["surveys"],s["eligible"],s["served"]) for s in work["stages"]])
    print("cold",Counter(v[1] for v in mixed.personal(r,"end")),result[2]["coldItems"])
    personal = lambda phase: {(v[2],v[5]): v[6:] for v in mixed.reason(r,"personal") if v[4]==phase}
    admitted,closed=personal("admit"),personal("end")
    assert admitted.keys()==closed.keys() and all(admitted[k][0]==closed[k][0] for k in admitted)
    print("changed before save", Counter(v[0] for k,v in closed.items() if v!=admitted[k]))
    commerce(r,who,result[1])
    print("liquid",result[1]["closingLiquid"],"bank",result[1]["closingBank"],
          "without output or trade",len(result[1]["withoutPackedLotOrTrade"]))
    totals = defaultdict(Counter)
    for k,i in sorted(who.items(), key=lambda pair:pair[1]):
        street,job = origins[i],mixed.JOBS[i]
        district = mixed.SITES[DISTRICTS[i]][1]
        assert (street[16] in NEAR[job].split()) == (street[17]=="True")
        samples = [v for v in r if v[2]==k]
        walks = [v for v in samples if v[1]=="walk"]
        assert all(v[20]=="True" and v[10]==v[21] and v[22:25]==v[14:17] for v in walks)
        steps = sum(v[11:14]!=v[22:25] for v in walks)
        leg = Counter(v[3] for v in samples if v[1]=="leg")
        assert steps>0 and leg["arrived"]>0 and int(street[4])==DISTRICTS[i]
        quiet = [v for v in samples if v[1]=="reason" and v[3]=="quiet"]
        assert all(v[4]==job for v in quiet)
        assert len(quiet)==sum(v[1]=="reason" and v[3:5]==["finish","quiet"] for v in samples)
        acts = sum(v[1]=="act" for v in samples)
        totals[district].update(residents=1,active=int(acts>0),walked=int(steps>0),choices=acts,steps=steps,
                                reached=leg["arrived"],missed=leg["no-route"],quiet=len(quiet),related=int(street[17]=="True"))
        print(i,district,job,street[16],street[17],round((now-admissions[i])/1000,1),
              acts,steps,leg["arrived"],leg["no-route"],len(quiet))
    print("all towns",dict(sum(totals.values(),Counter())))
    for label,values in totals.items():
        print(label,dict(values))


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:]==["--closed"]
    activity(*read())
