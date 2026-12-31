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


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        import check_visit_doubles as check
        check.preflight(sys.modules[__name__], observations=7)
    else:
        raise SystemExit("Use --preflight")
