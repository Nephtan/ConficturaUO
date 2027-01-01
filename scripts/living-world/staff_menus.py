"""Three staff menus and a withdrawn offer. Invented characters, no saved input."""
import gzip
import json
import struct
import sys

import candidate_image
import voice_offer as aid

LABEL = "lw451"
TREE = candidate_image.RECOVERY.tree
REGISTRY = "151f151d59438884271d7722899ee9b940bcc7f26a42a570f10ce5f7c60aa166"
ARGS = [LABEL] + aid.ARGS[1:]
RECEIPT = aid.RECEIPT.with_name(LABEL + ".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == aid.peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the private staff menu visit")


def prepare(lab, meta, env):
    aid.prepare(lab, meta, env, LABEL, TREE, candidate_image.RECOVERY.archive)
    lab.install(meta, "StaffMenus")
    for name in ("staff_menus.py", "StaffMenus.cs.txt"):
        meta["voiceInputs"][name] = lab.sha(lab.here/name)

    def patch(path, *changes):
        f = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(f)
        origin = meta["voiceHooks"].get(path, [before, before])
        assert origin[1] == before
        source = f.read_text("utf-8-sig")
        for prior, after in changes:
            assert source.count(prior) == 1, (path, prior)
            source = source.replace(prior, after)
        lab.atomic(f, source.encode("utf-8-sig"))
        meta["voiceHooks"][path] = [origin[0], lab.sha(f)]

    cue = "            string key = e.GetString(0).ToLowerInvariant();"
    watch = "        private static void ObserveAid(Mobile hero)\n        {"
    patch("LWOfferJourney.cs",
          (cue, cue + "\n            if (Patient(hero, key)) return;"),
          (watch, watch + "\n            InspectPatient(hero);"))
    meta["probes"]["OfferJourney"] = meta["voiceHooks"]["LWOfferJourney.cs"][1]
    patch("System/Gumps/ResurrectGump.cs",
          ("m_Choice.AddOptions(this);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)",
           "m_Choice.AddOptions(this);\n            LW.Voices.OfferShown(this, owner);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)"),
          ("LW.Voices.Chose(from, choice);", "LW.Voices.Response(from, choice, Serial);"),
          ('from.SendMessage("This aid is no longer available.");',
           'LW.Voices.Rejected(from, Serial);\n                from.SendMessage("This aid is no longer available.");'))
    for file, source, actor, patient, effect in (
            ("Commands/Commands/Interface","interface","m_From","m_Mobile","true"),
            ("Gumps/ClientGump","client","from","focus","true"),
            ("Commands/Gumps/AdminGump","admin","from","m","false")):
        point = f"if (!Server.Misc.Death.TryStaffResurrect({patient}, {effect}, {actor}))"
        patch("System/"+file+".cs",
              (point, f'LW.Voices.StaffPath("{source}", {actor}, {patient}, info.ButtonID);\n                        '+point))


class Hearing(aid.base.Hearing):
    waiting = None

    def receive(self, player, packet, stamp):
        if player.seat != 1 or packet[0] not in (0xb0,0xdd) or len(packet)<12:
            return
        serial,kind = struct.unpack_from(">ii",packet,3)
        path = self.lab.safe(self.folder/("response"+str(serial)))
        if not path.exists():
            return
        aid.peer.check(path.is_file() and path.stat().st_size < 48 and not self.waiting, "invalid menu")
        expected,route = path.read_text("utf-8-sig").split("\t")
        key = {"interface":2,"client":3,"admin":1}[route]
        aid.peer.check(int(expected)==kind, "menu binding")
        self.waiting = player,serial,kind,route,key,stamp

    def actions(self, players):
        if not self.waiting:
            return
        player,serial,kind,route,key,stamp = self.waiting
        if route=="client" and not self.signaled("demoted"):
            return
        self.waiting = None
        now = aid.peer.qpc()
        player.s.sendall(struct.pack(">BHiiiii",0xb1,23,serial,kind,key,0,0))
        self.evidence.setdefault("choices",[]).append([route,serial,kind,key,stamp,now])


collect = aid.collect


def evidence(event):
    h = event["hearing"]
    assert not h.get("failure") and h["joined"] < h["depart"] < h["ended"]
    rows = []
    for line in event["voices"]:
        name,tick,*fields = line.split("\t")
        assert not rows or rows[-1][1] <= int(tick)
        rows.append([name,int(tick),*fields])

    def get(name):
        return [r for r in rows if r[0]==name]

    assert not get("fail") and not get("unexpected") and len(h["players"])==2
    assert sorted(r[2] for r in get("in"))==sorted(r[2] for r in get("out"))==["0","1","2"]
    assert get("out")[0][2:]==["0","Owner","Owner"]
    assert all(p["replies"] and all(r[0]=="ping" and r[-1]==1 for r in p["replies"]) for p in h["players"])
    orders = [("interface",8,2),("client",10,3),("admin",138,1)]
    assert len(h["choices"])==len(get("staffpath"))==len(get("question"))==len(get("reply"))==len(get("afterchoice"))==3
    fallen, = get("fallen")
    demoted, = get("demoted")
    withdrawn, = get("withdrawn")
    assert fallen[4] == get("cast")[0][3] and int(fallen[5]) != int(fallen[6])
    assert len({c[1] for c in h["choices"]}) == 3
    last = fallen[1]

    def check(row, rank="Owner", alive=False):
        assert row[4:7] == fallen[4:7]
        assert row[7:]==["True","4","True",str(alive),"False","True",rank,"Player"]

    check(fallen)
    for i, (route, button, key) in enumerate(orders):
        issued = get("staffpath")[i]
        question = get("question")[i]
        reply = get("reply")[i]
        result = get("afterchoice")[i]
        actual,serial,kind,answer,seen,sent = h["choices"][i]
        assert actual==route and key==answer
        assert last <= issued[1] <= question[1] <= seen <= sent <= reply[1] <= result[1]
        assert issued[2:4]==[route,str(button)] and result[2:4]==[route,str(serial)]
        assert question[2:]==[route,str(serial),str(kind),"True","True","Owner","False"]
        rank = "Player" if route=="client" else "Owner"
        assert reply[2:]==[route,str(serial),str(key),rank,"False"]
        check(issued)
        check(result,rank,route=="admin")
        if route=="client":
            assert seen < demoted[1] <= sent and reply[1] <= withdrawn[1] <= result[1]
            assert withdrawn[2:4]==[route,str(serial)]
            check(demoted,rank)
            check(withdrawn,rank)
        last = result[1]
    assert h["joined"] < fallen[1] < last < get("out")[0][1]
    assert [r[3] for r in get("switch")][-2:]==["Player","Owner"]
    return dict(interfaces=len(orders),declined=1,withdrawn=1,local=1,items=int(fallen[8]))


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"), "Viewer shutdown")
    event["staffMenus"] = evidence(event)
    print("Menu outcomes", event["staffMenus"], flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["success"] and meta["dataTree"]==TREE and meta["exe"]==candidate_image.SHA
    assert meta["candidate"] == candidate_image.RECOVERY.archive and meta["registryProof"]["inputs"]==REGISTRY
    print(evidence(meta["boots"][0]))
