"""Native caster cursors and one consenting protocol patient. Sterile invented seats only."""
import gzip
import json
import struct
import sys
from pathlib import Path

import candidate_image
import voice_offer as aid

LABEL = "lw448"
TREE = "0eea37fba9e54043e0c29347d592dd44db2d5479"
REGISTRY = "9cb8db0f3ffed8f14f2286261eec01e1040a3f3c3163850eb2ce9f68f49d4cd2"
ARGS = [LABEL] + aid.ARGS[1:]
RECEIPT = aid.RECEIPT.with_name(LABEL + ".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == aid.peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only this private return visit")


def prepare(lab, meta, env):
    aid.prepare(lab, meta, env, LABEL, TREE)
    lab.install(meta, "RoadAid")
    for name in ("road_aid.py", "RoadAid.cs.txt"):
        meta["voiceInputs"][name] = lab.sha(lab.here/name)

    def patch(path, changes):
        f = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(f)
        origin = meta["voiceHooks"].get(path, [before, before])
        assert origin[1] == before
        source = f.read_text("utf-8-sig")
        for prior, after in changes:
            assert source.count(prior) == 1, path
            source = source.replace(prior, after)
        lab.atomic(f, source.encode("utf-8-sig"))
        meta["voiceHooks"][path] = [origin[0],lab.sha(f)]

    cue = "            string key = e.GetString(0).ToLowerInvariant();"
    watch = "        private static void ObserveAid(Mobile hero)\n        {"
    patch("LWOfferJourney.cs",[
        (cue,cue+"\n            if (NewCase(hero,key)) return;"),
        (watch,watch+"\n            ReadCase();")])
    meta["probes"]["OfferJourney"] = meta["voiceHooks"]["LWOfferJourney.cs"][1]
    patch("System/Gumps/ResurrectGump.cs",[
        ("m_Choice.AddOptions(this);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)",
         "m_Choice.AddOptions(this);\n            LW.Voices.MenuCase(this, owner);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)"),
        ("LW.Voices.Chose(from, choice);","LW.Voices.AnswerCase(from, choice, Serial);")])
    test = "            if (!ResurrectionTarget.CanAid(patient, helper, range, marker))"
    patch("Custom/Shardfolk/ResidentRescue.cs",[
        (test,"            LW.Voices.CallCase(patient, helper, range, marker);\n"+test)])
    roll = "                        if (resChance > Utility.RandomDouble())"
    patch("Magic/Knight/NobleSacrifice.cs",[
        (roll,"                        LW.Voices.AreaList(Caster, m, fallen.ContainsKey(m) ? fallen[m] : null);\n"+roll)])
    for key, path in [
        ("wrap", "Items/Trades/Misc/Bandage.cs"),
        ("magic","Magic/Magery/Magery 8th/Resurrection.cs"),
        ("gift", "Magic/Witch/Effects/VampireGift.cs"),
        ("soil", "Magic/Druidism/Effects/RestorativeSoilSpell.cs"),
        ("soul", "Magic/Elementalism/Sphere 8/Elemental_Soul.cs"),
        ("faith","Magic/Holy Man/Spells/RebirthSpell.cs"),
        ("rod",  "Items/Magical/Artifacts/Obsolete/Obsolete_RodOfResurrection.cs"),
        ("relic","Items/Magical/Artifacts/Artifact_RodOfResurrection.cs")]:
        arg = "targeted" if key=="wrap" else "o"
        site = "                Item marker = ResurrectionTarget.Site("+arg+");"
        patch(path,[(site,site+'\n                LW.Voices.CursorCase("'+key+'", from, '+arg+');')])


class Hearing(aid.base.Hearing):
    def receive(self, player, packet, stamp):
        if player.seat != 1 or packet[0] not in (0xb0,0xdd) or len(packet)<12:
            return
        serial,kind = struct.unpack_from(">ii",packet,3)
        path = self.lab.safe(self.folder/("reply-"+str(serial)))
        if not path.exists():
            return
        aid.peer.check(path.is_file() and path.stat().st_size<48, "reply length")
        expected,key = map(int,path.read_text("utf-8-sig").split("\t"))
        aid.peer.check(expected==kind and key in (2,3), "response binding")
        player.s.sendall(struct.pack(">BHiiiii",0xb1,23,serial,kind,key,0,0))
        self.evidence.setdefault("choices",[]).append([serial,kind,key,stamp,aid.peer.qpc()])


collect = aid.collect

ROUTES = "wrap magic gift soil soul faith rod relic mercy".split()


def evidence(event):
    hearing = event["hearing"]
    assert not hearing.get("failure") and hearing["joined"] < hearing["depart"] < hearing["ended"]
    rows = []
    for line in event["voices"]:
        key, tick, *fields = line.split("\t")
        assert not rows or rows[-1][1] <= int(tick)
        rows.append([key, int(tick), *fields])
    def get(key):
        return [r for r in rows if r[0] == key]
    assert not get("fail") and not get("unexpected")
    assert sorted(r[2] for r in get("in")) == sorted(r[2] for r in get("out")) == ["0","1","2"]
    assert get("switch")[0][2:] == ["1","Player","Owner","Owner","True","True","True","False"]
    assert get("out")[0][2:] == ["0","Owner","Owner"]
    assert all(p["replies"] and all(r[0] == "ping" and r[-1] == 1 for r in p["replies"]) for p in hearing["players"])
    patient, = get("patient")
    cast, = get("cast")
    patient_id, site = patient[2:4]
    assert cast[3]==patient_id and patient[-1]=="Player" and int(patient[5])>=1
    assert max(abs(int(patient[6+i])-int(patient[10+i])) for i in (0,1))>3
    ready = get("issued")
    answered = get("after")
    for key in ("issued","after","school","aidmenu","aidreply"):
        assert [r[2] for r in get(key)] == ROUTES
    assert len(hearing["choices"])==len(ROUTES)
    assert len({m[3] for m in get("aidmenu")})==len(ROUTES)
    aim = [r for r in get("aim") if r[4]=="True"]
    assert [r[2] for r in aim]==ROUTES[:-1]
    for line in aim:
        assert line[2]==line[3] and line[4:]==["True","True","False","True","Player"]
    routes = get("route")
    personal = [r for r in routes if r[3]==patient_id]
    assert [r[2] for r in personal]==ROUTES
    costs = {}
    for i,key in enumerate(ROUTES):
        given, end = ready[i], answered[i]
        assert given[3]==end[3] and given[13]==end[13]=="Player"
        assert given[14]==end[14]==str(key in ("relic","rod"))
        menu,reply = get("aidmenu")[i],get("aidreply")[i]
        token,kind,decision,received,sent = hearing["choices"][i]
        assert [token,kind,decision]==list(map(int,menu[3:6]))
        assert menu[6:]==["False","True",site] and decision==(3 if key=="mercy" else 2)
        assert given[1]<personal[i][1]<=menu[1]<=received<=sent<=reply[1]<=end[1]
        assert i==8 or given[1]<aim[i][1]<=personal[i][1]
        assert reply[3:6]==[str(token),str(decision),"False"]
        assert reply[6:]==patient[6:8]+["True",patient[5],"True"]
        assert personal[i][5:]==[site,"False","Player"]
        school = list(map(int,get("school")[i][3:]))
        assert not (school[2] and any(school[:2]))
        a, b = [list(map(int,t[4:13])) for t in (given,end)]
        diff = [x-y for x,y in zip(a,b)]
        costs[key] = dict(units=diff[0],charges=diff[1],souls=diff[2],tithe=diff[3],
                          mana=diff[4],hits=diff[5],stamina=diff[6],karma=diff[7],jars=-diff[8])
        assert diff[0]==int(i<5) and diff[1]==int(i==6) and diff[2]==400*int(i==5)
        assert diff[3]==30*int(i==8)
        if i==8:
            assert b[4:7]==[1,1,1]
    area,=get("area")
    assert area[4:]==["True","True","True","True","True","13","2","2"]
    expected = sorted([(cast[6],"0"),(cast[7],area[2]),(patient_id,site)])
    assert sorted((r[3],r[4]) for r in get("roll") if r[2]=="mercy")==expected
    assert sorted((r[3],r[5]) for r in routes if r[2]=="mercy")==expected
    final, = get("closedcase")
    assert final[2:]==["True"]*3+[patient[5]]+["True"]*6+["13","2","2"]
    return dict(offers=len(ROUTES),declines=8,remaining=int(patient[5]),area=len(expected),
                wrapSeconds=round((personal[0][1]-aim[0][1])/hearing["hz"],3),costs=costs)


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"), "Viewer shutdown")
    event["methodRead"] = evidence(event)
    print("Measured", event["methodRead"], flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["dataTree"] == TREE and meta["exe"] == candidate_image.SHA and meta["registryProof"]["inputs"] == REGISTRY
    print(evidence(meta["boots"][0]))
