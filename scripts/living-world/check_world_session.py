"""Offline controls for a forward-only handoff. No game process, world install or save."""
import copy
import gzip
import io
import json
import subprocess
import sys
import zipfile

import world_session as live
import world_store as w
import world_working as work
from world_store import need


def reject(fn,*args):
    try:
        fn(*args)
    except (AssertionError,ValueError,w.Refusal):
        return 1
    raise AssertionError("adverse control passed")


def base():
    raw = subprocess.check_output(["git","archive","--format=zip","HEAD","Data/Shardfolk",
                                   "Info/colors.set","Info/settings.xml"],cwd=w.lab.root)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        return {k:w.sha(z.read(k)) for k in z.namelist() if not k.endswith("/")}


def previous(current):
    file = w.ROOT/current["parent"]
    cut = json.loads(w.observe(file))
    need(w.name(cut)==current["parent"],"parent")
    w.validate(cut)
    return cut


def readings(arm):
    # Reshape a previous closed reader, only to exercise the comparator with the
    # same 400 actors and the two synthetic account groups. No new game credit.
    boot = arm["boots"][1]
    samples = [s.replace("\topened\t","\tstarted\t",1) for s in boot["automatic"]
               if s.startswith(("person\t","roster\t"))]
    samples += [s.replace("\topen\t","\tstarted\t",1) for s in boot["crowd"] if s.startswith("links\t")]
    samples += ["published\tkey\tmanifest\tpin\t5\t1"]
    groups = [s.replace("open\t","started\t",1) for s in boot["growth"]]
    seq,token = arm["cutBills"][-1].split("\t")[1:3]
    cut = {"marks":[[seq.zfill(16)+"-"+token]]}
    return cut,samples,groups


def controls():
    w.secure()
    need(len(work.origin_index())==5064,"cohort-size")
    current = w.current(full=True)
    prior = previous(current)
    work.check_progress(prior,current)
    raw = gzip.decompress(w.observe(w.lab.root/"docs/living-world/evidence/lw430.json.gz"))
    need(w.sha(raw)=="b2fef5f9c95227de8b541a4102a687ef614d62e0df609aade315e6f630b34f42","archive")
    arm = json.loads(raw)
    from candidate_image import REVIEW,SPEECH
    test = copy.deepcopy(current)
    test.update(origin="lw431",number=31,source=REVIEW.tree)
    stock = base()
    config = arm["admission"]
    plan = work.seed_plan(test,stock,config)
    need(len(plan)==len(test["files"])-7,"first-plan")
    cases = reject(work.seed_plan,dict(test,number=30),stock,config)
    cases += reject(work.seed_plan,dict(test,origin="other"),stock,config)
    cases += reject(work.seed_plan,test,dict(stock,unknown="x"),config)
    follow = dict(test,origin="lw437",number=32,source=SPEECH.tree)
    need(work.target(test)==work.target(follow)==SPEECH.tree,"approved-programs")
    for wrong in [dict(test,source=SPEECH.tree),dict(test,number=30),dict(test,origin="other"),
                  dict(follow,source=REVIEW.tree),dict(follow,origin="lw431"),dict(follow,number=31)]:
        cases += reject(work.target,wrong)
    for key in stock:
        cases += reject(work.seed_plan,test,stock|{key:"0"*64},config)
    for key in config:
        cases += reject(work.seed_plan,test,stock,config|{key:config[key][::-1]})

    cases += reject(work.check_progress,current,prior)
    for key in ("Info/settings.xml","Info/colors.set","Data/Shardfolk/Places.cfg",
                "ShardfolkState/PREVIOUS","ShardfolkState/"+prior["marks"][-1][0]+"/profiles.xml"):
        bad = copy.deepcopy(current)
        bad["files"][key] = "0"*64
        cases += reject(work.check_progress,prior,bad)
    for label in w.LABELS:
        bad = copy.deepcopy(current)
        key = next(k for k in current["files"] if k.startswith("Backups/Paired/"+label+" (")
                   and k.endswith("/Items/Items.bin") and "ShardfolkState" not in k)
        bad["files"][key] = "0"*64
        cases += reject(work.check_progress,prior,bad)
    rows = live.ledger(current)
    reading = live.bills(current,rows)
    for wrong in (rows[1:],rows[::-1],rows+rows[:1],live.ledger(prior)):
        cases += reject(live.bills,current,wrong)

    cut,samples,groups = readings(arm)
    witness = live.identities(cut,arm,samples,groups)
    i = next(i for i,r in enumerate(samples) if r.startswith("person\tend\t"))
    for col in range(2,15):
        forged = samples.copy()
        fields = samples[i].split("\t")
        fields[col] = "1" if fields[col]!="1" else "2"
        forged[i] = "\t".join(fields)
        cases += reject(live.identities,cut,arm,forged,groups)
    for alt in ([],groups[:-1],groups[::-1][:1]*2,[groups[0],groups[1]+"1"]):
        cases += reject(live.identities,cut,arm,samples,alt)
    for alt in (samples[:-1],samples[1:],samples+samples[:1],
                [r.replace("\t872\t","\t871\t") if r.startswith("links") else r for r in samples]):
        cases += reject(live.identities,cut,arm,alt,groups)
    print("Checked the rotating pair",prior["number"],current["number"],"records",reading["rows"],
          "first plan",len(plan),"synthetic reader comparison",witness["people"],"rejected",cases)


if __name__=="__main__":
    if not __debug__ or sys.argv[1:]!=["--controls"]:
        raise SystemExit("Use --controls.")
    controls()
