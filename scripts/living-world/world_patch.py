"""Install reviewed program files around the existing G32 world. No save or backup paths."""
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


def changes(prior, target):
    need(set(prior)==set(target) and {p for p in prior if prior[p]!=target[p]}==PATHS,"release-file-set")
    return {p:[prior[p],target[p]] for p in sorted(PATHS)}


def replace(path, expected, data):
    temp = path.parent/("prepared-"+uuid.uuid4().hex)
    w.fresh(temp,data)
    need(sha(observe(path))==expected and observe(temp)==data, "program-input-changed")
    os.replace(temp,path)
    need(observe(path)==data,"installed-bytes")


def install(lab,args,cut,other):
    need(cut==w.current() and w.describe(cut)["checkpoint"]==G32 and
         work.target(cut)==onward.LOCAL_TREE and lab.git("rev-parse","HEAD:Data")==onward.LOCAL_TREE,
         "program-transition")
    need(not work.directory_present(work.SHARD/"_lw") and not work.directory_present(work.SHARD/"_lw32"),
         "active-visit")
    old = observe(work.ENTRY)
    stored = json.loads(old)
    before = work.program_files(work.SHARD)
    need(stored["world"]==cut["world"] and stored["program"]==dict(count=len(before),pin=sha(encode(before))),
         "modified-program")
    work.same(work.SHARD,cut)
    # A failure after a completed install but before startup must never replace the world.
    if stored["meta"]["dataTree"]==onward.LOCAL_TREE:
        need(stored["program"]["pin"]==APPROVED and sha(observe(RETAIN/"installed.json"))==INSTALLED,
             "upgrade-record")
        return json.loads(observe(RETAIN/"changes.json"))
    need(sha(old)==INSTALLED and stored["meta"]["registryProof"]["inputs"]==onward.REGISTRY,
         "unexpected-installation")
    original = lab.stage
    try:
        with tempfile.TemporaryDirectory(dir=original) as tmp:
            lab.stage = Path(tmp)
            meta = dict(args=vars(args),helperPins=lab.pins,runner=lab.sha(Path(lab.__file__)),
                        start=lab.utc(),boots=[],success=False)
            initial = set(meta)
            lab.prepare(meta,args)
            need(meta["registryProof"]["inputs"]==onward.LOCAL_REGISTRY and
                 meta["exe"]==stored["meta"]["exe"]==onward.candidate_image.SHA and
                 not work.directory_present(lab.stage/"Saves"),"prepared-program")
            need(other+lab.usage([lab.stage,work.SHARD])+600*lab.MiB < 6*lab.GiB,"program-space")
            after = work.program_files(lab.stage)
            after[work.COHORT_NAME] = onward.COHORT
            change = changes(before,after)
            need(sha(encode(after))==APPROVED,"approval")
            saved = {k:v for k,v in meta.items() if k not in initial and k not in ("head","source")}
            config = dict(world=cut["world"],program=dict(count=len(after),pin=APPROVED),meta=saved,
                          installed=lab.utc())
            payloads = {k:observe(lab.stage/k) for k in change}
            need(all(sha(payloads[k])==v[1] for k,v in change.items()),"upgrade-bytes")
    finally:
        lab.stage = original
    lab.available(lab.port)
    lab.space()
    need(not work.directory_present(RETAIN) and cut==w.current(),"prior-upgrade")
    RETAIN.mkdir()
    w.checked(RETAIN,True)
    w.fresh(RETAIN/"installed.json",old)
    w.fresh(RETAIN/"changes.json",encode(change))
    for key,pair in change.items():
        file = RETAIN/key
        file.parent.mkdir(parents=True,exist_ok=True)
        w.fresh(file,observe(work.SHARD/key))
        need(sha(observe(file))==pair[0],"retain-source")
    # Any incomplete application leaves an inventory mismatch and all prior bytes intact.
    for key,pair in change.items():
        replace(work.SHARD/key,pair[0],payloads[key])
    need(work.inventory(work.SHARD)==config["program"],"upgrade-census")
    work.same(work.SHARD,cut)
    replace(work.ENTRY,INSTALLED,encode(config))
    return change
