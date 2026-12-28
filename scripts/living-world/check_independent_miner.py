"""Read the independent Umbra life on disk. Never launch or restore either world."""
from collections import Counter
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import lab
import umbra
import workshop_trial as trial
from check_chain import moves
from check_cold_ledger import custody, posted_terms, purchased_iron, walk_to_work
from check_cycle import mining
from check_mvp import resumed_output
from check_provenance import renewal_tickets

SOURCE = "bbfd2a93acade1dba57e7fa4ccbb8199158d44dc"
RAW = "5109fb37402984a6f1e9d864cffcf64e2f5ae58c48126eb8dfdf2d58cf12dbe4"


def distribution(boots):
    # Shared shop terms are checked at checkout. A later addition to the shelf
    # doesn't identify the particular unit another customer bought.
    income = Counter()
    for b in boots:
        gaps = []
        for order, ok, change, room, lines in moves(umbra.rows(b), gaps, True):
            if not ok or order["kind"] != "Sale":
                continue
            assert order["held"] == "True" and order["units"] > 0
            actor, units, gold = (order[k] for k in ("id", "units", "gold"))
            if actor == 521:
                assert order["product"] == "IronIngot" and lines == 1 and gold == units
                assert change == min(units, room)
                income[actor, "fill"] += change
                income[actor, "surplus"] += units-change
            else:
                assert units == 1 and change in (0,1)
                income[actor, "fill" if change else "full" if lines else "no row"] += gold
        assert not gaps
    print("Shop receipts by use of shelf space", dict(income))
    return income


def customers(d, life):
    terms, purchases, deals, products = purchased_iron(d, life)
    assert purchases == [(1,1073772585,10,10),(2,1073773845,10,10),(3,1073756320,10,2),
                         (3,1073758023,10,10),(4,1073757397,10,10),(4,1073757464,10,10)]
    # A distinct second purchase on a new protected window, after first use.
    assert deals[0]["at"] < deals[0]["uses"][0][:2] < deals[1]["at"] < deals[1]["uses"][0][:2]
    assert all(x["at"] < x["uses"][0][:2] < y["at"] for x,y in zip(deals,deals[1:]))
    assert deals[0]["uses"] == [(1,401689,"WoodenKiteShield",5,1073777939),
                               (1,442364,"AssassinSpike",3,1073778253),(2,30541,"Dagger",2,1073756146)]
    assert deals[1]["uses"] == [(2,93276,"WoodenKiteShield",5,1073756205),(2,136119,"Leafblade",5,None)]
    spent, result = Counter(), Counter()
    cold, _ = umbra.frames(d["boots"][-1])
    for deal in deals:
        units, _ = terms[deal["item"]]
        for boot, at, kind, amount, article in deal["uses"]:
            assert deal["at"] < (boot,at) and 0 < amount <= units
            units -= amount
            if article is None:
                print("Used without a witnessed finished product", boot, at, kind, amount)
                result["lost"] += amount
            else:
                assert products[article][::2] == (boot,kind)
                spent[article] += amount
        if units:
            assert cold["assets"][deal["item"]][:5] == ("530","pack",str(deal["item"]),"IronIngot",str(units))
            result["left"] += units
    assert set(spent) == set(products)
    # Follow completed articles once each, including an article containing two paid inputs.
    for article, (boot, j, kind) in products.items():
        later = []
        for b in d["boots"][boot:-1]:
            stream = umbra.rows(b)
            later.extend(stream[j+1:] if b["index"] == boot else stream)
        key = str(article)
        assert not any(r[1:4] == ["made","530",key] for r in later)
        pay = [r for r in later if r[1:5] == ["cash","530","after","Sale"] and r[6] == key]
        if pay:
            r, = pay
            assert r[8]=="1" and r[14]=="False"
            before, = [v for v in later[:later.index(r)] if v[1:5] == ["cash","530","before","Sale"]
                       and v[5:9] == [r[5], key, kind,"1"] and v[9:11] == r[9:11]]
            assert before[14]=="True" and int(r[11])-int(before[11]) == int(r[9])
            result["paid"] += spent[article]
            result["gold"] += int(r[9])
            print("Peer units in paid output", article, kind, spent[article], "shop", r[5], "gold", r[9])
        else:
            place = {1073756146:"bank", 1073760365:"pack"}[article]
            assert cold["assets"][article][:5] == ("530",place,key,"Dagger","1") and kind=="Dagger"
            result[place] += spent[article]
    assert sum(units for _,_,units,_ in purchases) == sum(result[k] for k in ("lost","left","paid","bank","pack"))
    assert result == dict(lost=5,paid=52,gold=142,bank=2,pack=1)
    print("Physical uses",dict(result))
    return result


def reverse_sale(boots):
    # Work back from the observed 9g shelf settlement. This stack reused the
    # serial of an eight that was already sold before this boot.
    t = umbra.rows(boots[4])
    item = "1073756383"
    prior = umbra.rows(boots[3])
    old, = [r for r in prior if r[1:7] == ["cash","521","after","Sale","65610",item]]
    assert old[8:10] == ["8","8"] and old[14] == "False"
    start, _ = umbra.frames(boots[4])
    assert int(item) not in start["assets"] and start["assets"][1073759434][7] == "50"
    stale = 1073757904
    assert start["assets"][stale][3:6] == ("IronOre","1","6583")
    confirm, = [j for j,r in enumerate(t) if r[:7] == ["82445","cash","521","after","Sale","65610",item]]
    sale, = [r for r in t[:confirm] if r[1:7] == ["cash","521","before","Sale","65610",item]]
    assert sale[7:15] == ["IronIngot","9","9","0","966","62","9","True"]
    assert t[confirm][7:15] == ["-","9","9","0","975","62","0","False"]
    iron = [r for r in t[:confirm] if r[1]=="ironorder" and r[3:5] == ["65610","521"]]
    assert [(r[2], *map(int,r[8:11])) for r in iron[-2:]] == [("before",58,65,3),("after",65,65,1)]
    assert not any(r[1:6] == ["use","521","ore","before",str(stale)] for r in t[:confirm])
    wanted = {item:9}
    parts = []
    for j in range(confirm-1,-1,-1):
        r=t[j]
        if r[2:3] != ["521"]:
            continue
        if r[1] == "merge":
            assert r[7:9]==["Smelt","IronIngot"] and r[10]=="True"
            assert wanted[r[3]]==int(r[9])==int(r[4])+int(r[6]) and r[5] not in wanted
            wanted[r[3]],wanted[r[5]]=int(r[4]),int(r[6])
        if r[1]=="made" and r[4]=="IronIngot":
            assert r[7:9]==["Smelt","0"] and int(r[5])==wanted.pop(r[3])
            parts.append((r[3],int(r[5])))
    assert not wanted and parts[::-1] == [(item,2),("1073756395",2),("1073756557",2),
                                         ("1073756564",1),("1073756571",2)]
    ore = ["1073756363","1073756366","1073756367","1073756369","1073756375"]
    consumed = [r for r in t[:confirm] if r[1:4]==["use","521","ore"]]
    expected = []
    for k, key in enumerate(ore):
        expected.append(["before",key,"IronOre","1","6585"])
        if k==3:
            expected.extend([[phase,key,"IronOre","1","6584"] for phase in ("after","before")])
        expected.append(["after",key,"IronOre","0","6584" if k==3 else "6585"])
    assert [r[4:9] for r in consumed] == expected
    # Join the charged birth on both ends. Uncharged misses carry no ore.
    births = [r for r in t[:confirm] if r[1:3]==["made","521"] and r[4]=="IronOre"]
    swings = [r for r in t[:confirm] if r[1:3]==["swing","521"]]
    charged = [r for r in swings if r[4]!=r[5]]
    assert len(swings)==8 and all(r[3]=="1073759434" for r in swings)
    assert [r[3] for r in births] == ore and all(r[5:8]==["1","6585","Gather"] for r in births)
    assert [(r[0],int(r[4]),int(r[5])) for r in charged] == [(v[0],50-i,49-i) for i,v in enumerate(births)]
    assert int(births[-1][0])<int(consumed[0][0])
    print("Confirmed reverse sale", item, "from pick 1073759434", ore, "7 shelf + 2 surplus")


def audit(d):
    trial.same_candidate(d)
    assert trial.candidate(d) == "4d6bded61936e41fcbee7a1912bf55c5f951e04654491095d6b5dfcd9f940610"
    assert d["input"]["originalAccounts"] == 0 and d["miningCut"]["continue"]
    # Compare the accepted admission digests, never read a prior world as input.
    opening = d["umbra"]["admission"]
    assert opening["manifest"] != "91A1501EDFD2CD5EF0663EC4A3702A226EBEBEC1210A7F0B2FC0C75B441EDAEE"
    assert opening["image"] != "3c27957ed9015d4c91565d8a7df6bfd02308e473ed5ad70203a427b292c9af5e"
    print("Admission", opening["manifest"], opening["image"])
    bills, counts = custody(d, SOURCE, "lw320")
    boots = d["boots"]
    assert len(boots) == 6
    before, _ = umbra.frames(boots[1])
    assert all(p["cash"] == p["bank"] == p["receipts"] == 0 for p in before["people"].values())
    posted_terms(boots[:-1])
    reverse_sale(boots)
    life = mining(d)
    assert life["miner"] == 521 and life["saved"] == 5 and not life["gaps"]
    assert life["tools"][0]["item"] == 1073757402 and life["tools"][0]["gold"] == 12
    walk_to_work(boots[1],"1073757402",64)
    books = [b["book"]["people"]["521"] for b in boots[:-1]]
    renewal = renewal_tickets(books,life)
    links, unresolved = resumed_output(d,life,books)
    shops = distribution(boots[:-1])
    use = customers(d,life)
    print("Tickets",bills,"windows",dict(counts))
    print("Funding",renewal,"links",links,"unresolved",unresolved)
    print("Tools",life["tools"])
    print("Net",[(r["cash"],r["bank"],r["netEarned"]) for r in life["statements"]])
    print("Sales",[(r["at"],r["item"],r["units"],r["gold"],r["buyer"],r["charges"]) for r in life["sales"]])
    final, _ = umbra.frames(boots[-1])
    print("Cold",len(final["assets"]),len(final["lots"]))
    print("Liquidity", {k:(p["cash"],p["bank"]) for k,p in final["people"].items()})
    print("Remaining",[(k,v[3],v[4],v[7]) for k,v in final["assets"].items() if v[:2] == ("521","pack")])
    print("Replacement sources",[(s["item"],s["extraction"]) for s in life["sales"] if 1 in s["charges"]])
    assert life["statements"][2]["netEarned"] == 26
    assert len(life["tools"]) == 2 and life["tools"][0]["breakAt"] == (3,286414)
    assert life["tools"][0]["left"] == 0 and life["tools"][1]["at"] == (3,368504)
    assert life["tools"][1]["priorEarned"] == 40 and life["tools"][1]["liquid"] == (988,52)
    assert life["tools"][1]["item"] == 1073759434 and life["tools"][1]["gold"] == 22
    assert links[0]["stack"] == 1073756383 and links[0]["sourceHalfUnits"] == {1:18}
    assert links[0]["replacements"][0]["attributable"] == 9
    assert bills == (89,55,34) and counts == {1:1816,3:1656}
    assert renewal == [(14,1073759434,40,22,[17,19,20])] and not unresolved
    assert [(s["sourceHalfUnits"], s["goldForStack"]) for s in links] == [({1:18},9),({1:20},10),({1:20},10)]
    assert [(t["uses"],t["left"],t["misses"]) for t in life["tools"]] == [(50,0,73),(50,34,10)]
    assert (len(final["assets"]), len(final["lots"])) == (56,23)
    assert final["assets"][1073759434][7] == "34"
    assert {k:v[5] for k,v in final["assets"].items() if v[0]=="521" and v[3]=="IronOre"} == {
        1073757904:"6583",1073760364:"6585"}
    assert shops == {(521,"fill"):30,(521,"surplus"):9,(530,"fill"):32,(530,"full"):93,(530,"no row"):33}
    assert life["statements"][-1]["netEarned"] == 57
    assert {k:p["cash"]+p["bank"] for k,p in final["people"].items()} == {521:1057,530:1036,542:1000,547:873}
    return life


def main():
    path = Path(sys.argv[1]) if len(sys.argv) == 2 else lab.root/"docs/living-world/evidence/lw320.json.gz"
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    if not __debug__ or len(sys.argv)>2 or sha256(raw).hexdigest() != RAW:
        raise SystemExit("Pinned life and enabled assertions required")
    audit(json.loads(raw))


if __name__ == "__main__":
    main()
