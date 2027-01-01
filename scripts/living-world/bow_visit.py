"""Compare a public bow quote with the private request. Sterile case, no provider."""
import gzip
import json
from hashlib import sha256
import sys

import candidate_image
import voice_offer as aid

LABEL = "lw455"
TREE = candidate_image.RECOVERY.tree
REGISTRY = "84ee2b1ba826c9e5eae446ef9e160605f917b3c5658c281f3798f10299697bbe"
ARGS = [LABEL] + aid.ARGS[1:]
RECEIPT = aid.RECEIPT.with_name(LABEL + ".json.gz")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == aid.peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the private bow enquiry")


def prepare(lab, meta, env):
    aid.prepare(lab, meta, env, LABEL, TREE, candidate_image.RECOVERY.archive)
    lab.install(meta, "BowVisit")
    for name in ("bow_visit.py", "BowVisit.cs.txt"):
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

    patch("LWVoices.cs",
          ("new Point3D(x, y + 1, 0) };", "new Point3D(x, y + 1, 0), new Point3D(x, y - 2, 0) };"),
          ('"Nola", "Crafter", "tinker"', '"Nola", "Crafter", "bowyer"'),
          ("Peer.MoveToWorld(Sites[4], Map.Sosaria);","Peer.MoveToWorld(Sites[4], Map.Sosaria);\n            StockBow();"),
          ('Server.Commands.CommandSystem.Register("Wit", AccessLevel.Player, Prompt);',
           '// This case has no test commands.'),
          ("DateTime.UtcNow.AddMinutes(9).Ticks", "DateTime.UtcNow.AddMinutes(15).Ticks"),
          ("ObserveAid(visitor);", "ObserveBow(visitor);"),
          ('if (index == 0) State("last");','if (index == 0) Money("last", 0);'))
    meta["probes"]["Voices"] = meta["voiceHooks"]["LWVoices.cs"][1]
    menu = "BowEnquiry enquiry = BowVisit(from, worker);"
    choice = "if (from == null || from != Enquiry.Buyer || info.ButtonID != 1)"
    queued = "Requests.Add(visit.Body, order);"
    patch("Custom/Shardfolk/StreetTradeMenu.cs",
          (menu, menu + "\n                LW.Voices.BowMenu(from, worker, enquiry != null, AtMarket(from, worker));"),
          (choice, 'LW.Voices.BowResponse(from, Enquiry.Visit.Body, "choice", info.ButtonID);\n                '+choice),
          (queued, queued+'\n                LW.Voices.BowResponse(from, visit.Body, "request", limit);'))
    patch("Custom/Shardfolk/LocalTalk.cs",
          ("turn.Answer = topic;", "if (topic == Topic.Trade)\n                LW.Voices.Terms(visitor, actor, reply, personal, range);\n            turn.Answer = topic;"))
    patch("Custom/Shardfolk/SocialTalk.cs",
          ('if (setting == "status")',
           'LW.Voices.Mode(from, setting, e.Length, Muted.Contains(from), Opted(from), OneDetail.ContainsKey(from));\n            if (setting == "status")'))


Hearing = aid.base.Hearing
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
    assert [r[3] for r in get("switch")]==["Player","Owner"]
    stock, = get("stock")
    retail,amount = map(int,stock[4:6])
    assert stock[2:4]==["Bowcraft","70"] and stock[6:11]==["True"]*4+["False"]
    assert 0 < amount <= retail and amount <= 100
    before, = get("before")
    funded, = get("funded")
    last, = get("last")
    assert before[4:6]==["0","107"] and last[3]=="Owner" and before[8:10]==["7","0"]
    assert before[1]<funded[1]<last[1]
    for row in rows:
        if row[0] in ("before","funded","menu","choice","request","last") and row[1]>=before[1]:
            assert row[6:]==before[6:] and row[-1]=="True"
            assert row[4:6]==(["0","107"] if row[1]<funded[1] else ["100","7"])
    assert len(get("market"))==len(get("menu"))
    menus = [(r,m) for r,m in zip(get("menu"),get("market"))
             if m[2:4]==["True","True"] and m[5:]==["True"]*3 and r[3]=="Player"]
    assert any(r[2]=="0" and r[1]<funded[1] and m[4]=="False" for r,m in menus)
    cancel, accept = get("choice")
    order, = get("request")
    assert (cancel[2],accept[2],order[2])==("0","1",str(amount))
    assert funded[1]<cancel[1]<accept[1]<=order[1]<last[1]
    for lo,hi in ((funded,cancel),(cancel,accept)):
        assert any(r[2]=="1" and lo[1]<r[1]<hi[1] and m[4]=="True" for r,m in menus)
    public = sha256(f"A plain bow would be about {amount} gold. Check Buy at my counter for requests. No deposit.".encode()).hexdigest()
    private = sha256(b"I'm considering your bow request. Stay nearby. You haven't paid anything yet.").hexdigest()
    empty,full,pending = get("terms")
    assert h["joined"]<empty[1]<funded[1]<full[1]<order[1]<pending[1]<last[1]
    for r in (empty,full,pending):
        assert r[2]==str(r is pending) and r[3]!="1" and r[4].lower()==(private if r is pending else public)
        assert r[5:]==["Player",str(r is not empty),"True"]
    for seat in (1,2):
        heard = [r for r in h["heard"] if r[1]==seat and r[2]==3]
        assert [r[5] for r in heard if r[4]==0]==[public,public]
        assert heard[0][0] < full[1] and heard[1][0]<order[1] and not any(r[5]==private for r in heard)
    assert not any(r[-1]==private for r in h["heard"])
    modes = get("setting")
    assert {r[2] for r in modes}=={"bare","status","on","local","share","mute","forget"}
    muted = False
    for r in modes:
        assert r[3:]==["False",str(muted),"False","False"]
        if r[2] in ("on","local","mute"):
            muted = r[2]=="mute"
    assert not muted
    return dict(estimate=amount, modes=len(modes), listeners=2, canceled=1, requested=1, paid=0)


def seal(lab, meta, event):
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"), "Viewer shutdown")
    event["bowVisit"] = evidence(event)
    print("Private order", event["bowVisit"], flush=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    meta = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert meta["success"] and meta["dataTree"]==TREE and meta["exe"]==candidate_image.SHA
    assert meta["candidate"] == candidate_image.RECOVERY.archive and meta["registryProof"]["inputs"]==REGISTRY
    print(evidence(meta["boots"][0]))
