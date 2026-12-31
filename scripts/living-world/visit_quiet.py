"""Observe a local tinker during an ordinary client visit. No target, action or answer automation."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

import umbra

ARGS = ["lw404", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "quiet"]
TREE = "9f1f53ec0af363ba1631f01dbbf98ebd6e918408"
REGISTRY = "ee974ee3277fc4b0a2985dce550ff24c17bd8bc88e2da55aab408308e7eb862d"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Unexpected quiet inputs")


def pin(meta):
    if meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unmatched quiet visit inputs")


def install(lab, meta, edit):
    meta["aidInputs"]["drivers"]["visit_quiet.py"] = lab.sha(Path(__file__))
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [(watch, "            VisitQuiet.Start(Account);\n" + watch)])
    point = '                gesture ? actor.EmoteHue : actor.SpeechHue, false, reply, session);'
    edit("Custom/Shardfolk/LocalTalk.cs", [(point, point + '''
            LW.VisitQuiet.Reply(visitor, actor, topic.ToString(), reply);''')])
    refusal = '''                if (Server.Custom.Confictura.Shardfolk.PersonalKit.Personal(toSteal))
                {
                    m_Thief.SendLocalizedMessage(502710); // You can't steal that!'''
    edit("System/Skills/Stealing.cs", [(refusal, refusal + '''
                    LW.VisitQuiet.Denied(m_Thief, toSteal);''')])
    before = '''            string thought = Reflection(career);
            if (thought == null)
                return false;'''
    after = '            FinishOuting(body, profile, "quiet");'
    edit("Custom/Shardfolk/DailyLife.cs", [
        (before, before + '\n            LW.VisitQuiet.Cut("before");'),
        (after, after + '\n            LW.VisitQuiet.Cut("after");')])
    anchor = '        internal static int Count { get { return Claims.Count; } }'
    edit("Custom/Shardfolk/StandingSpots.cs", [(anchor, anchor + '''
        internal static void VisitClaims()
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(actor == LW.VisitQuiet.Maker && ResidentRegistry.ActiveProfile(actor) != null);
        }''')])


def collect(lab, event, folder):
    rows = lab.safe(folder/"quiet.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 2500 and all(re.fullmatch(
        r"(?:cut|reply|denied|event|fault)(?:\t[-a-zA-Z0-9_+/=]+)+", r) for r in rows), "Unexpected visit record")
    event["quiet"] = rows


def pressure(event, *, accounts=1):
    import lab
    assert event["index"] in range(3) and not event.get("incomplete")
    rows = event["rows"]
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event["guard"]) == len(rows)
    q = []
    for ordinal, (line, row) in enumerate(zip(event["guard"], rows)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (event["index"], ordinal, row["kind"], row["ms"],
                                             row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        assert all(0 <= int(n) <= int(poll) for n in mark[6:9])
        assert mark[9:] == [mark[8], "0", str(row["loops"] if poll else 0), "0", "-"]
        assert row["residents"] == row["bodies"] == 1 and row["accounts"] == accounts and not row["carry"]
        assert row["clients"] <= int(row["kind"] == "pulse" and event["index"] == 1)
        if poll:
            q.append([row["ms"], *map(int, mark[6:9])])
    assert q == event["queues"] and q


def prefix(boots):
    from visit_tailor import session
    from check_machine import published
    prior = None
    for i, boot in enumerate(boots):
        session(boot, i, guard=pressure)
        assert i == 2 or published(boot)
        rows = [r.split("\t") for r in boot["quiet"]]
        cuts = [v for v in rows if v[0]=="cut"]
        assert not any(r[0]=="fault" for r in rows)
        assert cuts[0][1] == ("prepared" if i==0 else "loaded")
        assert cuts[-1][1] == ("saved" if i<2 else "end")
        if prior:
            assert cuts[0][3:17]==prior[3:17], "Changed tinker custody on reload"
        prior = cuts[-1]
        assert all(len(c)==27 and c[3:9]==cuts[0][3:9] and c[16]=="0" for c in cuts)
        assert all(c[24]=="True" for c in (cuts[0],cuts[-1]))
        if not i:
            assert cuts[0][10:12]==["0","993"] and cuts[0][15]=="1"
        if i==1:
            assert [v[1] for v in cuts if v[1] in ("login","disconnect")]==["login","disconnect"]
            for n,cut in enumerate(cuts):
                if cut[1]=="before":
                    nxt = cuts[n+1]
                    assert nxt[1]=="after" and cut[3:17]==nxt[3:17] and cut[20:23]==nxt[20:23]
                    assert int(nxt[17])==int(cut[17])+1 and nxt[19]=="True"
            for row in rows:
                if row[0]=="denied":
                    assert row[2:]==[cuts[0][3], cuts[0][8], "True","1","Player"]


def outcome(boot):
    from base64 import b64decode
    # A clean visit with no opportunity is useful lifecycle evidence only.
    rows = [r.split("\t") for r in boot["quiet"]]
    cuts = [v for v in rows if v[0]=="cut" and v[1]=="after"]
    active = [r for r in rows if r[0]=="reply" and r[3]=="True"]
    for r in active:
        assert b64decode(r[4], validate=True).decode("utf8") == "I'm puzzling out a catch you could open with one hand."
        assert any(c[4]==r[2] and int(c[2])<=int(r[1])<int(c[18]) and c[23]=="True" for c in cuts)
    return dict(turns=len(cuts), answered=len(active),
                denied=sum(r[0]=="denied" for r in rows))


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"] == TREE and meta["testPolicy"] == "M4-95"
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    prefix(meta["boots"])
    images = meta["aidImages"]
    assert [len(x) for x in images] == [43,66,66] and images[1] == images[2]
    facts = outcome(meta["boots"][1])
    print("Observed quiet visit", facts)
    assert all(facts.values()), "Visit closed, player-facing evidence incomplete"


def closed(lab):
    from base64 import b64decode
    proof = lab.root/"docs/living-world/evidence"/(ARGS[0]+".json.gz")
    raw = gzip.decompress(proof.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "2308b9c876dfcfa3a536ed90bb347f83907e660dc81fecc9ffbaad4ba4ec0104"
    data = json.loads(raw)
    assert data["head"] == "0836be441745ce6ee2aa8c72640a64bbc8f56a7e" and data["success"]
    assert not data["edits"] and data["dataTree"]==TREE and data["args"]["world"]=="empty"
    verify(data)
    allcuts = [s.split("\t") for b in data["boots"] for s in b["quiet"] if s.startswith("cut\t")]
    assert len(allcuts)==36 and len({tuple(c[3:17]) for c in allcuts})==1
    assert allcuts[0][8:17]==["0x40000018","36","0","993","1000","1","0","1","0"]
    visit = data["boots"][1]
    rows = [s.split("\t") for s in visit["quiet"]]
    def one(name):
        value, = [r for r in rows if r[:2]==["cut",name]]
        return value

    before,after,attempt=map(one, ("before","after","denied"))
    assert before[19]=="False" and before[17]=="16" and after[17]=="17"
    assert all(v[19]=="True" and v[23:27]==["True","False","True","True"] for v in (after,attempt))
    assert after[18]==attempt[18] and after[20:23]==attempt[20:23]
    quiet,ordinary = [r for r in rows if r[0]=="reply"]
    assert quiet[2]==ordinary[2]==after[4] and quiet[3]=="True" and ordinary[3]=="False"
    assert b64decode(ordinary[4],validate=True).decode()=="I'm wondering how small I could make a working clock."
    denied, = [r for r in rows if r[0]=="denied"]
    assert rows[rows.index(denied)+1]==attempt
    limit = int(after[18])
    assert (int(one("login")[2]) < int(before[2]) <= int(after[2]) < int(quiet[1]) <
            int(denied[1]) <= int(attempt[2]) < limit < int(ordinary[1]) < int(one("disconnect")[2]))
    print("Seconds from the end of the break",[(int(v[1])-limit)/1e7 for v in (quiet,denied,ordinary)])
    print("Unchanged tinker cuts",len(allcuts),"files",list(map(len,data["aidImages"])))


if __name__ == "__main__":
    import lab
    if sys.argv[1:] == ["--preflight"]:
        from check_visit_aid import preflight
        preflight(sys.modules[__name__], 7)
    elif __debug__ and sys.argv[1:]==["--closed"]:
        closed(lab)
    else:
        raise SystemExit("--preflight or --closed")
