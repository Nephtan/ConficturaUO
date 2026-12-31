"""Reconcile staff dispatch, timer saves, six actual slots and one sixth-slot recovery."""
import gzip
from hashlib import sha256
import json
import re
import sys

import check_backup_package as package
import check_backup_slot as strict
from check_machine import published
import check_visit_saves as staff
import lab
import visit_rotation as trial


def states(lines, i):
    assert 0 <= i <= 8
    command = i in (1,2,3)
    plan = [("opening",0)]
    if 1 <= i <= 7:
        plan.append(("mark",0))
    if command:
        plan.append(("login",0))
        if i == 3:
            plan.extend([("admin",0), ("button",0)])
        plan.append(("bgsave" if i == 2 else "save",1))
    plan.append(("end",int(command)))
    if i < 8:
        plan.append(("seal",int(command)))
        if 4 <= i <= 7:
            plan.append(("tick",2))
        if i:
            plan.extend([("saving",3), ("moved",4), ("returned",5), ("backup",5)])
        plan.append(("saved",5 if i else 0))
    if command:
        plan.append(("completed",5))
        if i == 3:
            plan.extend([("notice",5), ("menuend",5)])
    prev, identity = 0, None
    for line, (cut,phase) in zip(lines,plan,strict=True):
        fields = line.split("\t")
        if cut == "backup":
            name, stamp, moved, info, shifted = fields
            assert name == "backup" and moved == "True" and int(info) >= 3 and int(shifted) == min(i-1,5)
        else:
            name, observed, stamp, boot, step, actor, bag, marker, quantity, internal, online, sockets = fields
            assert (name,observed,int(boot),int(step)) == ("state",cut,i,phase)
            found = tuple(map(int,(actor,bag,marker)))
            if identity is None:
                identity = found
            assert identity == found and min(found) > 0 and len(set(found)) == 3
            assert int(quantity) == (7 if i == 8 else 8-i+int(i > 0 and cut == "opening"))
            active = command and cut not in ("opening","mark")
            assert (internal,online,sockets) == (str(not active),str(active),str(int(active)))
        assert int(stamp) >= prev > -1 and int(stamp) > 0
        prev = int(stamp)
    return identity


def cut(event):
    i = event["index"]
    actor = staff.staff_cut(event, i in (1,2,3), i < 8, states)
    if 1 <= i <= 7:
        times = {s[1]:int(s[2]) for s in (r.split("\t") for r in event["staff"]) if s[0] == "state"}
        saving, = (int(s.split("\t")[1]) for s in event["steps"] if s.startswith("save\t"))
        assert times["saving"] <= saving <= times["returned"]
    return actor


def prefix(meta):
    boots = meta["boots"]
    assert len(meta["infoImages"]) == min(len(boots)-1,7)
    identities = set()
    for i,(event,files,slots) in enumerate(zip(boots,meta["saveImages"],meta["rotations"],strict=True)):
        assert event["index"] == i
        identities.add(cut(event))
        n = i+1 if i < 8 else 2
        keys = package.verify(files, *trial.pins(meta,n))
        assert int(keys[0][:16]) == n
        if i < 8:
            assert published(event) and event["pair"]["sequence"] == n and event["pair"]["files"] == 21
            if i:
                assert event["previous"] == boots[i-1]["pair"]
                prior = meta["saveImages"][i-1]
                assert files[package.STATE+"PREVIOUS"] == prior[package.STATE+"HEAD"]
                parent = package.STATE+keys[1]+"/"
                assert all(prior.get(k) == v for k,v in files.items() if k.startswith(parent))
                info = meta["infoImages"][i-1]
                assert strict.BASE <= info.keys() <= strict.INFO and info["Info/colors.set"] == meta["colorInput"]
                report, = (r.split("\t") for r in event["staff"] if r.startswith("backup\t"))
                assert int(report[3]) == sum(k.count("/") == 1 for k in info)
        else:
            assert files == meta["expanded"] == meta["saveImages"][1] and slots == meta["rotations"][7]
        assert len(slots) == min(i,6)
        for rank,item in enumerate(slots):
            number = min(i,7)-rank
            label = trial.LABELS[rank]
            assert item["generation"] == number and item["slot"].startswith(label+" (")
            assert re.fullmatch(r"\(\d+-\d+-\d{4} \d+-\d\d-\d\d\)",item["slot"][len(label)+1:],re.ASCII)
            expected, _, receipt = trial.expected(meta,number)
            assert item["files"] == expected and item["receipt"] == receipt
            strict.paired(item["files"], *trial.pins(meta,number), world=meta["rotationWorld"], receipt_sha256=receipt)
            fresh = meta["rotations"][number][0]
            assert fresh["slot"][len(trial.LABELS[0]):] == item["slot"][len(label):]
    assert len(identities) == 1
    return identities.pop()


def verify(meta):
    assert meta["testPolicy"] == "M4-95" and all(b["testPolicy"] == "M4-95" for b in meta["boots"])
    assert len(meta["boots"]) == 9 and meta["viewer"]["access"] == "Administrator"
    assert meta["args"]["label"] == trial.ARGS[0] and meta["args"]["visit_saves"]
    assert meta["registryProof"]["inputs"] == trial.REGISTRY and meta["savesInputs"]["tree"] == trial.TREE
    assert len(meta["savesInputs"]["observe"]) == 6 and trial.DRIVERS[0] in meta["savesInputs"]["drivers"]
    assert meta["boots"][8]["save"] is False
    return prefix(meta)


def offline():
    def rows(i):
        names = ('opening end seal saved', 'opening mark login save end seal saving moved returned backup saved completed',
                 'opening mark login bgsave end seal saving moved returned backup saved completed',
                 'opening mark login admin button save end seal saving moved returned backup saved completed notice menuend',
                 'opening mark end seal tick saving moved returned backup saved', 'opening end')
        order = names[i if i <= 3 else 4 if i <= 7 else 5].split()
        result = []
        for stamp,name in enumerate(order,1):
            if name == "backup":
                result.append(f"backup\t{stamp}\tTrue\t3\t{min(i-1,5)}")
                continue
            phase = (int(i in (1,2,3)) if name in ("save","bgsave","end","seal") else
                     2 if name == "tick" else 3 if name == "saving" else 4 if name == "moved" else
                     5 if i and name in ("returned","saved","completed","notice","menuend") else 0)
            count = 7 if i == 8 else 8-i+int(name == "opening" and i > 0)
            linked = 1 <= i <= 3 and stamp >= 3
            result.append(f"state\t{name}\t{stamp}\t{i}\t{phase}\t1\t2\t3\t{count}\t{not linked}\t{linked}\t{int(linked)}")
        return result
    for i in range(9):
        assert states(rows(i),i) == (1,2,3)
    n = 0
    for i in (0,1,2,3,4,7,8):
        r = rows(i)
        for damaged in [r[:a]+r[a+1:] for a in range(len(r))] + [r+[r[-1]], r[1:]+r[:1]]:
            try:
                states(damaged,i)
            except (ValueError,AssertionError):
                n += 1
            else:
                raise AssertionError("Invalid fixture passed")
    print("Nine synthetic cuts and", n, "rejections")


def completed():
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw396.json.gz").read_bytes())
    assert sha256(raw).hexdigest() == "04a181aff1769af3e30de0f97bc014bd7d0f51e82a9cca236d4c5a636fcf2461"
    meta = json.loads(raw)
    assert meta["success"] and meta["head"] == "c2a735afb9ab42a356d7117d69c698dbfc5f8f63"
    assert meta["dataTree"] == trial.TREE and verify(meta) == (1, 1073741840, 1073741841)
    boots = meta["boots"]
    assert all(b["forceCompile"] and b["exit"] == 0xffffffff for b in boots)
    assert [len(files) for files in meta["saveImages"]] == [43]+[66]*8
    assert meta["expanded"] == meta["saveImages"][1] == meta["saveImages"][8]
    assert all(set(cut) == {"Info/colors.set", "Info/News.txt", "Info/settings.xml"}
               for cut in meta["infoImages"])
    assert [slot["generation"] for slot in meta["rotations"][8]] == [7,6,5,4,3,2]
    assert [(b["index"],r["metric"],r["stride"],r["end"]) for b in boots for r in b["rawGrowth"]] == [
        (1,"handles",3,i) for i in range(12,19)]
    print("lw396. Eight publications, three staff visits, six paired slots G7 to G2.")
    print("Cold G2 + G1. All 66 files unchanged, same pack and seven boards. Seven handle rises.")


def closed():
    """The original P13 stop is immutable, including the interrupted second boot."""
    import subprocess
    import umbra
    path = lab.root/"docs/living-world/evidence/lw392.json.gz"
    raw = gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest() == "a01fa3842cd578f2cef4926614210c9cd119df64803fbefccf884d1f15186994"
    meta = json.loads(raw)
    revision = "4d28ab4f52408fe69bb1f86c9c6d51972b7186bb"
    assert not meta["success"] and meta["head"] == meta["source"] == revision and not meta["edits"]
    assert meta["dataTree"] == "8f015d2f8756adc61a2a30927a1628064b2a74b3" == lab.git("rev-parse",revision+":Data")
    assert meta["registryProof"]["inputs"] == "0df53c511e1bd7651879de990c5300d9fb0cfdeebfddf58eed171caa6db773f0"
    assert meta["args"]["label"] == "lw392"
    assert meta["stop"] == "Growth of handles" and meta["failure"] == "RuntimeError"
    for name,h in meta["savesInputs"]["drivers"].items():
        blob = subprocess.check_output(["git","show",revision+":scripts/living-world/"+name],cwd=lab.root)
        assert sha256(blob).hexdigest() == h
    first, second = meta["boots"]
    original = cut(first)
    assert published(first) and first["pair"]["sequence"] == 1 and meta["rotations"] == [[]]
    files, = meta["saveImages"]
    assert len(files) == 43 and len(package.verify(files, first["pair"]["manifest"])) == 1
    assert not second["writeReturned"] and "pair" not in second and not second["strategies"]
    assert not any(r.startswith("save\t") for r in second["steps"])
    assert second["client"]["watchdog"] and second["client"]["established"] > 0 and second["client"]["closed"]
    cuts = [row.split("\t") for row in second["staff"]]
    assert [(r[1],int(r[8]),r[10]) for r in cuts] == [
        ("opening",8,"False"),("mark",7,"False"),("login",7,"True")]
    assert all(tuple(map(int,r[5:8])) == original for r in cuts)
    assert [r.split("\t")[0] for r in second["visit"] if not r.startswith("pulse\t")] == ["started","connect","login"]
    rows = second["rows"]
    assert len(rows) == 13 and rows[-1]["ms"] == 61898 and rows[-1]["clients"] == 1
    assert second["queues"] == [[r["ms"],0,0,0] for r in rows[1:]]
    for j,(r,mark) in enumerate(zip(rows,second["guard"],strict=True)):
        assert r["accounts"] == 1 and r["healthy"] == "True" and r["saves"] == r["bodies"] == r["carry"] == 0
        expected = [1,j,r["kind"],r["ms"],r["queue"],r["handles"],0,0,0,0,0,
                    r["loops"] if j else 0,0,"handles" if j == 12 else "-"]
        assert mark.split("\t") == list(map(str,expected))
    assert list(umbra.alarms(second)) == [dict(metric="handles",end=12,stride=3,values=[429,447,459,464,467])]
    print("lw392 STOP. G1 published and reopened. Eight boards, then seven at login. No staff write.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        staff.preflight(trial, 6)
    elif sys.argv[1:] == ["--offline"]:
        offline()
    elif sys.argv[1:] == ["--completed"]:
        completed()
    elif sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("Use --offline, --closed, --completed or --preflight")
