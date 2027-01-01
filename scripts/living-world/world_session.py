"""Reconcile one in-place LivingWorld session with the latest native generation at both ends."""
from collections import Counter
import gzip
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import check_save_town as town
import onward
import world_patch
import save_bills
import world_store as w
import world_working as work
from world_store import need, observe, sha, encode

INITIAL = "9324ad6bb69ae07d6402faec6a7fcb6aefe5a1fc371711954d58c288ebb99dfd"


def command(label):
    return [label, "--probe","Onward","--world","continuing","--slots","--seconds","180","--cpu","six","--arch","x64"]


def closed():
    file = w.lab.root/"docs/living-world/evidence/lw431.json.gz"
    raw = gzip.decompress(observe(file))
    need(sha(raw)==INITIAL,"unsettled-origin")
    return json.loads(raw)


def ledger(cut):
    # Project the same fields as the G31 XML reader. Do not export the XML or account data.
    key = cut["marks"][-1][0]
    raw = w.unpack(cut["files"]["ShardfolkState/"+key+"/profiles.xml"])
    need(len(raw)<=64*w.lab.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw, "profile-format")
    state = ET.fromstring(raw.decode("utf-8-sig"))
    need(state.findtext("Sequence")==str(cut["number"]) and state.findtext("WorldKey")==cut["world"]
         and key[17:]==state.findtext("Generation"),"ledger-generation")
    actors = state.find("People")
    rows = []
    count = 0
    for actor in actors:
        serial = actor.findtext("Serial")
        tx = actor.find("Transactions")
        rows.append("\t".join(("balance",serial,actor.findtext("Id"),actor.findtext("Incarnation"),str(len(tx)))))
        rows.extend(save_bills.bill(serial,r) for r in tx)
        count += len(tx)
    book = state.find("Ledger")
    rows.extend(save_bills.bill("0",r) for r in book)
    rows.append("\t".join(("ledger",str(cut["number"]),key[17:],state.findtext("SavedUtc"),str(len(actors)),
                           str(count),str(len(book)))))
    return rows


def bills(cut,lines):
    need(lines==ledger(cut),"receipt-divergence")
    summary = Counter()
    for row in lines:
        parts = row.split("\t")
        if parts[0]=="bill" and parts[1]!="0":
            summary[parts[2]] += 1
    return dict(rows=len(lines),pin=sha(encode(lines)),totals=dict(summary))


def rows(folder,key):
    raw = observe(folder/(key+".tsv"))
    need(0 < len(raw) <= 16*w.lab.MiB and raw.endswith(b"\n"),"evidence-size")
    lines = raw.decode("utf-8-sig").splitlines()
    need(all(re.fullmatch(r"[\tA-Za-z0-9-]{3,480}",line) for line in lines),"evidence-format")
    return lines


def actor_pin(fixed):
    return sha(encode(sorted(fixed.items())))


def find(log,name):
    lines = [line.split("\t")[1:] for line in log if line.startswith(name+"\t")]
    need(len(lines)==1,"one-witness")
    return lines[0]

def origin(arm):
    first = arm["boots"][0]
    fixed = town.people(first,"last",400)
    links = find(first["crowd"],"links\tsnapshot")[1:]
    growth = find(first["growth"],"snapshot")
    # Use the actual snapshot and cold graph. One fallen original-world double
    # retired before the end of lw431. lw430 remains the earlier intact comparator.
    baseline = {"lw430":872, "lw431":871}[arm["args"]["label"]]
    cold = arm["boots"][1]
    need(links[:4]==[str(baseline+633),"0","0",str(baseline)] and links[5]=="633" and growth[0]=="633"
         and all(find(cold["crowd"],"links\t"+k)[1:]==links for k in ("open","end")),"cohorts")
    return dict(roster=actor_pin(fixed),doubles=links,synthetic=growth)


def identities(parent,arm,log,groups):
    ref = origin(arm)
    expected = parent["marks"][-1][0]
    need(len(log)==805 and len(groups)==2,"missing-cuts")
    for cut in ("started","end"):
        fixed = town.people({"automatic":log},cut,400)
        need(find(log,"roster\t"+cut)[1:]==["400",expected] and actor_pin(fixed)==ref["roster"],
             "changed-actor-or-grant")
        need(find(log,"links\t"+cut)[1:]==ref["doubles"] and find(groups,cut)==ref["synthetic"],"changed-link")
    need(len(find(log,"published"))==5,"save-witness")
    return dict(people=400,original=int(ref["doubles"][3]),added=633,roster=ref["roster"],
                doubles=sha(encode(ref["doubles"])),synthetic=sha(encode(ref["synthetic"])))

def reserve(lab,other):
    lab.space()
    used = lab.usage([work.SHARD])
    # The working copy gains the next native image and the next archive before
    # retirement. Size the reserve against the actual progress already present.
    image = max(144*lab.MiB,lab.usage([work.SHARD/"Saves"])*11//10)
    need(other+used+2*image+600*lab.MiB < 6*lab.GiB, "rotation-space")
    return [other,used,image]


def accept(lab,meta,cut,arm):
    event, = meta["boots"]
    n = cut["number"]
    need(event["configuration"]["matched"]==91 and all(
         value==dict(local=True,console=False,automaticAccounts=False,testCenter=False,autoSave=True,
                     intervalSeconds=600,logoutSave=False)
         for value in event["configuration"]["effective"].values()),"server-settings")
    need(not event.get("forced") and event["index"]==n and event["audited"]>0 and event["save"]
         and event["exit"]==0xffffffff and event["forceCompile"] and event["locked"]==2123
         and event["exe"]==meta["exe"]==onward.candidate_image.SHA and event["arch"]=="x64"
         and event["strategies"]==["parallel"],"visit")
    samples = event["rows"]
    need(samples[0]["kind"]=="started" and samples[-1]["kind"]=="saved" and
         all(s["bodies"]==s["residents"]==400 and s["accounts"]==2123 and s["clients"]==0 and
             s["healthy"]=="True" and s["word"]==8 and s["saves"]==int(s is samples[-1]) for s in samples),
         "census")
    need(event["pair"]["sequence"]==n+1 and lab.verify_pair(True)["manifest"].lower()==cut["marks"][-1][1],
         "new-pair")
    folder = lab.safe(work.SHARD/("_lw"+str(n)))
    log = rows(folder,"onward")
    mark = find(log,"published")
    need(len(mark)==5 and mark[-2:]==["5","1"] and mark[1]==event["pair"]["manifest"],"rotation-witness")
    meta["identities"] = identities(cut,arm,log,rows(folder,"growth"))
    meta["openingBills"] = bills(cut,rows(folder,"opening"))
    child = work.release(cut,[mark[0],mark[1].lower(),mark[2].lower()],meta["args"]["label"],meta["dataTree"])
    meta["checkpoint"] = w.describe(child)
    meta["closingBills"] = bills(child,rows(folder,"closing"))
    meta["rotation"] = [int(i) for i in mark[-2:]]
    # Keep this aggregate readout separate from the checks deciding whether to promote the new world.
    data = rows(folder,"locality")
    need(len(data)<=512 and all(re.fullmatch(r"[0-9]{1,9}(?:\t[0-9]{1,9}){23}",x) for x in data),"locality-format")
    meta["locality"] = [list(map(int,x.split("\t"))) for x in data]
    lab.space()
    work.same(work.SHARD,child)
    # The persisted pair is independent of the timing observations.
    meta["turns"] = rows(folder,"turns")
    meta["forms"] = rows(folder,"forms")
    meta["remains"] = rows(folder,"remains")
    return child


def run(lab,args):
    """One ordinary forward session. A failed launch leaves the working tree intact."""
    import check_lab_listener
    need(__debug__ and re.fullmatch(r"lw[0-9]{3,5}",args.label) and sys.argv[1:]==command(args.label)
         and lab.git("rev-parse","HEAD:Data")==onward.candidate_image.ROSTER.tree and
         not lab.git("status","--porcelain"),"onward-arguments")
    lab.preflight()
    result = lab.scratch/(args.label+".json")
    history = lab.root/"docs/living-world/evidence"/(args.label+".json.gz")
    need(not any(w.present(p) for p in (result,result.with_suffix(".json.gz"),history)),"used-label")
    with w.exclusive(),lab.exclusive(full=True) as other:
        need(not w.present(result),"used-label")
        cut = w.current(full=True)
        need(cut is not None and cut["number"]>=35 and work.target(cut)==onward.candidate_image.ROSTER.tree,
             "no-completed-origin")
        arm = closed()
        need(work.directory_present(work.SHARD),"missing-world")
        meta = dict(args=vars(args),helperPins=lab.pins,runner=lab.sha(Path(lab.__file__)),start=lab.utc(),
                    boots=[],success=False,otherMiB=round(other/lab.MiB,1))
        meta["prior"] = w.describe(cut)
        drivers = ("world_session.py","world_store.py","world_working.py","world_patch.py","onward.py","check_world_store.py","candidate_image.py")
        meta["continuation"] = {k:lab.sha(lab.here/k) for k in drivers}
        original = lab.stage
        try:
            meta["listenerPreflight"] = check_lab_listener.check(lab)
            if cut["number"]==35:
                meta["upgrade"] = world_patch.install(lab,args,cut,other)
            lab.stage = work.SHARD
            env = work.prepare(lab,args,meta,cut,arm)
            need(meta["candidate"]==onward.candidate_image.ROSTER.archive and
                 json.loads(observe(work.ENTRY))["program"]["pin"]==world_patch.AFTER_ROSTER, "installed-roster")
            meta["capacity"] = reserve(lab,other)
            print("Opening the continuing world at generation",cut["number"],flush=True)
            lab.launch(meta,args,env,cut["number"],True)
            lab.available(lab.port)
            child = accept(lab,meta,cut,arm)
            print("Confirmed the next native pair and six backup slots",w.describe(child),flush=True)
            meta["success"] = True
        except Exception as error:
            meta["failure"] = type(error).__name__
            if isinstance(error,w.Refusal) and re.fullmatch(r"[a-zA-Z0-9-]{1,64}",str(error)):
                meta["stop"] = str(error)
            raise
        finally:
            # The outer disposable context owns only the empty helper directory.
            # Never retire the continuing world, including when verification fails.
            lab.stage = original
            meta["end"] = lab.utc()
            w.fresh(result,encode(meta))
    lab.available(lab.port)
    need(not original.exists() and work.directory_present(work.SHARD),"handoff")
