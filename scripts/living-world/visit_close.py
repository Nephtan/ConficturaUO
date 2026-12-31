"""Single private Administrator. Retain only the matching uninstrumented Release server."""
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import check_backup_package as package
from matched import stage_files
import umbra
import visit_saves

LABEL = "lw415"
TREE = "16a2d5410d6e25c064a76ec34bb958d994ca1662"
REGISTRY = "5035c940867ffa322c9cd4a3d40685f6f198d5d900eadf0d22e29137ac0f2e9b"
INPUTS = {
    "Data/System/Source/World.cs": "dd380c7643fe7e17e2e39bca0a4971b6760da3376d1ce478f85d41622bbddb77",
    "Data/System/Source/Persistence/ParallelSaveStrategy.cs": "42772137b2f4ce449cb53eeb8f5c03fcd0ec519a7b0a97f017fa1f34e5a1a284",
    "Data/System/Source/Main.cs": "c1144cb7e4bc0b635893e7cceff4afe99776486c6443c4b21c5adc6c5c77d140",
    "Data/Scripts/Custom/Shardfolk/ResidentRegistry.cs": "33c4244723272570cf1c0ce777d187bfa3c7311123cf9858f857cb77220bce7a",
    "Data/Scripts/Custom/Shardfolk/ResidentStore.cs": "93cfb84edb0b12cc06d51145c8d3129c4be595842fdd48b6d42160ee06cc0c13",
    "Data/Scripts/System/Misc/AutoSave.cs": "c79a6a14773963efef836c7570d2ec4170d1bac53515f1e81ae05cb1e67ed80d",
    "Data/Scripts/System/Misc/CrashGuard.cs": "bd97f5c01789806b3260b149dec17df7ca47383648b50d1da00224193dfbc69f",
    "Data/Scripts/Custom/Government System/CityUpgradeSystem.cs": "f4fc1071dbce58143778e46bbe03a20a1cf0d43545e3d4c165110504d9d93d23"
}
ARGS = [LABEL, *visit_saves.ARGS[1:]]
for name in INPUTS:
    ARGS.extend(["--overlay", name])


def lock(lab):
    proof = lab.root/"docs/living-world/evidence"/(LABEL+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not proof.exists() and all(lab.sha(lab.root/k) == v for k, v in INPUTS.items())
                and not lab.git("diff", "--name-only", "HEAD", "--", "scripts/living-world")
                and not lab.git("ls-files", "--others", "--exclude-standard", "--", "scripts/living-world"),
                "Expected the registered save candidate")


def install(lab, meta):
    import visit_aid
    lab.require(meta["args"]["visit_saves"] and meta["edits"] == INPUTS and
                meta["args"]["world"] == "empty" and meta["args"]["label"] == LABEL and
                meta["dataTree"] == TREE, "Wrong close inputs")
    base = lab.stage / lab.SCRIPT
    changes = {}
    meta["closeInputs"] = dict(tree=TREE, observe=changes, drivers={name:lab.sha(lab.here/name) for name in
                               ("visit_close.py","visit_saves.py","visit_aid.py","viewer.py","settings.py",
                                "check_backup_package.py","umbra.py","lab.py","matched.py","machine.py","check_machine.py")})
    lab.install(meta, "VisitClose")
    lab.install(meta, "UmbraGuard")
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD, "Guard input")

    def edit(file, pairs):
        path = lab.safe(base/file)
        before = lab.sha(path)
        body = path.read_text("utf-8-sig")
        for old, new in pairs:
            body = umbra.one(body, old, new)
        if file == "LWUmbraGuard.cs":
            # Every native save requires a separate snapshot, including staff commands.
            body = umbra.one(body, "(int)line[11] != (terminal ? 1 : 0)", "(int)line[11] != VisitClose.Begun")
        if file == "LWSession.cs":
            body = umbra.one(body, "VisitAid.BeforeWrite();", "VisitClose.BeforeWrite();")
        lab.atomic(path, body.encode("utf-8-sig"))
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
        (watch, "            VisitClose.Start(Account);\n" + watch)])
    page = "from.SendGump(new AdminGump(from, page, 0, null, notice, null));"
    edit("System/Commands/Gumps/AdminGump.cs", [
        ("SaveWorld(out notice);", "LW.VisitClose.Button(from, sender, info.ButtonID, "
         "m_PageType == AdminGumpPage.Administer_Server);\n                            SaveWorld(out notice);"),
        (page, page + "\n                    if (index == 200) LW.VisitClose.Reply(from, notice);"),
        ("private void Shutdown(bool restart, bool save)\n        {",
         "private void Shutdown(bool restart, bool save)\n        {\n"
         '            if (Core.Service) throw new InvalidOperationException("Save only");')])
    visit_aid.guard(lab, base, edit, False)
    path = lab.safe(lab.stage / "Data/GovernmentVersion.xml")
    lab.require(ET.parse(path).getroot().text == "2.3" and not (lab.stage/"Saves").exists(), "Synthetic city cut")
    meta["closeInputs"]["current"] = lab.sha(path)
    lab.atomic(path, b"<Version>2.21</Version>\n")
    meta["closeInputs"]["opening"] = lab.sha(path)


def collect(lab, event, folder):
    path = lab.safe(folder / "close.tsv")
    if path.exists():
        data = path.read_text("utf-8-sig")
        rows = data.splitlines()
        lab.require(data.endswith("\n") and 0 < len(rows) <= 80 and all(
            re.fullmatch(r"[a-z]+(?:\t\d+){9}(?:\t(?:False|True)){4}", s) for s in rows), "Save cut")
        event["closeCuts"] = rows


def seal(lab, event, index):
    lab.require(event["index"] == index and __debug__, "Wrong save order")
    check(event, index)


def check(event, index):
    expected = (1, 5, 0)[index]
    opening = (0, 1, 6)[index]
    rows = [s.split("\t") for s in event["closeCuts"]]
    kinds = [r[0] for r in rows]
    assert rows[0][0] == "opening" and int(rows[0][4]) == opening
    assert all(int(r[2]) == index and r[6:10] == rows[0][6:10] and r[9] == "8" for r in rows)
    assert all(int(x[1]) <= int(y[1]) and int(x[5]) <= int(y[5]) for x,y in zip(rows, rows[1:]))
    assert [r[0] for r in rows if r[0] in ("begin","hooks","registered")] == ["begin","hooks","registered"] * expected
    assert [int(r[3]) for r in rows if r[0] == "begin"] == list(range(1, expected+1))
    assert all(r[11]=="True" and r[13]=="False" and int(r[4]) == opening+int(r[3])-1
               for r in rows if r[0]=="begin")
    assert int(rows[-1][3]) == expected and int(rows[-1][4]) == opening+expected
    assert rows[-1][10:] == ["False","False","False","True"]
    assert event["rows"][-1]["saves"] == expected == len(event["strategies"])
    assert event["strategies"] == ["parallel"] * expected
    assert event["forceCompile"] and event["audited"] and not event.get("incomplete")
    assert len(event["rows"]) == len(event["guard"]) == len(event["queues"])+1+int(index < 2)
    assert all(x.endswith("\t-") for x in event["guard"]) and all(not any(x[1:]) for x in event["queues"])
    assert all(r["healthy"]=="True" and r["accounts"]==1 and r["bodies"]==r["residents"]==0
               and not r["carry"] for r in event["rows"])
    saves = [s.split("\t") for s in event["steps"] if s.startswith("save\t")]
    assert len(saves) == expected
    assert all(s[2:5] == ["False","False","1"] for s in saves)
    assert [s[6] for s in saves] == (["False"]*4 if index==1 else []) + ["True"]*int(index<2)
    if index != 1:
        assert "client" not in event and kinds == (["opening","end","terminal","begin","hooks","registered","saved"]
                                                  if not index else ["opening","end"])
        return
    assert event["client"]["established"] and not event["client"].get("watchdog") and event["client"]["exit"] == 0
    assert [s.split("\t")[0] for s in event["visit"] if s.split("\t")[0] in ("login","disconnect")] == ["login","disconnect"]
    assert [k for k in kinds if k not in ("begin","hooks","registered","published")] == [
        "opening","login","bgsave","save","admin","button","save","notice","upgradecitysystem",
        "upgradecitysystem","disconnect","end","terminal","saved"]
    assert [int(r[4]) for r in rows if r[0]=="published"] == [2,3,4,5]
    assert [(r[0],int(r[3])) for r in rows if r[0] in ("bgsave","save","notice","upgradecitysystem")] == [
        ("bgsave",1),("save",2),("save",3),("notice",3),("upgradecitysystem",4),("upgradecitysystem",4)]
    assert all(r[10]=="True" for r in rows[kinds.index("login"):kinds.index("disconnect")])
    assert all(r[12:] == ["False","True"] for r in rows if r[0] in ("published","notice","upgradecitysystem"))


def verify(meta):
    boots = meta["boots"]
    assert len(boots)==3 and meta["args"]["label"] == LABEL and meta["testPolicy"] == "M4-95"
    assert meta["edits"] == INPUTS and meta["registryProof"]["inputs"] == REGISTRY
    assert len(meta["coreInputs"])==123 and meta["hostProfile"]["selector"]=="native"
    assert all(not name.startswith("Data/System/Source/") or
               meta["coreInputs"][name[len("Data/System/Source/"):]] == value for name,value in INPUTS.items())
    ids = boots[0]["closeCuts"][0].split("\t")[6:10]
    for i,event in enumerate(boots):
        check(event,i)
        assert event["closeCuts"][0].split("\t")[6:10] == ids
        assert event["save"] == (i<2)
        if i<2:
            assert event["pair"]["sequence"] == (1,6)[i]
            package.verify(event["closeImage"],event["pair"]["manifest"],
                           event.get("closePrevious",{}).get("manifest"))
    assert boots[1]["closeImage"] == boots[2]["closeImage"] and len(boots[2]["closeImage"])==66
    assert boots[0]["cityVersion"] == "2.21" and boots[1]["cityVersion"] == boots[2]["cityVersion"] == "2.3"


def series(lab, args, meta, env):
    for i in range(3):
        if i:
            lab.require(lab.verify_pair() == event["pair"] and image() == event["closeImage"], "Changed prior pair")
        lab.launch(meta, args, env, i, i < 2)
        event = meta["boots"][i]
        def image():
            return {k.as_posix():v for k,v in stage_files(lab).items()}
        event["closeImage"] = image()
        event["cityVersion"] = ET.parse(lab.safe(lab.stage/"Data/GovernmentVersion.xml")).getroot().text
        if i==1:
            event["closePrevious"] = lab.verify_pair(previous=True)
        print("Saved staff cut", i, len(event["closeImage"]), "files", flush=True)
    verify(meta)


def retain(lab, meta, out):
    verify(meta)
    source = lab.safe(lab.stage/"ConficturaServer.exe")
    dest = out.with_suffix(".exe")
    lab.require(meta["hostProfile"]["build"] == "Release|x86" and meta["hostProfile"]["arch"]=="x86"
                and not meta["args"]["queue_audit"] and lab.sha(source)==meta["exe"]
                and dest.resolve()==dest, "Unverified Release image")
    with dest.open("xb") as output:
        output.write(source.read_bytes())
    lab.require(lab.sha(dest)==meta["exe"], "Release image drift")


def main(args):
    if args == ["--preflight"]:
        import check_visit_saves as staff
        staff.preflight(sys.modules[__name__],4,"closeInputs")
    elif args == ["--closed"]:
        import json
        import gzip
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL+".json.gz")
        data = json.loads(gzip.decompress(path.read_bytes()))
        assert data["success"]
        verify(data)
        print("Native commands, publication, city version, G6/G5 and cold pair reconciled")
    else:
        raise SystemExit("Use --preflight or --closed")


if __name__=="__main__":
    main(sys.argv[1:])
