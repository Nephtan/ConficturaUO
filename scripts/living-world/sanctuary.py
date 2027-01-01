"""Local shrine, city and self-recovery visit. Invented characters, no saved input."""
import gzip
import json
import sys

import candidate_image
import road_aid
import voice_offer as aid

LABEL = "lw450"
TREE = candidate_image.RECOVERY.tree
REGISTRY = "7d898045028a03a11e5b729cbe5124c4915d56d057d8ad7d1a6cf669580e803c"
ARGS = [LABEL] + aid.ARGS[1:]
RECEIPT = aid.RECEIPT.with_name(LABEL + ".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == aid.peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the private sanctuary visit")


def prepare(lab, meta, env):
    aid.prepare(lab, meta, env, LABEL, TREE, candidate_image.RECOVERY.archive)
    lab.install(meta, "Sanctuary")
    for name in ("sanctuary.py", "Sanctuary.cs.txt", "road_aid.py"):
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
          (cue, cue + "\n            if (PrepareStreet(hero, key)) return;"),
          (watch, watch + "\n            ObserveStreet(hero);"))
    meta["probes"]["OfferJourney"] = meta["voiceHooks"]["LWOfferJourney.cs"][1]
    patch("System/Gumps/ResurrectGump.cs",
          ("m_Choice.AddOptions(this);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)",
           "m_Choice.AddOptions(this);\n            LW.Voices.MenuAtStaff(this, owner);\n        }\n\n        public ResurrectGump(Mobile owner, Mobile healer, int price)"),
          ("LW.Voices.Chose(from, choice);", "LW.Voices.StaffChoice(from, choice, Serial);"))
    def after(key, code):
        return key, key + "\n            LW.Voices." + code + ";"
    patch("System/Misc/Death.cs",
          after("int choice = info.ButtonID;", 'Review(from, "cost", choice, Serial)'),
          after("from.CloseGump(typeof(ResurrectNowGump));\n            from.SendSound(0x0F8);",
                'Review(from, "immediate", info.ButtonID, Serial)'))
    patch("Custom/Government System/Gumps/CityResFeeGump.cs",
          after("CityReturn offer = new CityReturn(from, stone);", "ViewCity(from, stone)"),
          after("PlayerMobile from = state.Mobile as PlayerMobile;", 'Review(from, "city", info.ButtonID, Serial)'))
    patch("Items/Construction/Ankhs.cs",
          after("public static void Resurrect(Mobile m, Item item)\n        {", "PlaceOffer(m, item)"))
    patch("Items/Special/Veteran Rewards/AnkhOfSacrifice.cs",
          after("public static void Resurrect(PlayerMobile m, AnkhOfSacrificeAddon ankh)\n        {",
                "PlaceOffer(m, ankh)"))
    patch("Mobiles/Civilized/Guilds/NecromancerGuildmaster.cs",
          after("public virtual void OfferResurrection(Mobile m)\n        {", "PlaceOffer(m, this)"))
    patch("Mobiles/Mystical/EtherealWarrior.cs",
          after("from.SendGump(new ResurrectGump(from, this, 4, null));", "PlaceOffer(from, this)"))
    for file in ("LifeFountain", "ResurrectTile"):
        patch("Items/Misc/" + file + ".cs",
              ("Server.Misc.Death.MovementAid(m, delegate",
               "LW.Voices.PlaceOffer(m, this);\n            Server.Misc.Death.MovementAid(m, delegate"))


Hearing = road_aid.Hearing
collect = aid.collect


STOPS = "loss levy civic shrine vow dark light water rune".split()


def evidence(event):
    h = event["hearing"]
    assert not h.get("failure") and h["joined"] < h["depart"] < h["ended"]
    rows = []
    for line in event["voices"]:
        name,tick,*fields = line.split("\t")
        assert not rows or rows[-1][1] <= int(tick)
        rows.append([name,int(tick),*fields])

    def get(name, *start):
        return [r for r in rows if r[0]==name and r[2:2+len(start)]==list(start)]

    def one(name, *start):
        got, = get(name,*start)
        return got

    assert not get("fail") and not get("unexpected") and len(h["players"])==2
    assert sorted(r[2] for r in get("in"))==sorted(r[2] for r in get("out"))==["0","1","2"]
    assert get("switch")[0][2:]==["1","Player","Owner","Owner","True","True","True","False"]
    assert get("out")[0][2:]==["0","Owner","Owner"]
    assert all(p["replies"] and all(r[0]=="ping" and r[-1]==1 for r in p["replies"]) for p in h["players"])
    assert [r[2] for r in get("death")]==STOPS and [r[2] for r in get("life")]==STOPS
    assert len({r[4] for r in get("death")})==len(STOPS)
    results = {}
    for phase in STOPS:
        start,done = (one("funds",phase,k) for k in ("open","after"))
        death, returned = (one("state",phase,k) for k in ("open","after"))
        decision = get("decision",phase)[-1]
        assert decision[4] in ("1","3") and start[1] < decision[1] < done[1]
        assert start[4:6]==["False","Player"] and done[4:6]==["True","Player"]
        assert death[7:13]==returned[7:13] and death[9]=="True" and death[11:13]==["True","False"]
        assert death[13]=="False" and returned[13]==str(decision[4]=="3")
        prior = get("state",phase,"before")[-1]
        assert prior[7:13]==death[7:13]
        if decision[4]=="1":
            assert prior[4:7]==returned[4:7]
        else:
            assert one("death",phase)[5:8]==returned[4:7]
        old = [int(v) for v in start[6:]]
        new = [int(v) for v in done[6:]]
        bank,tithe,price,fee,initial,*stats = old
        gold,offering = bank-new[0],tithe-new[1]
        assert price>0
        if phase=="loss":
            assert decision[3]=="immediate" and decision[4]=="3" and gold==offering==0
            assert stats==[70,40,40,900] and new[5:]==[66,38,38,855]
            reclaimed = one("state",phase,"reclaimed")
            assert returned[1] < reclaimed[1] and reclaimed[7]==returned[7] and reclaimed[10]==returned[10]
            assert reclaimed[8:10]==["0","False"] and reclaimed[11:13]==["False","True"]
        else:
            assert stats==new[5:]
            if phase in ("levy","civic"):
                assert decision[3]=="cost" and all(r[3:6]==["True"]*3 for r in get("stone",phase))
                if phase=="levy":
                    change = one("funds",phase,"revised")
                    stale = get("decision",phase,"cost")[0]
                    assert stale[4] in ("1","3") and stale[1]!=decision[1]
                    assert change[1] < stale[1] < get("stone",phase)[-1][1] < decision[1]
                    assert fee==19 and change[9]=="20" and gold==20 and new[4]-initial==20
                    assert len(get("decision",phase,"city","1"))>=2
                else:
                    assert fee==0 and gold==0 and new[4]==initial and get("stone",phase)
                assert offering==price
                assert all(r[4:8]==start[4:8] and r[10]==start[10] for r in get("funds",phase,"before"))
            elif phase in ("light","rune"):
                assert decision[3]=="enchantment" and gold==offering==0
            else:
                assert decision[3]=="cost" and gold==price and offering==0
        results[phase] = [int(decision[4]),gold,offering]
    sources = {"shrine":"AnkhWest","vow":"AnkhOfSacrificeAddon","dark":"NecromancerGuildmaster",
               "light":"EtherealWarrior","water":"LifeFountain","rune":"ResurrectTile"}
    for phase,name in sources.items():
        assert get("source",phase,name)
    for phase in ("vow","dark","light","water","rune"):
        assert get("step",phase)
    assert get("decision","water","enchantment","2") and get("decision","water")[-1][3]=="cost"
    begin,menu,reply,live = (one(key) for key in ("staffbegin","staffmenu","staffreply","staffreturn"))
    assert begin[4:]==["True","Owner","False","False"] and menu[4:]==["False","True","True","True",begin[2]]
    assert reply[2:]==[menu[2],"3","False","False"] and live[2:7]==["True","True","True","Player","Owner"]
    assert begin[1] < menu[1] < reply[1] < live[1] < get("out")[0][1]
    choice, = h["choices"]
    assert choice[:3]==[int(menu[2]),int(menu[3]),3] and menu[1] <= choice[3] <= reply[1]
    return results


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"), "Viewer shutdown")
    event["sanctuary"] = evidence(event)
    print("Choices and costs",event["sanctuary"],flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["success"] and meta["dataTree"]==TREE and meta["exe"]==candidate_image.SHA
    assert meta["candidate"] == candidate_image.RECOVERY.archive and meta["registryProof"]["inputs"]==REGISTRY
    print(evidence(meta["boots"][0]))
