"""Exact local custody for the continuing shard. A separate comparison never calls these writers."""
from pathlib import Path
import json
import stat

import world_store as w
import onward
from world_store import need, checked, observe, sha, encode

# One working world, retained even on a fault or shutdown. CURRENT is its verified checkpoint.
SHARD = w.ROOT/"Shard"
ENTRY = w.ROOT/"installed.json"
COHORT_NAME = "lw431-cohort.bin"
WORLD_FILES = w.AREAS
CONFIG = {"Population","HomeQuotas","Places","Settlements"}


def origin_index():
    raw = observe(w.ROOT/COHORT_NAME)
    need(len(raw)==633*8 and sha(raw)==onward.COHORT,"synthetic-cohort")
    return raw


def directory_present(path):
    try:
        checked(path,True)
        return True
    except FileNotFoundError:
        return False


def identify(stage):
    """Inventory every mutable world path after the server has drained and exited."""
    dirs,files = w.scan(stage)
    result = {}
    for key,stamp in files.items():
        result[key] = sha(observe(stage/key,stamp))
    need((dirs,files)==w.scan(stage),"world-in-use")
    return dirs,result


def same(stage,cut):
    need(stage==SHARD and identify(stage)==(cut["dirs"],cut["files"]),"working-world-disagrees")
    need(observe(stage/COHORT_NAME)==origin_index(),"cohort-index")


def seed_plan(parent,base,config):
    """Only the original handoff populates an empty stage. Never stage over a running world."""
    need(parent["origin"]=="lw431" and parent["number"]==31 and set(config)==CONFIG,"first-handoff")
    need(set(base)=={"Data/Shardfolk/"+s+".cfg" for s in w.RULES}|{"Info/colors.set","Info/settings.xml"},
         "fresh-inputs")
    for path,digest in base.items():
        if path.startswith("Data/Shardfolk/") and Path(path).stem in CONFIG:
            old,new = config[Path(path).stem]
            need(digest==old and parent["files"][path]==new and old!=new,"unreviewed-settings")
        else:
            need(parent["files"][path]==digest,"config-drift")
    return [k for k,v in parent["files"].items() if k not in base or base[k]!=v]


def first(parent,config):
    need(not w.present(ENTRY) and not w.present(SHARD/COHORT_NAME),"already-installed")
    base = {}
    for area in WORLD_FILES:
        path = SHARD/area
        if area in ("Data/Shardfolk","Info"):
            checked(path,True)
            for item in path.iterdir():
                base[item.relative_to(SHARD).as_posix()] = sha(observe(item))
        else:
            need(not directory_present(path),"prior-world")
    plan = seed_plan(parent,base,config)
    w.fresh(SHARD/COHORT_NAME,origin_index())
    for key in parent["dirs"]:
        path = SHARD/key
        path.mkdir(exist_ok=True)
        checked(path,True)
    for key in plan:
        path = SHARD/key
        data = w.unpack(parent["files"][key])
        if key in base:
            # Preserve the four just-installed public defaults outside the active tree.
            need(sha(observe(path))==base[key],"default-changed")
            path.rename(w.ROOT/("stock-"+path.name))
        w.fresh(path,data)
    same(SHARD,parent)


def target(cut):
    """Keep the original transitions verifiable as the active world advances."""
    previous = onward.candidate_image.REVIEW.tree
    latest = onward.candidate_image.SPEECH.tree
    if cut["origin"] == "lw431":
        need(cut["source"] == previous and cut["number"] == 31,"unconfirmed-origin")
        return latest
    if cut["number"] == 32:
        need(cut["origin"]=="lw437" and cut["source"]==latest, "unexpected-handoff")
        return onward.LOCAL_TREE
    recovery = onward.candidate_image.RECOVERY.tree
    roster = onward.candidate_image.ROSTER.tree
    if cut["number"] == 33:
        need(cut["origin"]=="lw442" and cut["source"]==onward.LOCAL_TREE,"unexpected-recovery-origin")
        return recovery
    if cut["number"] == 34:
        need(cut["source"]==recovery, "unexpected-world-version")
        return recovery
    if cut["number"] == 35:
        need(cut["origin"]=="lw453" and cut["source"]==recovery, "unexpected-roster-origin")
        return roster
    need(cut["number"]>35 and cut["source"]==roster, "unexpected-world-version")
    return roster


def release(parent,mark,origin,source):
    """Accept one successor of the checked-out pair and only that successor."""
    need(parent==w.current() and source==target(parent) and len(mark)==3,"stale-writer")
    dirs,files = w.scan(SHARD)
    w.lab.space()
    hashes = {}
    for key,stamp in files.items():
        raw = observe(SHARD/key,stamp)
        digest = sha(raw)
        if not w.present(w.blob(digest)):
            w.put(raw)
        hashes[key] = digest
    child = dict(origin=origin, number=parent["number"]+1, world=parent["world"], marks=parent["marks"]+[mark],
                 parent=w.name(parent), legacy=parent["legacy"], files=hashes, dirs=dirs, source=source,
                 completed=w.lab.utc())
    w.validate(child)
    check_progress(parent,child)
    need((dirs,files)==w.scan(SHARD) and observe(SHARD/COHORT_NAME)==origin_index(),"changed-during-publication")
    w.publish(child,parent)
    need(child==w.current(full=True),"unconfirmed-index")
    return child


def check_progress(parent,child):
    w.successor(parent,child)
    if child["origin"] == "lw431":
        need(parent["origin"]=="lw431" and child["number"]<=31 and
             child["source"]==parent["source"]==onward.candidate_image.REVIEW.tree,"original-version")
    else:
        need(child["source"]==target(parent),"unexpected-world-version")
    need(child["number"]==parent["number"]+1,"gap")
    before,after = parent["files"],child["files"]
    need(w.subset(before,"Data/Shardfolk")==w.subset(after,"Data/Shardfolk")
         and all(before[x]==after[x] for x in ("Info/settings.xml","Info/colors.set")),"working-settings")
    key = "ShardfolkState/"+parent["marks"][-1][0]
    need(w.subset(before,key)==w.subset(after,key) and before["ShardfolkState/HEAD"]==after["ShardfolkState/PREVIOUS"],
         "previous-pair")
    def slot(files,label):
        prefix = "Backups/Paired/"+label+" ("
        return {k.split("/",3)[-1]:v for k,v in files.items() if k.startswith(prefix)}
    for i in range(5):
        need(slot(before,w.LABELS[i])==slot(after,w.LABELS[i+1]),"wrong-rotation")
    latest = slot(after,w.LABELS[0])
    need(w.subset(before,"Saves")=={k:latest[k] for k in w.subset(before,"Saves")},"prior-flat")


def program_files(stage):
    """Never accept unreviewed code, a linked payload or a second assembly on relaunch."""
    checked(stage,True)
    files = {}
    for path in stage.rglob("*"):
        key = path.relative_to(stage).as_posix()
        if stat.S_ISDIR(path.lstat().st_mode):
            checked(path, True)
            continue
        kind = path.suffix.lower()
        if kind in (".dll",".exe",".config",".cs",".ps1",".bat",".cmd") or (
            key.startswith(("Data/System/","Spawns/","Data/Scripts/"))
        ) or key in (COHORT_NAME,"docs/turn-based-combat/compatibility-register.csv"):
            files[key] = sha(observe(path))
        else:
            checked(path)
    return files


def inventory(stage):
    files = program_files(stage)
    return dict(count=len(files),pin=sha(encode(files)))


def prepare(lab,args,meta,cut,arm):
    import register
    import settings
    need(lab.stage==SHARD and cut==w.current() and w.present(w.ACTIVE),"unbound-stage")
    disabled = {"LW_"+k:"0" for k in ("ORIGINS","LINKS","TWICE","GARDENS","STERILE","SKILL_LOCKS","SECTORS")}
    need(target(cut)==lab.git("rev-parse","HEAD:Data"),"unapproved-transition")
    initial = set(meta)
    lab.native_control = False
    if not directory_present(SHARD):
        need(not w.present(ENTRY) and cut["origin"]=="lw431" and cut["number"]==31,"missing-primary")
        SHARD.mkdir()
        env = lab.prepare(meta,args)
        need(meta["registryProof"]["inputs"]==onward.REGISTRY,"changed-scripts")
        first(cut,arm["admission"])
        saved = {k:v for k,v in meta.items() if k not in initial and k not in ("head","source")}
        config = dict(world=cut["world"],program=inventory(SHARD),meta=saved,installed=lab.utc())
        w.fresh(ENTRY,encode(config))
        need(json.loads(observe(ENTRY))==json.loads(encode(config)),"installation")
    else:
        # Reuse the native directories in place, including all rotating slots. No copied defaults.
        stored = json.loads(observe(ENTRY))
        need(stored["world"]==cut["world"] and stored["program"]==inventory(SHARD),"installation-changed")
        need(not directory_present(SHARD/"_lw"),"prior-boot-incomplete")
        same(SHARD,cut)
        previous = stored["meta"]
        need(not previous.keys() & meta.keys(),"overlapping-launch-input")
        meta.update(previous)
        meta.update(head=lab.git("rev-parse","HEAD"),source=lab.git("rev-parse","HEAD"))
        env = lab.environment(SHARD)
        env.update(LW_ROOT=str(SHARD),LW_PORT=str(lab.port),LW_MASK=str(meta["hostProfile"]["mask"]),
                   LW_SECONDS=str(args.seconds),POWERSHELL_TELEMETRY_OPTOUT="1",LW_LOCKED="1",LW_WRITER="1")
        env.update(disabled)
        need(meta["settingsDriver"]==lab.sha(Path(settings.__file__)),"settings-reader")
    need(lab.git("rev-parse","HEAD:Data")==meta["dataTree"]==target(cut) and meta["exe"]==onward.candidate_image.SHA and
         register.proof(lab)["inputs"]==onward.registry(meta["dataTree"])==meta["registryProof"]["inputs"] and
         meta["testPolicy"]==lab.TEST_POLICY and meta["port"]==lab.port and env["LW_LOCKED"]=="1" and
         env["LW_WRITER"]=="1" and meta["hostProfile"]["logical"]==meta["logical"] and
         meta["hostProfile"]["cores"]==json.loads(json.dumps(lab.topology())), "install-pins")
    need(not directory_present(SHARD/("_lw"+str(cut["number"]))),"unreconciled-service")
    need(all(env.get(k)==v for k,v in disabled.items()),"study-options")
    env["LW_PARENT"] = cut["marks"][-1][0]
    meta["installation"] = sha(observe(ENTRY))
    return env
