"""Install reviewed program files around the existing world. No save or backup paths."""
import json
import os
from pathlib import Path
import tempfile
import uuid

import onward
import world_store as w
import world_working as work
from world_store import need, sha, observe, encode

G32 = "063a18e347c433a98fb3d9d242b1d7858f33107e053b813e50a27a826218de82"
INSTALLED = "db824363c9a6ab4fdee05b400aac51423e0cea1150b08894c2b7c69c4f77af88"
APPROVED = "dbbb6e44f3b7c6e80a22ac1995bc76da99eb157d590fee2f38939691456bee13"
PATHS = onward.CHANGES | {"Data/Scripts/LWOnward.cs", "docs/turn-based-combat/compatibility-register.csv"}
RETAIN = w.ROOT/"Program-before-G33"


G33 = "8a77a88ed7d7fb11702197a5c5955c7e01bef527f9598bd6ae4819f3c2a3e14d"
BEFORE_RECOVERY = "a0937169972ee5c8cb05ad61264c236d7273b69bc6f423b874282b6799ab80cc"
AFTER_RECOVERY = "728a851edc2a26441bd9c8e195dfcc860ab6dfce4c02814d8f1d3b65b4a9df03"

G35 = "da9a5ee34baeeb72cb822dc9483c906c6c4aa036df4a5c1e741f39f2b32c086f"
BEFORE_ROSTER = "55fbd56145675dfc3b5fe41447c68f319d199fb9656d0cb40f2bf07de0f30f55"
AFTER_ROSTER = "4f31fb6530b238be77d2d38a1e993beecee10d3f4a87534d58f5b6e6338523bb"
ROSTER_PATHS = onward.candidate_image.ROSTER_PATHS | {"docs/turn-based-combat/compatibility-register.csv"}


def recovery_paths(lab):
    return onward.recovery_scripts(lab) | {"Data/Scripts/LWOnward.cs",
                                           "docs/turn-based-combat/compatibility-register.csv"}


def changes(prior, target, paths=PATHS):
    need(set(prior)==set(target) and {p for p in prior if prior[p]!=target[p]}==paths,"release-file-set")
    return {p:[prior[p],target[p]] for p in sorted(paths)}


def replace(path, expected, data):
    temp = path.parent/("prepared-"+uuid.uuid4().hex)
    w.fresh(temp,data)
    need(sha(observe(path))==expected and observe(temp)==data, "program-input-changed")
    os.replace(temp,path)
    need(observe(path)==data,"installed-bytes")


def install(lab,args,cut,other):
    if cut["number"]==35:
        checkpoint,installed,approved = G35,BEFORE_ROSTER,AFTER_ROSTER
        paths,retain = ROSTER_PATHS,w.ROOT/"Program-before-G36"
        tree = onward.candidate_image.ROSTER.tree
    elif cut["number"]==33:
        checkpoint,installed,approved = G33,BEFORE_RECOVERY,AFTER_RECOVERY
        paths,retain = recovery_paths(lab),w.ROOT/"Program-before-G34"
        tree = onward.candidate_image.RECOVERY.tree
    else:
        checkpoint,installed,approved = G32,INSTALLED,APPROVED
        paths,retain,tree = PATHS,RETAIN,onward.LOCAL_TREE
    need(cut==w.current() and w.describe(cut)["checkpoint"]==checkpoint and
         work.target(cut)==tree and lab.git("rev-parse","HEAD:Data")==tree,
         "program-transition")
    need(not work.directory_present(work.SHARD/"_lw") and not work.directory_present(work.SHARD/("_lw"+str(cut["number"]))),
         "active-visit")
    old = observe(work.ENTRY)
    stored = json.loads(old)
    before = work.program_files(work.SHARD)
    need(stored["world"]==cut["world"] and stored["program"]==dict(count=len(before),pin=sha(encode(before))),
         "modified-program")
    work.same(work.SHARD,cut)
    # A failure after a completed install but before startup must never replace the world.
    if stored["meta"]["dataTree"]==tree:
        need(stored["program"]["pin"]==approved and sha(observe(retain/"installed.json"))==installed,
             "upgrade-record")
        saved = json.loads(observe(retain/"changes.json"))
        need(set(saved)==paths and all(saved[key]==[sha(observe(retain/key)),before[key]] for key in paths),
             "upgrade-retained-bytes")
        return saved
    need(sha(old)==installed and stored["meta"]["registryProof"]["inputs"]==onward.registry(cut["source"]),
         "unexpected-installation")
    original = lab.stage
    try:
        with tempfile.TemporaryDirectory(dir=original) as tmp:
            lab.stage = Path(tmp)
            meta = dict(args=vars(args),helperPins=lab.pins,runner=lab.sha(Path(lab.__file__)),
                        start=lab.utc(),boots=[],success=False)
            initial = set(meta)
            lab.prepare(meta,args)
            need(meta["registryProof"]["inputs"]==onward.registry(tree) and
                 meta["exe"]==stored["meta"]["exe"]==onward.candidate_image.SHA and
                 not work.directory_present(lab.stage/"Saves"),"prepared-program")
            need(other+lab.usage([lab.stage,work.SHARD])+600*lab.MiB < 6*lab.GiB,"program-space")
            after = work.program_files(lab.stage)
            after[work.COHORT_NAME] = onward.COHORT
            change = changes(before,after,paths)
            need(sha(encode(after))==approved,"approval")
            saved = {k:v for k,v in meta.items() if k not in initial and k not in ("head","source")}
            config = dict(world=cut["world"],program=dict(count=len(after),pin=approved),meta=saved,
                          installed=lab.utc())
            payloads = {k:observe(lab.stage/k) for k in change}
            need(all(sha(payloads[k])==v[1] for k,v in change.items()),"upgrade-bytes")
    finally:
        lab.stage = original
    lab.available(lab.port)
    lab.space()
    need(not work.directory_present(retain) and cut==w.current(),"prior-upgrade")
    retain.mkdir()
    w.checked(retain,True)
    w.fresh(retain/"installed.json",old)
    w.fresh(retain/"changes.json",encode(change))
    for key,pair in change.items():
        file = retain/key
        file.parent.mkdir(parents=True,exist_ok=True)
        w.fresh(file,observe(work.SHARD/key))
        need(sha(observe(file))==pair[0],"retain-source")
    # Any incomplete application leaves an inventory mismatch and all prior bytes intact.
    for key,pair in change.items():
        replace(work.SHARD/key,pair[0],payloads[key])
    need(work.inventory(work.SHARD)==config["program"],"upgrade-census")
    work.same(work.SHARD,cut)
    replace(work.ENTRY,installed,encode(config))
    return change
