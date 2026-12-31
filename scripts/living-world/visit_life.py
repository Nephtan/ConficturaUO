"""Exercise actual double routines and private replies in the isolated player visit."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from base64 import b64decode

import visit_doubles

ARGS = ["lw397", *visit_doubles.ARGS[1:]]
TREE = "7782684096ca7c816e2e9138c9ea928acbda22ff"
REGISTRY = "cb57783b7c6241fd37d04505b43c8e4f1a82cc3badc68b325227b84c0e4f81d0"


def prepare(lab, meta, edit):
    lab.install(meta, "VisitLife")
    meta["doublesInputs"]["drivers"]["visit_life.py"] = lab.sha(Path(__file__))
    code = (lab.here/"VisitDoubles.cs.txt").read_text("utf-8-sig")
    dress = code[code.index("                p.Skills[SkillName.Healing]"):code.index("                p.BankBox")]
    crowd = code[code.index("                Point3D post ="):code.index("                ResidentRegistry.Pause(false);")]
    scan = code[code.index("            if (Pending != null)"):code.index("            Party p =",code.index("            if (Pending != null)"))]
    edit("LWVisitDoubles.cs", [
        ("static class VisitDoubles","static partial class VisitDoubles"),
        ("private static PackMule Mule;", "private static PackMule Mule = null;"),
        ("private static Mobile[] Pending;","private static Mobile[] Pending = null;"),
        (dress, "                Dress(p, pack, slot);\n"),
        (crowd, "                Morning();\n"),
        (scan,""),
        ("(Mule == null) == (Boot < 2)", "Mule == null"),
        ("(Boot == 0 || (Mule.ControlMaster == Visitor && Visitor.Followers == Visitor.FollowersMax))",
         "(Mule == null && Visitor.Followers == 0)"),
        ('            Write("double", Cuts,', '            Build(source, c);\n            Write("double", Cuts,')])
    point = "                plan.m_ShowUntil = plan.m_Next;"
    edit("Custom/Shardfolk/CompanionLife.cs", [(point, point + '''
                LW.VisitDoubles.Plan(body, plan.m_Action.ToString(), plan.m_Host,
                    plan.m_Interest == null ? "-" : plan.m_Interest.Name, plan.m_Sidestepped, plan.m_Last,
                    plan.m_ShowUntil);''')])
    point = '                gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, session);'
    edit("Custom/Shardfolk/LocalTalk.cs", [(point, point + '''
            LW.VisitDoubles.Reply(visitor, actor, topic.ToString(), reply);''')])
    join = "                copy.Outing = null;"
    leave = "            seat.EndAttack();"
    edit("Custom/Shardfolk/CompanionParty.cs", [
        (join, join + '\n                LW.VisitDoubles.Part(copy, "accepted");'),
        (leave, leave + '\n            LW.VisitDoubles.Part(body, "released");')])


def collect(lab, event, folder):
    rows = lab.safe(folder/"life.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 4000 and all(re.fullmatch(
        r"(?:build|host|morning|party|reply|plan)(?:\t[-a-zA-Z0-9_+/=]+)+", r) for r in rows), "Unexpected outing data")
    event["life"] = rows


def prefix(boots):
    from visit_tailor import session
    from check_visit_doubles import pressure
    from check_machine import published
    first = None
    assert 1 <= len(boots) <= 3
    for i, event in enumerate(boots):
        assert event["testPolicy"] == "M4-95"
        session(event, i, guard=pressure)
        if i < 2:
            assert published(event) and event["pair"]["sequence"] == i+1
        rows = [r.split("\t") for r in event["doubles"]]
        life = [r.split("\t") for r in event["life"]]
        assert not any(r[0] == "stop" for r in rows)
        cuts = [c for c in rows if c[0] == "cut"]
        assert cuts and cuts[0][3] == "ready"
        for seq, cut in enumerate(cuts, 1):
            k = str(seq)
            assert cut[1] == k and cut[6:8] == ["100","0"]
            a, b = [r for r in rows if r[:2] == ["double",k]]
            one, two = [r[2:] for r in life if r[:2] == ["build",k]]
            ids = [*a[2:4],*b[2:4]]
            assert len(set(ids+[cut[4]])) == 5 and one[:2]+two[:2] == ids
            assert one[4:8] == ["500","500","0","0"] and two[4:8] == ["0","0","500","500"]
            for d in a,b:
                assert d[4] == "True" and d[10:13] == ["False","0","0"] and d[15] == "7"
                if cut[3] in ("ready","end","prewrite","saved"):
                    assert d[13:15] == ["0","False"]
            stock = sorted(r[2:] for r in rows if r[:2] == ["item",k])
            assert {r[0] for r in stock} == set(ids) and len(set(r[1] for r in stock)) == len(stock)
            assert all(r[-1] == "True" for r in stock)
            current = cut[4],one,two,stock
            if first is not None:
                assert first == current, (i,k,"custody")
            first = current
        for r in life:
            if r[0] == "plan":
                assert i == 1 and r[2] in (ids[1],ids[3]) and r[12] == "0"
                assert int(r[11]) >= int(r[1]) and len(r) == 17
                assert all(abs(int(r[a])-int(r[b])) <= d for a,b,d in ((5,14,6),(6,15,6),(7,16,8)))
            if r[0] == "reply":
                assert i == 1 and r[2] in (ids[1],ids[3]) and len(b64decode(r[4],validate=True)) <= 120
    return first


def verify(meta):
    assert meta["args"]["label"] == ARGS[0] and meta["dataTree"] == meta["doublesInputs"]["tree"] == TREE
    assert meta["registryProof"]["inputs"] == REGISTRY and meta["viewer"]["access"] == "Player"
    assert [len(item) for item in meta["doublesImages"]] == [43,66,66]
    assert meta["doublesImages"][-2] == meta["doublesImages"][-1] and len(meta["boots"]) == 3
    return prefix(meta["boots"])


def closed():
    from collections import Counter
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw397.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest() == "95c0efb85cc3021482f7b4a42811b1e877d6cd2369ad7199f2c50b06ff2dee39"
    a = json.loads(raw)
    assert a["success"] and a["head"] == "c9831dc13436f05e0c2ab18076a69393295ca813"
    who, archer, crafter, items = verify(a)
    assert who == "3" and archer[:4] == ["1","4","1000","1000"] and archer[-2:] == ["42","42"]
    assert crafter[:4] == ["2","5","1000","1000"] and len(items) == 26
    assert [sum(s.startswith("cut\t") for s in b["doubles"]) for b in a["boots"]] == [6,58,4]
    b = a["boots"][1]
    life = [s.split("\t") for s in b["life"]]
    rows = [s.split("\t") for s in b["doubles"]]
    host = {r[2]:(r[1],int(r[3]),int(r[4])) for r in life if r[0] == "host"}
    assert host == {"7":("Tailor",965,1030), "8":("Carpenter",962,1034)}
    plans = [r for r in life if r[0] == "plan"]
    assert all(r[9] == "False" for r in plans)
    for actor, expected in (("4",dict(Patrol=7,Drill=7,Rest=3)),
                            ("5",dict(Walking=10,Visiting=4,Study=4,Rest=2))):
        assert Counter(r[3] for r in plans if r[2] == actor) == expected
    visits = [r for r in plans if r[3] == "Visiting"]
    assert [r[4] for r in visits] == ["8","7","8","7"]
    for r in visits:
        name,x,y = host[r[4]]
        assert max(abs(int(r[5])-x),abs(int(r[6])-y)) == 1
        assert b64decode(r[8]).decode() == ("woodwork" if name == "Carpenter" else "cloth and leather")
    replies = [(r[2],r[3],b64decode(r[4],validate=True).decode()) for r in life if r[0] == "reply"]
    work = "[Offline double] My main interest is woodwork. I also know a little about cloth and leather."
    assert replies == [("5","Day",work), ("4","Day","[Offline double] I'm out of ammunition. Just practicing my stance."),
                       ("4","Supplies","[Offline double] I'd take arrows for archery. I can't confirm stock here."),
                       ("5","Work",work), ("5","Supplies","[Offline double] For gloves, bring 3 leather. I can't confirm stock here.")]
    decisions = [r for r in rows if r[0] == "decision"]
    assert [d[2:7] for d in decisions] == [["offered","3","4","1","1"],["joined","3","4","2","0"],["left","3","4","1","0"]]
    start, end = [r for r in life if r[0] == "party"]
    assert start[2:] == ["4","accepted","True","0"] and end[2:] == ["4","released","True","0"]
    assert int(decisions[0][1]) < int(start[1]) <= int(decisions[1][1]) < int(decisions[2][1]) <= int(end[1])
    mine = [r for r in plans if r[2] == "4"]
    assert not any(int(start[1]) <= int(r[1]) <= int(end[1]) for r in mine)
    assert [r for r in mine if int(r[1]) < int(start[1])][-1][3] == "Rest"
    assert [(r[3],int(r[5]),int(r[6])) for r in mine if int(r[1]) > int(end[1])] == [
        ("Patrol",960,1031),("Patrol",960,1032),("Patrol",960,1033),("Drill",960,1033)]
    seats = [r[1] for r in rows if r[0] == "cut" and r[12] == "2"]
    assert seats == [str(i) for i in range(46,51)]
    assert [r[1] for r in rows if r[0] == "double" and r[3]=="4" and r[13:15]==["3","True"]] == seats
    assert Counter((g["metric"],g["stride"]) for g in b["rawGrowth"]) == {("handles",3):20}
    print("lw397: 37 choices, 4 arrivals, 5 replies, invitation and return to patrol, 68 x 26 custody, 66 cold hashes")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        import check_visit_doubles as check
        check.preflight(sys.modules[__name__], observations=7)
    elif sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("Use --preflight or --closed")
