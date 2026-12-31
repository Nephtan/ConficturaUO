"""Export completed saves from the already-running lw431 timer study, without controlling its process."""
import json
import sys
import time

import check_candidate
import world_store as store
from world_store import lab, need, sha, encode, observe

STAGE = "f7e99e5dc2d0bc1e922ccfc625ef40b3c7f41443293670884c3853fdd20ff7c7"
FILES = {
    "ConficturaServer.exe":"bc22fa8790813c39d9b17dc9a99369df309b2c86b367ecedf8bf01da350ab8cf",
    "Data/Scripts/LWStreetFlow.cs":"62688f69825fc7a95e1c653718263b50436b18be0c09fe21d181425d0b5aacdc",
    "Data/Scripts/LWSaveTown.cs":"20202b44ab1197ba5e7df826d64abccf6a29ab36831661c48b6a59b8712a30d2",
    "_lw/locked.tsv":"35a99a53ff1b46f86a14a375742dfd7fefff96a8a2e9c4bcf0fe3546c36c9520",
    "_lw/growth.tsv":"51984a42b131f2e9a4e7b9c15056f2eb05b05ad11d7cc1e764e20faac3375cae"}
EARLY = "f427223f8be700df6e96792577a5469572d6bf19d05bb27a1bfea1899a48ba64"
RULES = "c08e4ae617f9a26a2a6838281b8cba837bd1efca696552402e787a97acbaba9e"
SETTINGS = "d09683f8ecdd0bfe88d8ffd03b05886e6a5cba79479fc8f784e44abc6ac6b8df"


def log(stage):
    # lab.launch archives boot zero under _lw0 before any later cold read.
    first = stage/"_lw0"
    try:
        store.checked(first, True)
        return first
    except FileNotFoundError:
        return stage/"_lw"


def bind(stage):
    need(stage.parent==lab.scratch and sha(stage.name.encode())==STAGE, "only-lw431")
    folder = log(stage)
    for path in [stage,stage/"Data",stage/"Data/Scripts",folder]:
        store.checked(path,True)
    for path,digest in FILES.items():
        data = observe(folder/path[4:] if path.startswith("_lw/") else stage/path)
        if path=="_lw/growth.tsv":
            # Boot-zero opening is immutable. G25, G31 and end add rows.
            need(len(data)<=4096, "growth-log")
            data = data.splitlines(keepends=True)[0]
        need(sha(data)==digest, "wrong-visit")


def rows(stage):
    folder = log(stage)
    store.checked(folder,True)
    raw = observe(folder/"saves.tsv")
    need(len(raw)<2*lab.MiB, "save-log")
    lines = [s.rstrip("\r\n").split("\t") for s in raw.decode("utf-8-sig").splitlines(keepends=True)
             if s.endswith("\n")]
    saves = [s[1:] for s in lines if s[0]=="save"]
    pop = [s[1:] for s in lines if s[0]=="population"]
    need(8<=len(saves)<=31 and sha(encode(saves[:8]).rstrip(b"\n"))==EARLY, "wrong-history")
    if len(pop)!=len(saves):
        return None
    need(pop==[[str(i),"307" if i==1 else "400"] for i in range(1,len(saves)+1)],"population")
    for n,m in enumerate(saves,1):
        need(len(m)==29 and m[0]==str(n) and int(m[3])>=int(m[19])>=int(m[13]) and
             int(m[3])>=int(m[2]) and int(m[8])==max(0,min(n-2,5)) and int(m[9])==int(n>=8), "undrained")
    need(folder.name=="_lw" or len(saves)==31, "incomplete-boot")
    return [[s[5],s[6].lower(),s[7].lower()] for s in saves]


def sample(stage):
    # A writer may still have the log open or be archiving its directory.
    # Retry only that short read. Never ignore an inconsistent generation.
    for i in range(20):
        try:
            return rows(stage)
        except OSError as exc:
            if getattr(exc,"winerror",None) not in (2,3,32):
                raise
        except store.Refusal as exc:
            if str(exc)!="moving-source":
                raise
        time.sleep(.05)
    raise store.Refusal("no-closed-sample")


def capture(stage, marks, previous, cache, full):
    start = time.perf_counter_ns()
    lab.space()
    bind(stage)
    need(sample(stage)==marks, "unsettled")
    dirs,files = store.scan(stage)
    need(len(files)==440 and sum(s[2] for s in files.values())<3*lab.GiB, "unexpected-layout")
    kept = {}
    hashes = {}
    written = set()
    # A stable file ID can move between labels on the same volume. Hash the two
    # active native generations every time. Also re-read all slot bytes at G31.
    for key,info in sorted(files.items()):
        pin = None if full or not key.startswith("Backups/") else cache.get(info)
        if pin is None:
            raw = observe(stage/key,info)
            pin = sha(raw)
            if pin not in written:
                need(store.put(raw)==pin,"file-drift")
                written.add(pin)
            del raw
        hashes[key] = pin
        kept[info] = pin
    need(sha(encode({k:v for k,v in hashes.items() if k.startswith("Data/Shardfolk/")}))==RULES and
         hashes["Info/settings.xml"]==SETTINGS, "configuration")
    worlds = {p[:32] for p in store.subset(hashes,"Backups/PairedPins")}
    need(len(worlds)==1,"world")
    baseline = check_candidate.evidence(432)["input"]
    need(baseline["files"]==11 and baseline["accounts"]==baseline["chat"]==0, "world-only")
    cut = dict(origin="lw431", number=len(marks), world=worlds.pop(), marks=marks,
               parent=None if previous is None else store.name(previous), legacy=baseline["projection"],
               files=hashes, dirs=dirs, source=check_candidate.DATA, completed=lab.utc())
    store.validate(cut)
    # Refuse to publish if a generation, name, file identity or pin changed during observation.
    need((dirs,files)==store.scan(stage) and sample(stage)==marks,"moving-copy")
    store.publish(cut,previous)
    cache.clear()
    cache.update(kept)
    took = round((time.perf_counter_ns()-start)/1e9,3)
    print(json.dumps(dict(store.describe(cut), copiedSeconds=took, readAll=full,
                          uniqueRead=len(written), at=lab.utc())),flush=True)
    return cut


def handoff(follow):
    stage, = lab.scratch.glob("run-*")
    bind(stage)
    cache = {}
    with store.exclusive():
        cut = store.current(full=True)
        need(cut is None or cut["origin"]=="lw431", "newer-branch")
        while True:
            marks = sample(stage)
            if marks is not None:
                n = len(marks)
                need(not cut or marks[:cut["number"]]==cut["marks"],"source-rollback")
                if not cut or n>cut["number"]:
                    cut = capture(stage,marks,cut,cache,not cache or n==31)
                if not follow or n==31:
                    need(store.current(full=True)==cut,"final")
                    print("Read back every unique object in the current world, generation",n,flush=True)
                    return
            time.sleep(.25 if cut and cut['number']>=30 else 2)


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--capture-431"],["--follow-431"],["--check"]):
        raise SystemExit("Use --capture-431, --follow-431 or --check.")
    if sys.argv[1]=="--check":
        store.secure()
        print(json.dumps(store.describe(store.current(full=True))))
    else:
        handoff(sys.argv[1]=="--follow-431")
