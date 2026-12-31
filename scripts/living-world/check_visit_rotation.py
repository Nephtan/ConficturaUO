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


def closed():
    path = lab.root/"docs/living-world/evidence"/(trial.ARGS[0]+".json.gz")
    raw = gzip.decompress(path.read_bytes()) if path.exists() else (lab.scratch/(trial.ARGS[0]+".json")).read_bytes()
    meta = json.loads(raw)
    assert meta["success"] and meta["head"] == meta["source"] and not meta["edits"]
    assert meta["dataTree"] == trial.TREE == lab.git("rev-parse",meta["source"]+":Data")
    identity = verify(meta)
    print(sha256(raw).hexdigest(), identity, "G8 slot generations", [s["generation"] for s in meta["rotations"][7]])
    for b in meta["boots"][:8]:
        print("G", b["pair"]["sequence"], "cumulative through drain ms", b["drainMs"], "writer us", b["publication"]["writerUs"])


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--preflight"]:
        staff.preflight(trial, 6)
    elif sys.argv[1:] == ["--offline"]:
        offline()
    elif sys.argv[1:] == ["--closed"]:
        closed()
    else:
        raise SystemExit("Use --offline, --closed or --preflight")
