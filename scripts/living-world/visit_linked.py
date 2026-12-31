"""One connected, non-instrumented x64 core on the private world-only projection."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import check_backup_package as package
import crowd
import launch_activity
from matched import stage_files
import owner_world as source
import visit_fair as market

TREE = market.TREE
ARGS = ["lw432", "--world", "frozen", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x64", "--visit-aid", "linked"]
REGISTRY = "75f8c511ff6ddedda725fd66f96f5b9d198672a1eef67818bccdca7113c4d65c"


def lock(lab):
    path = lab.root / "docs/living-world/evidence/lw432.json.gz"
    lab.require(__debug__ and sys.argv[1:] == ARGS and REGISTRY and not path.exists()
                and not (lab.scratch/"lw432.exe").exists() and not lab.git("status","--porcelain")
                and lab.git("rev-parse","HEAD:Data") == TREE, "Unexpected full-world client study")


def pin(meta):
    before = json.loads(gzip.decompress((Path(__file__).resolve().parents[2] /
                        "docs/living-world/evidence/lw429.json.gz").read_bytes()))
    assert meta["args"]["label"] == ARGS[0] and meta["registryProof"]["inputs"] == REGISTRY
    assert meta["dataTree"] == before["dataTree"] == TREE and not meta["edits"]
    assert meta["coreInputs"] == before["coreInputs"] and len(meta["coreInputs"]) == 123
    profile = meta["hostProfile"]
    assert (profile["build"],profile["machine"],profile["magic"]) == ("Release|x64",34404,523)
    assert profile["arch"] == "x64" and profile["selector"] == "native" and meta["addressLimit"] is None
    assert not meta["args"]["queue_audit"] and meta["testPolicy"] == "M4-95"


def install(lab, meta, edit):
    for name in ("visit_linked.py","Linked.cs.txt","owner_world.py","wide_world.py","machine.py"):
        meta["aidInputs"]["drivers"][name] = lab.sha(lab.here/name)

    def adapt(file, edits):
        if file in ("LWGrowth.cs","Mobiles/Base/PlayerVendor.cs","Custom/Shardfolk/StallOrder.cs",
                    "Mobiles/Base/BaseVendor.cs"):
            return  # Use the existing world shops and the original 633-person expansion.
        if file == "LWSlots.cs":
            edits = [(a,b.replace("bound != 871","bound != 2123")) for a,b in edits]
        if file == "LWVisit.cs":
            edits = [(a,b.replace("872","2124")) for a,b in edits]
            edits.extend([
                ('Environment.GetEnvironmentVariable("LW_STERILE") == "1"',
                 'Environment.GetEnvironmentVariable("LW_STERILE") == "0" && '
                 'Environment.GetEnvironmentVariable("LW_PROJECTED") == "1"'),
                ("                BankWitness.Observe(m, kind, true);\n", "")])
        if file == "LWCrowd.cs":
            # Only the pre-existing and expansion cohorts, never the visiting character's own double.
            edits.extend([("if (c != null && !c.Deleted)",
                          "if (c != null && !c.Deleted && c.Original != VisitFair.Visitor)"),
                         ("if (c == null || (Local.ContainsKey(c)",
                          "if (c == null || c.Original == VisitFair.Visitor || (Local.ContainsKey(c)")])
        edit(file, edits)

    market.install(lab, meta, adapt)
    raw = (lab.here/"VisitFair.cs.txt").read_text("utf-8-sig")
    body = raw[:raw.index("        private static void Shop(")]
    body = body.replace("private static PlayerMobile Visitor;", "internal static PlayerMobile Visitor;")
    body = body.replace("        private static PlayerVendor Stall;\n        private static Citizens Neighbor;\n","")
    body = body.replace("Boot, Parcel, RosterReads", "Boot, RosterReads")
    body += raw[raw.index("        private static void SetUp("):raw.index("            IronIngot goods")]
    body += """            Point3D post = Place(Market, 6, null);
            Need(post != Point3D.Zero, "market");
            Visitor.LogoutMap = Land;
            Visitor.LogoutLocation = post;
        }

"""
    body += raw[raw.index("        private static void Update()"):raw.index("        private static int Cash(")]
    body += (lab.here/"Linked.cs.txt").read_text("utf-8-sig")
    body += raw[raw.index("\n    }\n}\n\nnamespace Server.Custom.Confictura.Shardfolk"):]
    edit("LWVisitFair.cs", [(raw,body.replace("_lw/fair.tsv","_lw/linked.tsv"))])
    dispatch = """            Mobile m = e.Mobile;
            m.CloseGump(typeof(StatisticsGump));
            m.SendGump(new StatisticsGump(m, 0));"""
    edit("System/Misc/Statistics.cs", [
        (dispatch, dispatch.replace("m.SendGump(new StatisticsGump(m, 0));",
                                    """StatisticsGump report = new StatisticsGump(m, 0);
            m.SendGump(report);
            LW.VisitFair.Sent(m, report.Serial);""")),
        ("Mobile from = sender.Mobile;", """Mobile from = sender.Mobile;
                LW.VisitFair.Replied(sender, Serial, m_Origin, info.ButtonID);""")])


def integrity(lab, meta, edit):
    key = "LWUmbraGuard.cs"
    before = meta["aidInputs"]["observe"][key][0]
    edit(key, [
        ("(long)line[14] + 256L * 1024 * 1024 >= 2147483648L", "!Core.Is64Bit || IntPtr.Size != 8"),
        ("(int)line[11] != (terminal ? 1 : 0)",
         '(int)line[11] != (boot == "1" ? VisitFair.Saves : (terminal ? 1 : 0))')])
    meta["aidInputs"]["observe"][key][0] = before


def collect(lab, event, folder):
    for name, kinds, limit in (
        ("linked","roster|cut|home|platform|open|reply|request|snapshot|returned|drained|loop|fault",1200),
        ("crowd","phase|period|totals|plans|links|sample",800), ("turns","0",2), ("growth","open|end",2)):
        path = lab.safe(folder/(name+".tsv"))
        if not path.exists():
            continue
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(0 < len(rows) <= limit and all(re.fullmatch(
            r"(?:"+kinds+r")(?:\t[-a-zA-Z_0-9]+){1,36}", line) for line in rows), "Bad connected evidence")
        event[name] = rows


def seal(lab, event, i, *, offline=False):
    rows = event["rows"]
    assert event["index"] == i and event["exit"] == 0xffffffff and event["audited"] and not event.get("forced")
    assert event["save"] == (i < 2) and event["writeReturned"] == (i == 0)
    assert all(r["word"] == 8 for r in rows) and event["commitSamples"]
    market.pressure(event, 2123)
    visits = [r.split("\t") for r in event["visit"]]
    assert all(int(x[1]) <= int(y[1]) for x,y in zip(visits,visits[1:]))
    assert [v[0] for v in visits if v[0] in ("started","pulse","end","saved")] == [r["kind"] for r in rows]
    labels = [r[0] for r in visits if r[0] != "pulse"]
    if i == 1:
        assert event["client"]["established"] and not event["client"].get("watchdog")
        assert labels[:4] == ["started","connect","login","disconnect"] and labels[4:] in (["logout","end"],["end"])
    else:
        assert "client" not in event and all(r[2:4] == ["1","0"] for r in visits)
        assert labels == ["started","end"] + ["saved"] * int(i == 0)
    saves = market.rows(event, "steps", "save")
    assert len(saves) == rows[-1]["saves"] == len(event["strategies"]) == int(i < 2)
    assert not rows[0]["saves"] and not rows[-1]["clients"]
    if i < 2:
        assert saves[0][1:] == ["False","False","1",str(i==1),str(i==0)]
        pair = event["pair"] if offline else lab.verify_pair()
        assert pair["sequence"] == i+1


def proof(event, serials):
    i = event["index"]
    assert event["arch"] == event["runtime"][0] == "x64" and event["addressLimit"] is None
    platform, = market.rows(event,"linked","platform")
    assert platform[0] == "8" and int(platform[1]) > 0 and platform[2:] == ["2124","Compressor64"]
    assert not market.rows(event,"linked","fault")
    reports = market.rows(event,"linked","roster")
    assert [r[:3] for r in reports] == [["started","1","400"],["end","2","400"]]
    assert reports[0][3:] == reports[1][3:]
    life = [r.split("\t") for r in event["growth"]]
    assert [p[0] for p in life] == ["open","end"] and life[0][1:] == life[1][1:]
    assert all(p[1]=="633" and len(p)==36 and sum(map(int,p[4:]))==633 for p in life)
    cuts = market.rows(event,"linked","cut")
    assert [p[0] for p in cuts if p[0] not in ("login","disconnect")] == [r["kind"] for r in event["rows"]]
    assert len({tuple(r[3:8]) for r in cuts}) == 1 and (cuts[0][5],cuts[0][7]) == ("100","11")
    assert all(p[10] == "True" and p[9] == "False" for p in cuts if p[0] in ("started","end","saved"))
    summaries = [r for r in event["rows"] if r["kind"] != "saved"]
    trace = crowd.facts(dict(event,rows=summaries),serials,633,single=True)
    trace["turns"] = crowd.priority_rows(dict(turnWait=event["turns"]),trace)
    first = trace["links"]["open"]
    assert first == trace["links"]["end"] and first[:4] == ["1505","0","0","872"] and first[5] == "633"
    assert all(r[4:6] == [872,872] and r[10:12] == [633,633] for r in trace["samples"])
    active = dict(ledger=launch_activity.reconcile_rounds(trace)[0],
                  baseline=launch_activity.totals(trace,0,0), extra=launch_activity.totals(trace,0,1),
                  planning=sum(r[0]>0 for r in trace["plans"].values()))
    return (reports[0][3:],life[0][1:],first,cuts[0][3:8]), active


def interaction(event, prior, current):
    phases = [r.split("\t") for r in event["linked"] if r.split("\t")[0] in
              ("open","reply","request","snapshot","returned","drained")]
    assert [r[0] for r in phases] == ["open","reply","request","snapshot","returned","drained","open","reply"]
    assert all(len(r)==10 and r[6]=="True" for r in phases)
    assert all(int(a[2]) < int(b[2]) and int(a[3]) <= int(b[3]) for a,b in zip(phases,phases[1:]))
    for n,(shown,replied) in enumerate(((phases[0],phases[1]),(phases[6],phases[7])), 1):
        assert shown[4:6] == replied[4:6] and int(shown[4]) == n and int(shown[5]) != 0
        assert int(shown[3]) < int(replied[3])
    assert phases[0][5] != phases[6][5] and all(r[7] == prior for r in phases[:4])
    assert all(r[7:10]==[current,"False","1"] for r in phases[5:])
    assert all(r[9] == str(int(j>=3)) for j,r in enumerate(phases))
    assert phases[2][3] == phases[4][3]
    assert int(phases[5][3]) > int(phases[4][3])
    assert len([r for r in market.rows(event,"steps","report") if r[0]=="command"]) == 2
    frequency = int(market.rows(event,"linked","platform")[0][1])
    clock = [int(p[2]) for p in phases]
    return dict(callbackMs=round(1000*(clock[4]-clock[2])/frequency,3),
                throughIdleMs=round(1000*(clock[5]-clock[2])/frequency,3),
                interveningUpdates=int(phases[5][3])-int(phases[4][3]),
                samplesDuringWrite=sum(clock[2]<=row[0]<=clock[5] for row in event["commitSamples"]))


def verify(meta):
    pin(meta)
    assert meta["sourceUnchanged"] and meta["input"]["pin"] == source.PIN and len(meta["worldBefore"]) == 11
    assert meta["input"]["accounts"] == meta["input"]["chat"] == 0
    a,b,c = meta["boots"]
    assert [r["index"] for r in (a,b,c)] == [0,1,2] and all(r["exe"]==meta["exe"] for r in (a,b,c))
    assert a["pair"] == b["previous"] and a["pair"]["sequence"] == 1 and b["pair"]["sequence"] == 2
    initial, current, after = meta["aidImages"]
    assert current == after and len(initial) == 43 and len(current)==66
    old, = package.verify(initial,a["pair"]["manifest"])
    new, parent = package.verify(current,b["pair"]["manifest"],a["pair"]["manifest"])
    assert parent == old
    homes = market.rows(a,"linked","home")
    actors = {int(p[1]) for p in homes}
    assert len(homes)==len(actors)==400 and [int(r[0]) for r in homes]==list(range(400))
    assert len({p[6] for p in homes}) == 11
    for p, target in zip(homes,market.roster()):
        assert int(p[2]) == target[0] and p[6] == target[5]
        assert max(abs(int(p[j+2])-target[j]) for j in (1,2)) <= 18
    identity, result = proof(b, actors)
    assert proof(a, actors)[0] == identity == proof(c, actors)[0]
    assert market.rows(c,"linked","cut")[0][8] == new
    result.update(interaction(b, old, new))
    return result


def series(lab, args, meta, env):
    pin(meta)
    before = source.inventory(source.SOURCE,True)
    source.check_copy(lab.stage/"Saves",before)
    assert source.PIN == meta["input"]["pin"]
    meta["worldBefore"] = {"Saves/"+k:v[2] for k,v in before.items()}
    meta["aidImages"] = []
    env = dict(env, LW_PROJECTED="1")
    room = 6*lab.GiB - (meta["otherMiB"]+meta["stageMiB"]+600)*lab.MiB
    assert room > 8*150*lab.MiB
    try:
        for i in range(3):
            if i:
                assert {p.as_posix():h for p,h in stage_files(lab).items()} == meta["aidImages"][-1]
                assert lab.verify_pair() == meta["boots"][i-1]["pair"]
            lab.launch(meta,args,env,i,i<2)
            lab.available(lab.port)
            mapped = {p.as_posix():h for p,h in stage_files(lab).items()}
            meta["aidImages"].append(mapped)
            assert lab.usage([lab.stage]) + (meta["otherMiB"]+600)*lab.MiB < 6*lab.GiB
            print("Connected study cut",i,"closed.",flush=True)
        assert lab.verify_pair() == meta["boots"][1]["pair"]
    finally:
        meta["sourceUnchanged"] = source.inventory(source.SOURCE,True) == before
        assert meta["sourceUnchanged"]
    meta["service"] = verify(meta)
    exe = lab.safe(lab.stage/"ConficturaServer.exe")
    dest = lab.scratch/"lw432.exe"
    assert dest.resolve() == dest and lab.sha(exe) == meta["exe"]
    with dest.open("xb") as out:
        out.write(exe.read_bytes())
    assert lab.sha(dest) == meta["exe"]


def preflight():
    import check_visit_aid
    check_visit_aid.preflight(sys.modules[__name__], 12)


def controls():
    labels = ("open","reply","request","snapshot","returned","drained","open","reply")
    event = dict(linked=[],steps=["report\tcommand"]*2,commitSamples=[[150]])
    for i, label in enumerate(labels):
        event["linked"].append("\t".join(map(str,(label,100+i,100+i*20,(1,2,3,3,3,90,99,101)[i],
            1 if i < 6 else 2,31 if i < 2 else 42 if i > 5 else 0,True,"G2" if i >= 5 else "G1",
            3 <= i <= 4,int(i>=3)))))
    event["linked"].append("platform\t8\t1000\t2124\tCompressor64")
    assert interaction(event,"G1","G2")["interveningUpdates"]==87
    for i,j,value in ((0,6,"False"),(3,9,"0"),(5,8,"True"),(5,7,"G1"),(6,5,"31"),(7,5,"41"),(7,3,"99")):
        data = list(event["linked"])
        row = data[i].split("\t")
        row[j] = value
        data[i] = "\t".join(row)
        try:
            interaction(dict(event,linked=data),"G1","G2")
        except AssertionError:
            continue
        raise AssertionError((i,j))
    print("Connected evidence control and seven exclusions passed")


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in (["--prepare"],["--controls"],["--closed"])
    if sys.argv[1] == "--prepare":
        preflight()
    elif sys.argv[1] == "--controls":
        controls()
    else:
        raw = gzip.decompress((Path(__file__).resolve().parents[2] /
                              "docs/living-world/evidence/lw432.json.gz").read_bytes())
        data = json.loads(raw)
        import lab
        for boot in data["boots"]:
            seal(lab,boot,boot["index"],offline=True)
        assert data["success"] and verify(data) == data["service"]
        print(sha256(raw).hexdigest())
