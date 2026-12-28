"""Check only the return to post-sale stock across G3, using the two closed ordinary lives."""
from hashlib import sha256
from pathlib import Path
import gzip
import json

import umbra
from check_cycle import mining
from check_delivery import calendar
from check_local_demand import exchange
from check_workshop_results import use_chain

ROOT = Path(__file__).resolve().parents[2] / "docs/living-world/evidence"
PROOF = (
    (319, "b4e09914ded0652c21dd6a97aa7b578d43902f44aee37ca10cf75a78a3ffa82d", 1073756298, 5, 3, 11),
    (320, "5109fb37402984a6f1e9d864cffcf64e2f5ae58c48126eb8dfdf2d58cf12dbe4", 1073756320, 10, 6, 26),
)


def revisit(number, digest, serial, quantity, charges, receipts):
    raw = gzip.decompress((ROOT / f"lw{number}.json.gz").read_bytes())
    assert __debug__ and sha256(raw).hexdigest()==digest
    world = json.loads(raw)
    assert world["success"] and not world["marketCycle"]["plan"]["prepared"]
    history = mining(world)
    assert not history["gaps"] and history["saved"]==5
    # The second payment preceded fresh extraction. Do not count leftover goods from the first session.
    sales = [r for r in history["sales"] if r["via"]=="peer"]
    assert len(sales)==6 and all(r["buyer"]==530 and r["traced"] for r in sales)
    prior, new = sales[1:3]
    assert prior["at"][0]==2 and new["at"][0]==3
    assert prior["item"]!=serial==new["item"] and new["units"]==quantity
    left, right = world["boots"][2:4]
    assert not right["prepared"] and not right["gapCut"]
    assert left["pair"]==world["marketCycle"]["parent"]==right["previous"]
    assert len(left["savedHashes"])==66 and left["savedHashes"]==world["umbra"]["beforeLoad"][2]
    warm, cold = umbra.frames(left)[1], umbra.frames(right)[0]
    assert warm["assets"]==cold["assets"] and warm["lots"]==cold["lots"]
    assert cold["assets"][serial][:5]==("521","pack",str(serial),"IronIngot",str(quantity))
    assert cold["lots"][serial][:5]==("521",str(serial),"Server.Items.IronIngot","Smelt",str(quantity))
    rows = umbra.rows(left)
    times = []
    for period, line, tool, ore in new["extraction"]:
        r = rows[line]
        assert period==2 and r[1:4]==["swing","521",str(tool)]
        assert int(r[0])>prior["at"][1]
        times.append(int(r[0]))
    assert len(times)==charges and len(set(times))==charges
    # Distinct public windows on opposite sides of a save. Neither the old terms nor an order travel.
    before, = [v for v in calendar(left) if v["item"]==serial]
    later, = [v for v in calendar(right) if v["item"]==serial]
    assert not exchange(left, before) and before["ask"]==quantity and later["ask"]==2
    bill = exchange(right, later)
    assert (bill["serial"], bill["units"], bill["gold"], bill["paid"])==(serial,quantity,2,new["at"][1])
    assert before["opened"]!=later["opened"] and 60000<=bill["ageMs"]<300000
    terms = {s["item"]:(s["units"],s["gold"]) for s in sales}
    assert len(terms)==len(sales)
    orders, products = use_chain(world, terms)
    old, order = orders[1:3]
    assert old["at"]==prior["at"] and old["item"]==prior["item"] and sum(x[3] for x in old["uses"])==prior["units"]
    assert order["at"]==new["at"] and order["item"]==serial
    assert old["uses"][-1][:2] < order["at"] < order["uses"][0][:2]
    assert sum(x[3] for x in order["uses"])==quantity
    proceeds = 0
    for period, at, kind, used, item in order["uses"]:
        assert period==3 and products[item][0::2]==(3,kind)
        paid, = [r for r in umbra.rows(right) if r[1:5]==["cash","530","after","Sale"] and r[6]==str(item)]
        assert int(paid[0])>=at and paid[8]=="1" and int(paid[9])>0 and paid[14]=="False"
        proceeds += int(paid[9])
        print(number, serial, "units", used, "in", kind, item, "whole product", paid[9], "gold")
    assert proceeds==receipts
    print(number, "prior sale", prior["at"], "fresh swings", times, "return sale", new["at"], "age ms", bill["ageMs"])


if __name__=="__main__":
    for row in PROOF:
        revisit(*row)
