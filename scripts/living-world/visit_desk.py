"""A sterile Administrator exercises the ordinary desk and population command paths."""
import re
import sys

from matched import Parent, stage_files
import umbra

ARGS = ["lw409", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-desk"]
TREE = "16a2d5410d6e25c064a76ec34bb958d994ca1662"

REGISTRY = "20042cf488e24b7e09c28e4b75d8f8312762d770eb092deae5e09a12bfa5ffe9"


def lock(lab):
    proof = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not proof.exists() and not lab.git("status", "--porcelain"), "Expected the sterile desk visit")


def install(lab, meta):
    import visit_aid
    lab.require(meta["args"]["visit_desk"] and not meta["edits"] and meta["args"]["world"] == "empty" and
                meta["args"]["label"] == ARGS[0] and lab.git("rev-parse", "HEAD:Data") == TREE, "Wrong desk inputs")
    base = lab.stage / lab.SCRIPT
    changes = {}
    meta["deskInputs"] = dict(tree=TREE, observe=changes, drivers={name:lab.sha(lab.here/name) for name in
                              ("visit_desk.py","visit_aid.py","visit_tailor.py","viewer.py","settings.py",
                               "umbra.py","lab.py","matched.py","check_machine.py")})
    lab.install(meta, "VisitDesk")
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Unexpected guard")

    def edit(file, pairs):
        path = lab.safe(base/file)
        before = lab.sha(path)
        code = path.read_text("utf-8-sig")
        for left, right in pairs:
            code = umbra.one(code, left, right)
        lab.atomic(path, code.encode("utf-8-sig"))
        changes[file] = [before, lab.sha(path)]
        if file.startswith("LW"):
            meta["probes"][path.stem[2:]] = lab.sha(path)

    new = "                Account = new Account(id, pass);"
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [
        (new, new + "\n                Account.AccessLevel = AccessLevel.Administrator;\n                Account.Young = false;"),
        ("!Account.Banned && Account.AccessLevel == AccessLevel.Player",
         "!Account.Banned && Account.AccessLevel == AccessLevel.Administrator"),
        ("m.AccessLevel == AccessLevel.Player", "m.AccessLevel == AccessLevel.Administrator"),
        (watch, "            VisitDesk.Start(Account);\n" + watch)])
    sf = "Custom/Shardfolk/"
    sent = "            from.SendGump(new ResidentDesk(from, page, help, result, filter, proposal));"
    answer = "            if (DateTime.UtcNow >= Expires || (Administrative(Drawn)"
    edit(sf+"ResidentDesk.cs", [
        (sent, sent + "\n            LW.VisitDesk.Sent(from, (int)page, proposal, result);"),
        ("            Closed = true;\n            if (info == null", """            Closed = true;
            if (info != null && sender != null && sender == Session && sender.Mobile == Owner && info.ButtonID != 0)
                LW.VisitDesk.Answer(Owner, (int)Drawn, info.ButtonID,
                    info.TextEntries == null ? 0 : info.TextEntries.Length, ControlVersion, false);
            if (info == null"""),
        (answer, """            LW.VisitDesk.Answer(Owner, (int)Drawn, info.ButtonID,
                info.TextEntries == null ? 0 : info.TextEntries.Length, ControlVersion, true);
""" + answer)])
    result = "            from.SendMessage(result);"
    edit(sf+"ResidentCommands.cs", [(result, result + "\n            LW.VisitDesk.Total(from, action, result);")])
    admitted = "            string result = admit(m_Local.Facet, place, job, key);"
    edit(sf+"SettlementBatch.cs", [(admitted, admitted + '\n            LW.VisitDesk.Cut("local");')])
    anchor = "        internal static int Count { get { return Claims.Count; } }"
    edit(sf+"StandingSpots.cs", [(anchor, anchor + """
        internal static void VisitClaims()
        {
            foreach (ResidentMobile actor in Claims.Keys)
                LW.UmbraGuard.Owner(ResidentRegistry.ActiveProfile(actor) != null);
        }""")])
    visit_aid.guard(lab, base, edit, True, desk=True)


def collect(lab, event, folder):
    path = lab.safe(folder/"desk.tsv")
    if path.exists():
        rows = path.read_text("utf-8-sig").splitlines()
        lab.require(len(rows) <= 2500 and all(re.fullmatch(
            r"(?:cut|actor|sent|answer|command|total)(?:\t[-a-zA-Z0-9_]+)+", r) for r in rows), "Desk record")
        event["desk"] = rows


def pressure(event):
    import lab
    rows = event["rows"]
    assert not event.get("incomplete") and len(event["guard"]) == len(rows)
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    q = []
    for ordinal, (line, row) in enumerate(zip(event["guard"], rows)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (event["index"], ordinal, row["kind"], row["ms"],
                                             row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        assert row["accounts"] == 1 and row["residents"] == row["bodies"] and not row["carry"]
        assert all(0 <= int(n) <= int(poll)*row["residents"] for n in mark[6:9])
        assert mark[9:] == [mark[8], "0", str(row["loops"] if poll else 0), "0", "-"]
        assert row["clients"] <= int(row["kind"] == "pulse" and event["index"] == 1)
        if poll:
            q.append([row["ms"], *map(int, mark[6:9])])
    assert q == event["queues"] and q


def session(event, index):
    import visit_tailor
    visit_tailor.session(event, index, guard=pressure)


def cuts(boot):
    actors, roster = {}, {}
    records = [row.split("\t") for row in boot["desk"]]
    assert all(int(v[1]) <= int(w[1]) for v,w in zip(records, records[1:]))
    assert records[0][7] == "opening" and records[-1][0] in ("cut","actor")
    for v in records:
        if v[0] == "cut":
            cut = v[6]
            assert int(cut) == len(roster)+1
            roster[cut] = (v[7], int(v[4]), {})
        if v[0] == "actor":
            assert v[6] == cut and v[7] not in roster[cut][2] and len(v) == 26
            assert re.fullmatch("local-[0-9a-f]{24}", v[9]) and v[20:22] == ["1000","1"]
            assert v[17] and (int(v[19]) == 0 if v[17] == "Merchant" else 0 < int(v[19]) <= 1000)
            person = tuple(v[7:22])
            assert actors.setdefault(v[7],person) == person
            roster[cut][2][v[7]] = person
    assert all(n == len(people) for _,n,people in roster.values())
    return records, list(roster.values())


def verify(meta):
    from check_machine import published
    assert meta["registryProof"]["inputs"] == REGISTRY
    assert meta["testPolicy"] == "M4-95" and meta["viewer"]["access"] == "Administrator"
    assert meta["dataTree"] == meta["deskInputs"]["tree"] == TREE and not meta["edits"]
    images = meta["deskImages"]
    assert list(map(len,images)) == [43,66,66] and images[1] == images[2]
    assert len(meta["boots"]) == 3
    history = []
    staff = set()
    for i,boot in enumerate(meta["boots"]):
        session(boot,i)
        assert i == 2 or published(boot)
        records, states = cuts(boot)
        staff.update(v[5] for v in records)
        assert states[-1][0] == ("saved" if i < 2 else "end")
        if i == 1:
            rows = records
        else:
            assert all(r[0] in ("cut","actor") for r in records)
        history.extend(states)
    assert len(staff) == 1
    local = [p for kind,n,p in history if kind == "local"]
    assert len(local) == 2 and [len(p) for p in local] == [1,2]
    both = local[-1]
    assert all(len({p[k] for p in both.values()}) == 2 for k in (0,1,2,3,11))
    assert all(abs(int(p[5])-3010) <= 12 and abs(int(p[6])-1010) <= 12 and p[7]=="5" for p in both.values())
    people = {}
    for kind,n,p in history:
        if kind == "local":
            assert n == len(people)+1 and people.items() <= p.items()
            people = p
        assert people == p
    assert all(r[3]=="0" for r in rows if r[0]=="cut" and r[7] in ("end","saved"))
    answers = [r for r in rows if r[0]=="answer"]
    assert all(r[11:14]==["3010","1010","5"] for r in answers)
    assert [v[6:10] for v in answers if v[10]=="0"] == [v[6:10] for v in answers if v[10]=="1"]
    choices = [v for v in answers if v[10]=="1"]
    button = [(int(v[7]),int(v[4])) for v in choices]
    previous = -1
    for step in [(7,0),(8,0),(5,0),(222,0),(224,0),(222,0),(223,0),(5,1),(222,1),(223,2)]:
        previous = button.index(step,previous+1)
    assert [(v[3],int(v[4]),v[2]==v[9]) for v in choices if v[7]=="223"] == [("0",0,True),("0",2,False)]
    assert all(v[8]=="3" for v in choices if v[7]=="222")
    assert [(v[8],v[4]) for v in rows if v[0]=="sent" and v[8] in ("cancel","batch","stale")] == [
        ("cancel","0"),("batch","0"),("stale","2")]
    assert [v[3:5] for v in rows if v[0]=="total" and v[6]=="1"] == [["0","2"]]
    assert [v[3:5] for v in rows if v[0]=="command" and v[6:8]==["botpopulate","add"]] == [["1","1"]]
    assert any(v[0]=="command" and v[6:8]==["shardfolk","lower"] for v in rows)
    print("Sterile staff desk",button,"custody cuts",len(history),"careers",[p[10] for p in both.values()])


def series(lab, args, meta, env):
    images = meta["deskImages"] = []
    parent = None
    for i in range(3):
        if i:
            lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair, "Desk parent changed")
        lab.launch(meta, args, env, i, i < 2)
        if i < 2:
            parent = Parent(lab, meta["boots"][i]["pair"], i + 1)
            files = parent.hashes
        else:
            lab.available(lab.port)
            files = stage_files(lab)
            lab.require(files == parent.hashes and lab.verify_pair() == parent.pair, "Cold desk write")
        images.append({k.as_posix():v for k,v in files.items()})
        print("Staff desk cut",i,"closed.",flush=True)
    verify(meta)

def closed():
    import gzip
    import hashlib
    import json
    import lab
    path = lab.root/"docs/living-world/evidence/lw409.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "f5414856f5f6bb903d2f97789753bcc8dce3e54321afc72f8421ededaaf53fe8"
    meta = json.loads(raw)
    assert meta["head"] == "578419e03b533d1cfef900f6d81a3f4f2017a70b" and meta["success"]
    verify(meta)
    rows, _ = cuts(meta["boots"][1])
    order = []
    for r in rows:
        if r[0]=="command":
            order.append((r[6],r[7],int(r[4])))
        if r[0]=="sent" and r[8] in ("cancel","batch","stale"):
            order.append((r[8],int(r[2]),int(r[4])))
        if r[0]=="answer" and r[7]=="223" and r[10]=="1":
            order.append(("confirm",int(r[9]),int(r[2])))
        if r[0]=="cut" and r[7]=="local":
            order.append(("local",int(r[2]),int(r[4])))
    assert order == [("bots","none",0),("cancel",0,0),("confirm",0,0),("batch",1,0),("local",2,1),
                     ("botpopulate","add",1),("local",5,2),("confirm",3,6),("stale",6,2),
                     ("shardfolk","lower",2),("shardfolk","status",2),("botlist","none",2)]
    assert [r[6] for r in rows if r[0]=="sent"][-3:] == ["2","3","230"]
    print("One current and one stale submission. Two profiles retained through G2.")


if __name__ == "__main__":
    if __debug__ and sys.argv[1:] == ["--closed"]:
        closed()
    elif __debug__ and sys.argv[1:] == ["--preflight"]:
        import check_visit_saves
        check_visit_saves.preflight(sys.modules[__name__], 7, "deskInputs")
    else:
        raise SystemExit("Use --preflight or --closed")
