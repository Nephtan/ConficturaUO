"""Offline controls for a forward-only handoff. No game process, world install or save."""
import copy
import gzip
import io
import json
import re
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


COLUMNS = ("turn", "local", "light", "localLight", "fixed", "fixedLight",
           "moved", "visited", "rest", "study", "drill")


def locality(rows, onward=False):
    """At G31 fixed was hypothetical. Starting with G32 it counts actual restored-site choices."""
    need(type(rows)==list and 1<=len(rows)<=512,"missing-locality")
    result = {}
    last = -1
    for row in rows:
        need(type(row)==list and len(row)==24 and all(type(x)==int and 0<=x<=999999999 for x in row),
             "locality-row")
        key,n = row[:2]
        need(last < key < 512 and n>0,"locality-bucket")
        last = key
        mask = key & 255
        need((mask==0 or mask&1) and (mask&8 or mask<8),"invalid-location")
        totals = row[2::2]
        people = row[3::2]
        need(all((a==b==0 or 1<=b<=min(n,a)) for a,b in zip(totals,people)),"distinct")
        for values in (totals,people):
            grants,local,day,both,fixed,lit,moves,visits,rest,study,drill = values
            need(max(local,day,fixed)<=grants and both<=min(day,local) and lit<=min(day,fixed)
                 and max(moves,visits)<=both and max(rest,study,drill)<=grants,"subset")
        need(sum(totals[6:])==totals[0] and sum(totals[6:8])<=totals[3] and
             max(people[6:])<=people[0]<=sum(people[6:]) and
             totals[3]>=max(0,totals[1]+totals[2]-totals[0]) and
             (onward or (totals[1]+totals[4]<=totals[0] and totals[3]+totals[5]<=totals[2] and
             totals[1]-totals[3]+totals[4]-totals[5]<=totals[0]-totals[2])),"partition")
        if onward:
            need(all(v[4]<=v[1] and v[5]<=v[3] for v in (totals,people)) and
                 totals[4]-totals[5]<=totals[1]-totals[3], "saved-site-action")
        group = result.setdefault("extra" if key&256 else "baseline",
                                  dict(loaded=0, ready=0, sameFacet=0, distant=0, across=0, heightOnly=0,
                                       sameRegion=0, safeSpot=0, originalPublic=0, withoutHome=0))
        group["loaded"] += n
        if mask&1:
            group["ready"] += n
        if mask&8:
            group["sameFacet"] += n
        if mask&48:
            group["distant"] += n
            group["across" if mask&16 else "heightOnly"] += n
            if mask&64:
                group["sameRegion"] += n
                if mask&4:
                    group["safeSpot"] += n
                    if mask&128:
                        group["originalPublic"] += n
                        if mask&2:
                            group["withoutHome"] += n
        if totals[4]:
            same_area = 1|4|8|64|128  # eligible, public here and at logout, same map and region
            need(mask&same_area==same_area and mask&48,"ineligible-shadow")
        for name,a,b in zip(COLUMNS,totals,people):
            pair = group.setdefault(name,[0,0])
            pair[0] += a
            pair[1] += b
    need({k:v["loaded"] for k,v in result.items()}==dict(baseline=871,extra=633),"cohort")
    return result


def location_controls():
    # A quiet displaced visitor at noon, and a local walk then contact.
    a = [239,871,1,1,0,0,1,1,0,0,1,1,1,1,0,0,0,0,0,0,1,1,0,0]
    b = [463,633,2,1,2,1,2,1,2,1,0,0,0,0,1,1,1,1,0,0,0,0,0,0]
    result = locality([a,b])
    assert result["baseline"]["fixedLight"]==[1,1] and result["extra"]["moved"]==[1,1]
    idle = locality([[0,871]+[0]*22,[256,633]+[0]*22])
    assert idle["baseline"]["turn"]==[0,0]
    cases = sum(reject(locality,rows) for rows in ([],[a],[a,a,b],[a,b[:-1]],[b,a]))
    for i,x in ((0,207),(0,233),(0,111),(0,3),(1,872),(2,0),(3,2),(4,1),(6,0),(8,1),
                (10,0),(11,0),(12,2),(14,1),(20,2),(21,-1)):
        changed = a[:]
        changed[i] = x
        cases += reject(locality,[changed,b])
    print("Location controls",cases,"rejected")


def turn_costs(records):
    rows = [list(map(int,line.split("\t"))) for line in records]
    hz,n,items = rows[0]
    stamps = rows[1:]
    need(hz>0 and n==len(stamps) and 0<n<=2048 and items>0 and
         all(len(row)==8 and row[0]>0 and sorted(row)==row for row in stamps) and
         all(a[-1]<=b[0] for a,b in zip(stamps,stamps[1:])), "phase-clocks")
    def read(first,last):
        ms = sorted((row[last]-row[first])*1000/hz for row in stamps)
        return [round(x,4) for x in (ms[(n-1)//2],ms[(95*n-1)//100],ms[-1],sum(ms))]
    phases = ("upkeep","travel","returns","decide","deferred","walk","survey")
    result = {key:read(i,i+1) for i,key in enumerate(phases)}
    result.update(total=read(0,7), count=n, itemsAtInitialize=items)
    return result


def remains(rows):
    need(len(rows)==3, "remains-count")
    for line,cut in zip(rows,("started","end","saved")):
        p = line.split("\t")
        need(len(p)==11 and p[0]==cut and re.fullmatch("[0-9A-F]{64}",p[-1])
             and all(re.fullmatch("[0-9]{1,9}",x) for x in p[1:-1]),"remains-format")
        claims,empty,bones,items,released,residents,doubles,other,current = map(int,p[1:-1])
        need(empty<=claims and bones<=claims and current<=residents+doubles+other and
             (not items or empty<claims),"remains-tally")
    return rows


def verify_visit(label,digest):
    need(re.fullmatch(r"lw[0-9]{3,5}",label) and re.fullmatch("[0-9a-f]{64}",digest),"visit-key")
    raw = gzip.decompress(w.observe(w.lab.root/"docs/living-world/evidence"/(label+".json.gz")))
    need(w.sha(raw)==digest,"evidence")
    data = json.loads(raw)
    need(data["success"] and data["args"]["label"]==label and data["args"]["probe"]=="Onward" and
         data["rotation"]==[5,1] and data["exe"]==live.onward.candidate_image.SHA and
         data["registryProof"]["inputs"]==live.onward.registry(data["dataTree"]),"origin")

    with w.exclusive():
        latest = w.current()
        w.lineage(latest)
        n = data["prior"]["generation"]
        checked = []
        for key,field in (("prior","openingBills"),("checkpoint","closingBills")):
            name = "cut-%016d-%s.json"%(n+len(checked),data[key]["checkpoint"])
            need(re.fullmatch(r"cut-\d{16}-[a-f0-9]{64}\.json",name),"cut-key")
            cut = json.loads(w.observe(w.ROOT/name))
            need(w.name(cut)==name and w.describe(cut)==data[key],"saved-cut")
            w.verify_all(cut)
            need(live.bills(cut,live.ledger(cut))==data[field],"ledger")
            checked.append(cut)
        parent,child = checked
        work.check_progress(parent,child)
        need(child["origin"]==label and data["dataTree"]==child["source"] and
             child["number"]<=latest["number"],"world")
        folder = work.SHARD/("_lw"+str(n))
        need(live.identities(parent,live.closed(),live.rows(folder,"onward"),live.rows(folder,"growth"))==
             data["identities"],"identity-check")
        for field,cut in (("opening",parent),("closing",child)):
            live.bills(cut,live.rows(folder,field))
        need([list(map(int,x.split("\t"))) for x in live.rows(folder,"locality")]==data["locality"],"site-record")
        need(live.rows(folder,"turns")==data["turns"],"turn-record")
        print("Turn elapsed ms, p50, p95, max and total", json.dumps(turn_costs(data["turns"])))
        print(n,"through",child["number"],"checked",len(child["files"]),"files, ledger and cohorts")
        if n>=32:
            need(live.rows(folder,"forms")==data["forms"],"form-tally")
            print("Retained links and race counts",data["forms"])
        if n>=33:
            need(live.rows(folder,"remains")==remains(data["remains"]),"claim-tally")
            if n==33:
                import world_patch
                need(data["prior"]["checkpoint"]==world_patch.G33 and
                     set(data["upgrade"])==world_patch.recovery_paths(w.lab),"upgrade-inputs")
            if n==35:
                import world_patch
                retained = w.ROOT/"Program-before-G36"
                need(data["prior"]["checkpoint"]==world_patch.G35 and
                     data["candidate"]==live.onward.candidate_image.ROSTER.archive and
                     w.sha(w.observe(retained/"installed.json"))==world_patch.BEFORE_ROSTER and
                     json.loads(w.observe(retained/"changes.json"))==data["upgrade"] and
                     set(data["upgrade"])==world_patch.ROSTER_PATHS, "roster-inputs")
                for path, pair in data["upgrade"].items():
                    need(len(pair)==2 and pair[0]!=pair[1] and w.sha(w.observe(retained/path))==pair[0],
                         "roster-predecessor")
                if latest["number"]==36:
                    need(work.inventory(work.SHARD)["pin"]==world_patch.AFTER_ROSTER and all(
                         w.sha(w.observe(work.SHARD/k))==v[1] for k,v in data["upgrade"].items()), "roster-installation")
            print("Unclaimed, empty, bones, direct items, resolved, residents, copies, other, current, digest",
                  data["remains"])
    print(json.dumps(locality(data["locality"],n>=32),sort_keys=True))


def upgrade_controls():
    import world_patch
    before = {p:"old" for p in world_patch.PATHS|{"Saves/native","core.dll"}}
    after = {p:("new" if p in world_patch.PATHS else before[p]) for p in before}
    need(len(world_patch.changes(before,after))==7,"upgrade-scope")
    bad = 0
    for key in before:
        altered = dict(after)
        altered[key] = before[key] if key in world_patch.PATHS else "extra"
        bad += reject(world_patch.changes,before,altered)
    paths = world_patch.recovery_paths(w.lab)
    before = {p:"before" for p in paths|{"Saves/native","core.dll"}}
    after = {p:("after" if p in paths else before[p]) for p in before}
    need(len(world_patch.changes(before,after,paths))==46,"recovery-program-scope")
    for key in before:
        altered = dict(after)
        altered[key] = before[key] if key in paths else "extra"
        bad += reject(world_patch.changes,before,altered,paths)
    paths = world_patch.ROSTER_PATHS
    before = {p:"before" for p in paths|{"Saves/native","core.dll",work.COHORT_NAME,"Data/Shardfolk/Population.cfg"}}
    after = {p:("after" if p in paths else before[p]) for p in before}
    need(len(world_patch.changes(before,after,paths))==6,"roster-program-scope")
    for key in before:
        altered = dict(after)
        altered[key] = before[key] if key in paths else "extra"
        bad += reject(world_patch.changes,before,altered,paths)
    lines = [k+"\t2\t1\t1\t4\t0\t0\t1\t0\t1\t"+"F"*64 for k in ("started","end","saved")]
    remains(lines)
    bad += reject(remains, lines[1:])
    bad += reject(remains, lines[::-1])
    bad += reject(remains, [l.replace("1\t4", "3\t4") for l in lines])
    bad += reject(remains, [l.replace("1\tF", "2\tF") for l in lines])
    distant = [221,871]+[1,1]*7+[0,0]*4
    extra = [256,633]+[0]*22
    need(locality([distant,extra],True)["baseline"]["moved"]==[1,1],"local-move")
    bad += reject(locality,[distant,extra])
    bad += reject(locality,[[205]+distant[1:],extra],True)
    print("Program and locality controls",bad,"rejected")


def controls():
    upgrade_controls()
    from lab import shutdown_marks
    tail = b"Exiting...time\tevent=disabled\tgroup=-\tmobile=-\tdetail=server shutdown\r\n[date]: done\r\n"
    good = dict(exiting=1,shutdown=1,done=True)
    assert shutdown_marks(tail) == good
    for bad in (tail[:-4],tail+tail,tail[4:],tail.replace(b"disabled",b"enabled"),tail+b"other"):
        assert shutdown_marks(bad)!=good
    header = "10000\t2\t123"
    turn = "1\t2\t4\t5\t6\t6\t7\t8"
    other = "10\t11\t14\t15\t16\t16\t17\t19"
    record = turn_costs([header,turn,other])
    assert record["travel"]==[0.2,0.3,0.3,0.5] and record["total"]==[0.7,0.9,0.9,1.6]
    for bad in ([turn],[other,turn],[turn,turn],[turn,other.replace("15","20")]):
        reject(turn_costs,[header]+bad)
    location_controls()
    w.secure()
    need(len(work.origin_index())==5064,"cohort-size")
    current = w.current(full=True)
    prior = previous(current)
    work.check_progress(prior,current)
    raw = gzip.decompress(w.observe(w.lab.root/"docs/living-world/evidence/lw430.json.gz"))
    need(w.sha(raw)=="b2fef5f9c95227de8b541a4102a687ef614d62e0df609aade315e6f630b34f42","archive")
    arm = json.loads(raw)
    from candidate_image import REVIEW,SPEECH,RECOVERY,ROSTER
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
    need(work.target(test)==SPEECH.tree and work.target(follow)==live.onward.LOCAL_TREE,"approved-programs")
    legacy = dict(follow,origin="lw442",number=33,source=live.onward.LOCAL_TREE)
    upgraded = dict(legacy,number=34,source=RECOVERY.tree,origin="lw449")
    need(work.target(legacy)==work.target(upgraded)==RECOVERY.tree, "approved-recovery")
    stopped = dict(upgraded,number=35,origin="lw453")
    next_world = dict(stopped,number=36,source=ROSTER.tree,origin="lw467")
    need(work.target(stopped)==work.target(next_world)==ROSTER.tree,"roster-programs")
    for wrong in [dict(stopped,origin="other"),dict(stopped,source=ROSTER.tree),
                  dict(next_world,source=RECOVERY.tree),dict(upgraded,source=ROSTER.tree)]:
        cases += reject(work.target,wrong)
    for wrong in [dict(legacy,origin="other"),dict(legacy,source=RECOVERY.tree),
                  dict(upgraded,source=live.onward.LOCAL_TREE),dict(test,source=SPEECH.tree),dict(test,number=30),dict(test,origin="other"),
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
    actual = live.closed()
    parent,opening,extra = readings(actual)
    onward = live.identities(parent,actual,opening,extra)
    need(witness["original"]==872 and onward["original"]==871 and
         witness["doubles"]!=onward["doubles"],"changed-cohort")
    prior_links = live.find(actual["boots"][0]["crowd"],"links\topen")[1:]
    mixed = ["links\tstarted\t"+"\t".join(prior_links) if r.startswith("links\tstarted\t") else r
             for r in opening]
    cases += reject(live.identities,parent,actual,mixed,extra)
    wrong = dict(actual,boots=[actual["boots"][0],arm["boots"][1]])
    cases += reject(live.origin,wrong)
    print("Checked the rotating pair",prior["number"],current["number"],"records",reading["rows"],
          "first plan",len(plan),"synthetic reader comparison",witness["people"],"rejected",cases)


if __name__=="__main__":
    if __debug__ and sys.argv[1:]==["--controls"]:
        controls()
    elif __debug__ and len(sys.argv)==4 and sys.argv[1]=="--closed":
        verify_visit(*sys.argv[2:])
    else:
        raise SystemExit("Use --controls or --closed LABEL SHA256.")
