"""Exceptional, isolated comparisons. No projection can replace the ongoing test world."""
from hashlib import sha256
import json
import re
import sys

import owner_world as world
import world_store as w
from world_store import need

# Only the unpaired input kept *within* the current chain is eligible here.
# The identical original world is necessary for a comparison to a reader
# without resident support and for the independent stable migration fixture.
PURPOSE = {"lw439":"matched-original","lw434":"matched-400","lw435":"matched-idle",
           "lw440":"matched-route-400","reg29":"stable-upgrade"}
PIN = "6c7b8217afb1a04a9cd3ca00bfe312dfc8b21f39457201be4f7c7f0fcb1f2460"


def basis(cut,label):
    need(label in PURPOSE and cut["number"]>=31,"no-comparison")
    stamps = cut["legacy"]
    need(stamps.keys()==world.PAYLOAD and len(stamps)==11,"projection")
    original = dict(accounts=0,chat=0,savedResidents=0,originalAccounts=0,
                    files=11,included=11,pin=world.PIN,native=dict(world.TOTALS),
                    bytes=135187338,projection=stamps)
    reason = dict(usage=PURPOSE[label],generation=cut["number"],checkpoint=w.sha(w.encode(cut)))
    verify(label,original,reason)
    return original,reason


def verify(label,original,reason):
    raw = json.dumps(original,sort_keys=True,separators=(",",":")).encode()
    need(sha256(raw).hexdigest()==PIN,"wrong-world")
    need(label in PURPOSE and set(reason)=={"usage","generation","checkpoint"} and
         reason["usage"]==PURPOSE[label] and type(reason["generation"]) is int and reason["generation"]>=31 and
         re.fullmatch("[0-9a-f]{64}",reason["checkpoint"]),"wrong-exception")


def empty(target):
    try:
        target.lstat()
    except FileNotFoundError:
        return
    raise w.Refusal("occupied-projection")


def stage(lab,meta,label):
    # lab.exclusive owns this short-lived directory. Neither the protected
    # world nor a caller-supplied export path can ever be the destination.
    if label=="reg29":
        need(meta["label"]==label and meta["name"]=="Stabling","wrong-suite")
    else:
        need(meta["args"]["label"]==label and meta["args"]["world"]=="frozen"
             and meta["args"]["probe"]=="Wave","wrong-comparison")
    dest = lab.stage
    need(dest.parent==lab.scratch==w.lab.root/"output/lw" and dest.resolve()==dest and
         re.fullmatch(r"run-[a-z0-9_]{8}",dest.name),"protected-world")
    w.checked(dest,True)
    for d in ("Saves","Backups","ShardfolkState"):
        empty(dest/d)
    with w.exclusive():
        cut = w.current()
        need(cut is not None,"no-origin")
        w.validate(cut)
        original,reason = basis(cut,label)
        folder = lab.safe(dest/"Saves")
        folder.mkdir()
        for name in sorted(world.PAYLOAD):
            path = lab.safe(folder/name)
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as handle:
                handle.write(w.unpack(original["projection"][name]))
        facts = world.inventory(folder,False)
        need({k:v[2] for k,v in facts.items()}==original["projection"] and
             sum(v[0] for v in facts.values())==original["bytes"],"projection-output")
        world.check_indices(folder)
        need(cut==w.current(),"newer-parent")
        # "comparison" denotes a historical multi-arm replay in the lab readers.
        meta["checkpointUse"] = reason
        return original


def controls():
    import check_candidate
    reference = check_candidate.evidence(432)["input"]
    w.secure()
    cut = w.current()
    w.validate(cut)
    # Exercise metadata only. No extraction, lab, native boot or world update.
    test = dict(cut,number=max(31,cut["number"]))
    for label in PURPOSE:
        data,reason = basis(test,label)
        need(data==reference,"different-projection")
    wrong = [dict(test,number=30),dict(test,legacy={})]
    for k in test["legacy"]:
        fake = test["legacy"].copy()
        fake[k]="f"*64
        wrong.append(dict(test,legacy=fake))
    wrong.append(dict(test,legacy=dict(test["legacy"],extra="f"*64)))
    count = 0
    for fn,args in [(basis,(bad,label)) for bad in wrong]+[
            (basis,(test,"lw437")),(verify,("lw434",data,reason)),(empty,(w.ROOT,)),
            (verify,(label,data,dict(reason,checkpoint="unbound")))]:
        try:
            fn(*args)
        except w.Refusal:
            count+=1
            continue
        raise AssertionError("inconsistent comparison accepted")
    print("Matched",len(PURPOSE),"uses and",len(data["projection"]),"world-only fingerprints. Rejected",count)


if __name__=="__main__":
    if not __debug__ or sys.argv[1:]!=["--controls"]:
        raise SystemExit("Use --controls for a read-only check")
    controls()
