"""One candidate Player shops through ordinary ClassicUO. No staff, prior world or extra peers."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys

import candidate_image
import check_backup_package as pairs
import matched
import voice_visit as voice
import peer_visit as peer


LABEL = "lw471"
TREE = candidate_image.ROSTER.tree
REGISTRY = "1d1a8de3cd466e8565e4627379d29d2d8ad215480895c1dfa8a0126a4d851817"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "counter_terms.py",
          "CounterTerms.cs.txt", "viewer.py", "matched.py", "check_backup_package.py")
HOOKS = ("Mobiles/Base/BaseVendor.cs", "Custom/Inventory/VendorBagSale.cs")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the sterile counter terms visit")


def observe(path, raw):
    source = raw.decode("utf-8-sig").replace("\r\n", "\n")

    def append(anchor, record):
        nonlocal source
        assert source.count(anchor)==1, anchor
        source = source.replace(anchor, anchor + "\n" + record)

    if path == HOOKS[0]:
        append("                list.Sort(new BuyItemStateComparer());",
               "                LW.Voices.Retail(this, from, list);")
        append("                LimitSaleList(table, from);", """                LW.Voices.Preview(this, from, null);
                foreach (SellItemState observed in table.Values)
                    LW.Voices.Quote(this, from, null, observed);""")
        for action, who, after in (
                ("Buy", "buyer", "virtual bool CheckVendorAccess(Mobile from)"),
                ("Sell", "seller", "override void GetProperties(ObjectPropertyList list)")):
            signature = ("        public virtual bool On" + action + "Items(Mobile " + who +
                         ", List<" + action + "ItemResponse> list)\n        {")
            append(signature, "            LW.Voices.Request(this, " + who + ", list);\n            try\n            {")
            tail = "        }\n\n        public " + after
            assert source.count(tail)==1
            final = ('            }\n            finally\n            {\n                LW.Voices.Done(this, ' +
                     who + ', "' + action.lower() + 'Done");\n            }\n')
            source = source.replace(tail, final + tail)
    else:
        assert path == HOOKS[1]
        append("            from.CloseGump(typeof(VendorBagSale));",
               """            LW.Voices.Preview(vendor, from, bag);
            foreach (Offer observed in offers)
                LW.Voices.Quote(vendor, from, bag, observed.State);""")
    return source.encode("utf-8-sig")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Terms candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"CounterTerms.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}
    for path in HOOKS:
        target = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(target)
        lab.atomic(target, observe(path,target.read_bytes()))
        meta["voiceHooks"][path] = [before,lab.sha(target)]


def image(lab):
    return {p.as_posix(): digest for p, digest in matched.stage_files(lab).items()}


collect = voice.collect


def seal(lab, meta, event):
    idx = event["index"]
    lab.require(not event.get("hearing") and all(r["accounts"]==1 for r in event["rows"]),
                "One synthetic account only")
    if idx == 1:
        viewer = event["client"]
        lab.require(viewer["established"] and viewer["exit"]==0 and not viewer.get("watchdog"),
                    "Shopper exit")
    else:
        lab.require(not event.get("client") and all(r["clients"]==0 for r in event["rows"]), "Unexpected client")
    lab.require(event["rows"][-1]["clients"] == 0 and event["rows"][-1]["saves"] == int(idx < 2)
                and event["save"] == (idx < 2) and not any(r["saves"] for r in event["rows"] if r["clients"]),
                "Save while shopping")
    event["termsImage"] = image(lab)
    current = lab.verify_pair()
    prior = lab.verify_pair(True) if idx else {}
    assert current["sequence"] == min(idx + 1, 2) and (not idx or prior == meta["boots"][0]["pair"])
    pairs.verify(event["termsImage"], current["manifest"], prior.get("manifest"))
    print("Terms cut", idx, len(event["termsImage"]), flush=True)


def summary(meta):
    import check_machine
    assert __debug__ and meta["args"]["label"] == LABEL and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.ROSTER.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["CounterTerms.cs.txt"]
    assert set(meta["voiceHooks"]) == set(HOOKS) and all(a != b for a,b in meta["voiceHooks"].values())
    assert meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"]
    if meta["success"]:
        assert check_machine.check(meta)
    first, back, cold = boots = meta["boots"]
    rows = [[s.split("\t") for s in b["voices"]] for b in boots]
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        assert not b.get("forced") and b["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
        assert [int(r[1]) for r in rows[i]] == sorted(int(r[1]) for r in rows[i])
        assert not any(r[0] == "fail" for r in rows[i])
        assert not b.get("hearing") and b["rows"][-1]["clients"] == 0
        assert b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 1 and (not r["saves"] or not r["clients"]) for r in b["rows"])
        assert len(b["termsImage"]) == (43 if not i else 66)
        pairs.verify(b["termsImage"], boots[min(i,1)]["pair"]["manifest"], first["pair"]["manifest"] if i else None)
        if i < 2:
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == 0
        if i == 1:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
        else:
            assert not b.get("client") and all(not v["clients"] for v in b["rows"])
    assert back["termsImage"] == cold["termsImage"]

    cuts = [{int(r[2]):r[3:] for r in lines if r[0]=="cut"} for lines in rows]
    for i,w in enumerate(cuts):
        assert len(w) == sum(r[0]=="cut" for r in rows[i]) and list(w)==list(range(1,len(w)+1))
        assert w[1][0]=="opening" and w[len(w)][0]==("saved" if i<2 else "end")
    check = cuts[0][1]
    owner,pack,bag = check[1:4]
    assert len({owner,pack,bag}) == 3 and "0" not in (owner,pack,bag)
    for w in cuts:
        for point in w.values():
            assert point[1:4] == [owner,pack,bag] and point[6:8] == ["7","500"]

    def state(i,k):
        point = cuts[i][k]
        goods = sorted(r[3:] for r in rows[i] if r[0]=="item" and int(r[2])==k)
        assert point[4]==pack and point[-1]=="0"
        assert all(p[-1]=="True" for p in goods)
        return point[1:9], goods

    def at(i,reason):
        ident, = [k for k,v in cuts[i].items() if v[0]==reason]
        return ident

    entering, leaving = at(1,"enter"), at(1,"leave")
    assert entering < leaving and cuts[1][entering][-2]=="True"
    initial = state(0,1)
    assert initial[0][4] == "100" and sorted(p[1] for p in initial[1]) == ["Bloodmoss","Garlic"]
    assert all(x[2:4] == ["1",bag] for x in initial[1])
    assert all(state(0,k)==initial for k in cuts[0])
    assert state(1,1)==state(1,entering)==initial
    final = state(1,leaving)
    assert final == state(1,at(1,"end")) == state(1,at(1,"saved"))
    assert all(state(2,k)==final for k in cuts[2])
    fixtures = [r[2:] for r in rows[1] if r[0]=="fixture"]
    assert [r[3] for r in fixtures]==["Tinker","Bowyer","Herbalist","Mage"]
    assert [r[1] for r in fixtures]==["4","0","0","1"]
    stalls = {r[2]:r[3] for r in fixtures}
    assert len(stalls)==4
    def lines(kind, cut, boot=1):
        return [r[3:] for r in rows[boot] if r[0]==kind and int(r[2])==cut]

    for b,k in ((1,entering),(1,leaving),(2,1),(2,len(cuts[2]))):
        assert {r[0]:r[1] for r in lines("seller",k,b)}==stalls
    changes = []
    cash = 100
    carried = initial[1]
    asks, bids = {}, {}
    for k,r in cuts[1].items():
        name = r[0]
        if name=="menu":
            (shop,n), = lines("menu",k)
            asks[shop] = {}
            for counter,display,kind,price,available in lines("ask",k):
                assert counter==shop and int(available)>0 and display not in asks[shop]
                asks[shop][display] = kind,int(price)
        if name in ("direct","bag"):
            (shop,container), = lines("preview",k)
            assert container==("0" if name=="direct" else bag)
            bids[shop] = {}
            for counter,which,serial,kind,price,available,owned in lines("bid",k):
                assert counter==shop and owned=="True" and which==container and int(available)>0
                bids[shop][serial] = (kind,int(price),container)
        if name not in ("buy","sell"):
            continue
        assert entering < k < leaving and cuts[1][k+1][0]==name+"Done" and r[-2]=="True"
        before, items = state(1,k)
        after, result = state(1,k+1)
        assert items==carried and int(before[4])==cash and before[-1]=="50"
        if name=="buy":
            (shop,display,qty,method), = lines("request",k)
            assert method=="VendorBuyReply" and qty=="1"
            kind,price = asks[shop][display]
            assert {("Tinker","SewingKit"):9, ("Bowyer","FletcherTools"):11,
                    ("Herbalist","Garlic"):3}[(stalls[shop],kind)]==price
            old, = [x for x in lines("stock",k) if x[0:2]==[shop,kind]]
            new, = [x for x in lines("stock",k+1) if x[0:2]==[shop,kind]]
            assert old[2]==str(price) and int(old[4])==int(new[4])+1
            gain, = [x for x in result if x not in items]
            assert gain[1:4]==[kind,"1",pack] and gain[-1]=="True"
            assert sorted(items+[gain])==result
            if kind in ("SewingKit","FletcherTools"):
                assert int(gain[4])>0
            cash -= price
            changes.append([method,stalls[shop],kind,gain[0],-price])
        else:
            sale = lines("offer",k)
            assert sale and len({v[0] for v in sale})==len({v[-1] for v in sale})==1
            kept = list(items)
            for shop,serial,qty,method in sale:
                kind,price,container = bids[shop][serial]
                assert qty=="1" and method==("VendorSellReply" if container=="0" else "Bag")
                item, = [x for x in kept if x[0]==serial]
                assert item[1:4]==[kind,"1",bag if method=="Bag" else pack]
                assert {("Tinker","SewingKit"):1, ("Bowyer","FletcherTools"):1,
                        ("Herbalist","Garlic"):1, ("Herbalist","Bloodmoss"):2}[(stalls[shop],kind)]==price
                cash += price
                kept.remove(item)
                changes.append([method,stalls[shop],kind,serial,price])
            assert kept == result
        assert cash==int(after[4])
        carried = result
    assert {(x[0],x[2]) for x in changes} >= {
        ("VendorBuyReply","SewingKit"), ("VendorBuyReply","FletcherTools"),
        ("VendorSellReply","SewingKit"), ("Bag","Bloodmoss"), ("Bag","Garlic")}
    assert cash==int(final[0][4]) and carried==final[1]
    assert any(x[1]=="FletcherTools" and int(x[4])>0 for x in carried)
    return dict(transfers=changes, pack=cash, bank=7, carried=carried, coldFiles=66)


if __name__=="__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    import subprocess
    raw = gzip.decompress(RECEIPT.read_bytes())
    meta = json.loads(raw)
    assert meta["source"]==meta["head"] and not meta["edits"]
    def source(relative):
        s = subprocess.check_output(["git","show",meta["source"]+":"+relative],
                                    cwd=RECEIPT.parents[3]).replace(b"\r\n",b"\n")
        return s,s.replace(b"\n", b"\r\n")
    for path, pin in meta["voiceInputs"].items():
        assert pin in [sha256(v).hexdigest() for v in source("scripts/living-world/"+path)]
    for path, pins in meta["voiceHooks"].items():
        assert any([sha256(v).hexdigest(),sha256(observe(path,v)).hexdigest()]==pins
                   for v in source("Data/Scripts/"+path))
    assert meta["success"] and summary(meta)==meta["terms"]
    print(sha256(raw).hexdigest(),meta["terms"])
