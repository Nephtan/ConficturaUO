"""Audit only the closed single-sale transition. No shard, clock changes or saved world."""
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
HEAD = "b6750535d091de573bd7e416ef2645639f6be7b3"
RAW = "aa14258431c377616300f7c9c5f8ed869b621f0cc3a71ed58b0c32b41c6c1a81"


def sealed():
    raw = gzip.decompress((ROOT/"docs/living-world/evidence/lw334.json.gz").read_bytes())
    assert __debug__ and sha256(raw).hexdigest()==RAW
    m = json.loads(raw)
    assert m["head"]==HEAD and m["success"] and not m["dirty"] and m["cases"]==["ToolReorder"]
    case, = m["attempts"].values()
    assert case["accepted"] and not case["exit"]
    assert len(m["stockInputs"])==117
    files = dict(m["stockInputs"])
    base = "scripts/living-world/"
    files.update({base+f+".cs.txt":m["stages"][f+".cs"] for f in ("ToolMarket","ToolStockCases","ToolReorder")})
    files.update({base+"components.py":m["driver"],base+"lint.py":m["compiler"]})
    packed = subprocess.check_output(["git","archive","--format=zip",HEAD,"--",*files],cwd=ROOT)
    with ZipFile(BytesIO(packed)) as source:
        for path,value in files.items():
            data = source.read(path).replace(b"\r\n",b"\n")
            assert value in (sha256(data).hexdigest(),sha256(data.replace(b"\n",b"\r\n")).hexdigest()),path
    return case["output"]


def check(log):
    cuts, invoices, money, births = {}, defaultdict(list), {}, defaultdict(dict)
    for line in log:
        row = line.split()
        if row[0]=="cut":
            assert row[1] not in cuts
            cuts[row[1]] = tuple(int(s.split("=")[1]) for s in row[2:])
        elif row[0]=="invoice":
            _, actor, kind, *data = row
            invoices[int(actor)].append((kind,*map(int,data)))
        elif row[0]=="money":
            money[int(row[1])] = tuple(map(int,row[2:4]))
            assert row[4]=="reserve=250" and int(row[2])>=250
        elif row[0]=="link":
            _, stage, product, kind, source, paid, amount, shown = row
            assert int(product) not in births[stage] and shown=="False"
            births[stage][int(product)] = kind,int(source),int(paid),int(amount)
    assert list(cuts.items()) == [
        ("opening",(2,1,0,0,69,22,2,4)), ("paid",(1,1,0,1,69,22,2,5)),
        ("trigger",(1,1,6,1,69,21,2,7)), ("closing",(2,1,6,1,68,16,3,7))]
    assert [v[0] for v in invoices[2]]==["Grant","Practice","Practice","Practice","Sale","Deposit","Practice"]
    assert [v[0] for v in invoices[4]]==["Grant","Listing","Training"]
    merchant = invoices[2]
    assert merchant[1][1:5]==(5,1073741844,1,7) and merchant[5][3:5]==(6,6)
    assert invoices[4][2][1:5]==(5,1073741856,5,25)
    assert money=={2:(978,6),4:(969,0)}
    for actor, book in invoices.items():
        purse, bank = money[actor]
        for kind, other, item, quantity, gold, tick in reversed(book):
            if kind=="Deposit":
                bank -= gold
            purse -= gold if kind in ("Grant","Sale") else -gold
            assert min(purse,bank)>=0
        assert (purse,bank)==(0,0)
    assert sum(sum(m) for m in money.values()) == 2000-7-5*(24-16)
    sale = merchant[4]
    assert sale[1:5]==(4,1073741848,1,6) and invoices[4][1]==("Listing",2,*sale[2:])
    assert sale[-1]-merchant[3][-1] >= 600000000 and merchant[5][-1]>=sale[-1]
    assert merchant[6][-1]>=merchant[5][-1]
    assert [r for r in log if r.startswith("public ")]==[
        "public 2 posted Tongs 1073741848 6", "public 4 settled Tongs 1073741848 6"]
    assert log.index("choice 4 market compare|WorkshopSupply") < log.index(
        "boundary +60021ms prepared at 0x40000018") < log.index("public 4 settled Tongs 1073741848 6")
    assert log[-2]=="result turns=8 paid=True triggered=True stock=2 remainingRetail=8 uses=82->81 starts=1"
    assert [set(births[s]) for s in cuts]==[
        {1073741846,1073741848},{1073741846},{1073741846,1073741855},{1073741846,1073741857}]
    for cut, rows in births.items():
        for product,(kind,source,stamp,cost) in rows.items():
            assert kind==("Supply" if product==source else "Craft") and cost==5
            # The prior purchases were aged once with the protected offer and its held lots.
            tick = stamp - (600210000 if cut=="opening" else 0)
            assert merchant.count(("Practice",5,source,1,5,tick))==1
    assert births["trigger"][1073741855][1:]==births["closing"][1073741857][1:]
    assert Counter(v[1] for stage in ("opening","closing") for v in births[stage].values())=={
        1073741845:2,1073741847:1,1073741855:1}
    assert births["opening"][sale[2]][1]==merchant[3][2]
    assert all(births[k][1073741846]==births["paid"][1073741846] for k in ("trigger","closing"))
    print("One settlement, three distinct 5g material purchases, 2->1->2 tools, target 0->6. XML only.")


if __name__ == "__main__":
    original = sealed()
    check(original)
    for prefix,was,change in [
        ("cut opening","target=0","target=5"),("cut closing","target=6","target=0"),
        ("link trigger","1855 Supply 1073741855","1855 Supply 1073741847"),
        ("invoice 4 Listing","1 6 ","1 5 "),("result turns","82->81","82->82"),
        ("cut closing","uses=68","uses=69"),("link closing 1073741857","1857 Craft","1846 Craft")]:
        altered = [r.replace(was,change) if r.startswith(prefix) else r for r in original]
        assert altered!=original
        try:
            check(altered)
        except AssertionError:
            continue
        raise AssertionError(prefix)
    print("All seven contradictory histories rejected.")
