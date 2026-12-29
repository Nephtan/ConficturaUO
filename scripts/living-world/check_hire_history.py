"""Scope the older paid-hire records against the integrated source without replaying a client."""
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import lab

LAB = lab.research / "Lab"
PAST = lab.research / "Evidence"
COPIES = "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters"
BEHAVIOR = ["Data/Scripts/Mobiles/Base/"+name+".cs" for name in ("BaseCreature","Behavior")]
SAME = ["Data/System/Source/Mobile.cs","Data/Scripts/Mobiles/Base/PlayerMobile.cs",
        "Data/Scripts/Custom/Shardfolk/CompanionLife.cs"]
CHANGED = ["Data/Scripts/Custom/Shardfolk/"+name+".cs" for name in
           ("ResidentRegistry", "ResidentStore", "CompanionParty")]
PINS = {
    "paid-control": "87940c9b415c43056578c61f755c853f72275a3657994dcd63f7233f494f8b6a",
    "paid-shift-el5": "ce1ec4d461438e003bc37ca0d8555fd445f0babfc0efbb787d94506ca52e058f",
    "keep-hire-fp147": "a9737783a3ea4ae8fe3184386c588e8784d137449abd2f16d9f2b23fb1daa2c2",
    "lease-cycle-fp176": "fd00ab8c35ebca01d2c695bacaf398267170d64679cb562742fce7e9d042c697"}


def source(path):
    return Path(path).read_bytes().replace(b"\r\n",b"\n")


def record(name, probe):
    path = PAST/"08"/(name+".json")
    assert lab.sha(path) == PINS[name]
    data = json.loads(path.read_text("utf-8-sig"))
    assert lab.sha(LAB/(probe+".cs")) == data.get("test",data.get("probe"))
    return data


def snapshot(name, probe):
    data = record(name, probe)
    tag = name.rsplit("-",1)[-1]
    receipt = PAST/"11"/("checkpoint-"+data["candidate"][:12]+".json")
    info = json.loads(receipt.read_text("utf-8-sig"))
    assert info["candidate"] == data["candidate"] and data["world"] == "empty"
    archive = lab.research/"Recovery"/"Source"/data["candidate"][:12]/"delta.zip"
    assert lab.sha(archive) == info["digest"]
    clones = sorted(p.as_posix() for p in Path(COPIES).rglob("*.cs"))
    command = COPIES + "/CheckClonesCommand.cs"
    assert len(clones) == 8 and command in clones
    assert not lab.git("diff","--name-only",lab.control,"HEAD","--",command)
    clones.remove(command)  # Inherited command. Not in the seven-file change archive.
    assert clones == sorted(p for p in info["delta"] if p.startswith(COPIES+"/"))
    with ZipFile(archive) as z:
        for p in clones + SAME + BEHAVIOR + CHANGED:
            buf = z.read("TestShard/"+p)
            assert sha256(buf).hexdigest() == info["delta"][p]
            different = p in CHANGED or (tag == "el5" and p in BEHAVIOR)
            assert (buf != source(p)) == different, (tag,p)
            if p.endswith("/ResidentStore.cs"):
                def service(b):
                    return b.split(b"public sealed class ServiceRecord\n",1)[1].split(b"\n    }",1)[0]
                assert service(buf) == service(source(p))
    for k, digest in data.get("photos",{}).items():
        assert k.isalpha() and lab.sha(PAST/"08"/(tag+"-"+k+".jpg")) == digest
    print(tag, "seven clone sources, Mobile, PlayerMobile, CompanionLife and ServiceRecord match",
          "prior transfer code" if tag=="el5" else "current transfer code")
    return data


def pending():
    data = record("paid-control","FollowerRights")
    assert lab.sha(PAST/"08/paid-control.patch") == data["patch"]
    assert len(data["files"]) == 4 and set(BEHAVIOR) <= set(data["files"])
    for path, (_,patched) in data["files"].items():
        assert sha256(source(path)).hexdigest() == patched
    assert len(data["checks"]) == 29 and data["checks"][10:17] == [
        "transfer refused before targeting","pending target refused","queued order cleared",
        "pending transfer refused","pending callback kept buyer","new master refused","term and balance preserved"]
    assert "ordinary horse transferred" in data["checks"]
    print("paid-control pending callback and transfer controls match the four patched sources")


def paused(data, people, hours, expected):
    prev = data["samples"]["PREVIOUS"]
    end = data["samples"]["HEAD"]
    assert end["pair"]["matchedLive"] and not any(r["Kind"]=="OfflineHire1" for r in end["entries"])
    r, = [r for r in prev["entries"] if r["Kind"]=="OfflineHire1"]
    assert r["Status"] == "paused" and int(r["ResumeUtc"]) == int(prev["ticks"])
    assert tuple(int(r[k]) for k in ("Original","Body","Hirer")) == people
    assert int(r["Earned"]) == int(r["Contract"])*hours
    assert int(r["ExpiresUtc"])-int(r["ResumeUtc"]) == expected
    return int(r["Earned"])


def returning():
    data = snapshot("paid-shift-el5","PaidShift")
    rows = data["rows"]
    assert paused(data, (2,3,1), 2, 71868690215) == 720
    assert len(rows) == 24 and rows[0][12:14] == ["740","207"]
    assert rows[0][17] == "207"
    for r in rows:
        assert [int(r[k],16) for k in (3,14,18)] == [1,2,3] and r[7]=="Player"
    assert all(r[22:24] == ["True","True"] and int(r[-1]) == 71868690215 for r in rows[5:10])
    assert [r[:2] for r in rows[7:9]] == [["1","save"],["2","start"]]
    assert rows[11][:2] == ["2","login"] and rows[11][22:28] == ["True","False","True","True","Follow","True"]
    assert 0 < int(rows[11][-1]) < 71868690215 and all(r[8] == "4" for r in rows[5:12])
    assert all((r[12],r[13],r[17]) == ("20","207","927") for r in rows[5:])
    assert rows[-1][22] == "False" and rows[-1][-1] == "0"
    print("el5 paid 720, saved, restored and held 71868690215 ticks until return, ended free")


def trade():
    data = snapshot("keep-hire-fp147","LeaseTrade")
    rows = data["rows"]
    assert all(r[7:9] == ["True","buyer"] and r[12:18] == ["True","True","False","680","680","680"]
               and r[32:36] == rows[0][32:36] and r[37:] == ["Player","Player"] for r in rows)
    command, = [i for i,r in enumerate(rows) if r[1]=="buyer aldo transfer"]
    assert command == 5 and rows[command][11] == "True"
    assert all(r[2:6] == ["True","True","False","False"] for r in rows[:command+1])
    assert rows[8][4:6] == ["True","True"] and rows[8][23] == "buyer" and rows[9][23] == "other"
    assert rows[8][18:20] == ["5","0"] and rows[9][18:20] == ["4","1"]
    ref = data["record"]
    lease = ref["fields"]
    assert ref["pair"]["matchedLive"] and [lease[k] for k in ("Kind","Hirer","Status","Contract","Earned")] == [
        "OfflineHire1","3","paused","680","680"]
    assert int(lease["ExpiresUtc"])-int(lease["ResumeUtc"]) == 33256255913
    print("fp147 hire retained. Horse moved. Paused 33256255913 ticks. No reload.")


def prepared():
    data = snapshot("lease-cycle-fp176","LeaseCycle")
    assert not data["partial"] and paused(data,(1,3,2),2,72000000000) == 1360
    rows = data["rows"]
    assert [r[1] for r in rows] == ["offer","paid","paused","save","restored","quote","expired","save"]
    assert all([int(r[k],16) for k in (2,3,4)] == [1,2,3] for r in rows)
    assert rows[0][14:16] == ["0","1379"] and all(r[14:16] == ["1360","19"] for r in rows[1:])
    assert all(r[16] == "72000000000" and r[10] == "4" for r in rows[1:6])
    assert all(r[16] == "0" and r[10] == "0" for r in rows[6:])
    print("fp176 prepared direct 1360g, cold 72000000000 ticks, forced expiry, zero slots")


if __name__ == "__main__":
    assert __debug__ and not lab.git("status","--porcelain","--","Data")
    print("Compared with",lab.git("rev-parse","HEAD:Data"))
    pending()
    returning()
    trade()
    prepared()
