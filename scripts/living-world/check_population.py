"""Synthetic stage and publication controls. No World.Load, process acting as a shard, save or socket."""
from copy import deepcopy
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import lab
import mixed_town as mixed
import population_trial as study
import step_publication as publication
import umbra
from check_first_step import Four, build


def cohort(passive=False):
    # Put the first pending claim exactly on the population-five service gate.
    trace = Four()
    trace.position.clear()
    trace.log = trace.log[:1]
    times = {}
    for gate,(count,need) in enumerate(zip(mixed.STAGES,mixed.SAMPLES)):
        for i in range(count):
            if i+1 not in times:
                trace.position[i+1] = (1,20,(i+1)*10,0)
                trace.row("admission",i,mixed.JOBS[i],True)
                times[i+1] = 0
            # At five the existing resident is eligible but gets no action.
            if not (passive and i == 0 and count == 5):
                times[i+1] += 1
        for tick in range(1,need+1+(count==5 and not passive)):
            if count==5 and 4 <= tick <= 7:
                for actor in list(trace.goals):
                    trace.step(actor)
                trace.claim(tick-3)
            if count==5 and tick==8:
                for actor in list(trace.goals):
                    trace.step(actor)
            if count==10 and tick==1:
                for actor in list(trace.goals):
                    trace.close(actor)
            a = len(trace.log)
            terminal = count==25 and tick==need
            trace.poll(end=terminal,waiting=count)
            for i in range(a,len(trace.log)):
                r=trace.log[i].split("\t")
                if r[1] == "state":
                    ident = int(r[2])
                    r[5:8]=[*mixed.CREW[ident-1],str(times[ident])]
                if r[1] == "queues":
                    r[5] = str(count)
                trace.log[i] = "\t".join(r)
            tail = trace.log[-2:]
            del trace.log[-2:]
            for id_,v in times.items():
                idle = passive and id_ == 1 and count == 5
                trace.row("reason",id_,"service",v+int(passive and id_ == 1 and count >= 5),v,1,int(not idle))
            trace.row("reason",0,"stage","end" if terminal else "pulse",1,gate,count,tick,
                      (tick-1)*5000,count,count-int(passive and count==5),True,tick>=need)
            trace.log.extend(tail)
    return trace


def refused(f,*args,**kwargs):
    try:
        f(*args,**kwargs)
    except (RuntimeError,ValueError,IndexError,KeyError,OSError):
        return
    raise AssertionError(f.__name__)


def feed(path,trace):
    folder = path/"_lw"
    folder.mkdir()
    queues = ["\t".join(map(str,q)) for q in trace.q]
    def write(f,lines):
        f.write_text("".join(x+"\n" for x in lines),encoding="utf8")
    write(path/"queues",queues)
    write(path/"rows",trace.log)
    subprocess.run([path/"Check.exe","population"],cwd=path,check=True,timeout=10)
    guard = (folder/"umbra.tsv").read_text().splitlines()
    assert len(guard) == len(queues)+2
    counts = []
    ticks = []
    n = 0
    for row in guard:
        s = row.split("\t")
        if s[2] in ("pulse","end"):
            n = int(s[6])
            ticks.append(500000)
        r = [0]*len(lab.fields)
        r[:6] = [s[2],s[3],24,4,1486,0]
        r[8:12] = [n,n,True,int(s[2]=="saved")]
        r[14:17] = [100,s[5],s[4]]
        r[20] = s[11]
        counts.append("\t".join(map(str,r)))
    write(folder/"locked.tsv",["1486"])
    write(folder/"queues.tsv",queues)
    write(folder/"counts.tsv",counts)
    write(folder/"people.tsv",trace.log)
    write(folder/"slices.tsv",list(map(str,ticks)))
    return folder


def host(folder, trace):
    args,meta = study.enrollment()
    meta["addressLimit"] = 2147483648
    boot = dict(index=1, save=True, locked=1486)
    reader = study.observe(boot,study.SECONDS[1])
    boot["firstStep"] = "M4-67"  # Replay of the pre-change study only.
    assert boot["workshops"] and boot["openingSkills"] and boot["toolTown"]=="Britain"
    skills = ["0\topening-skills\t1\tend\t1\t400\t1800\t400"]
    lab.town_observations(boot,folder,data=skills,ticks=[])
    assert boot["town"]==skills
    refused(lab.town_observations,dict(boot,toolTown=None),folder,data=skills,ticks=[])
    refused(lab.town_observations,dict(boot),folder,data=[skills[0].rsplit("\t",1)[0]],ticks=[])
    published = publication.publication_files(lab,folder)
    pending, = [i for i,m in enumerate(published) if "\tPENDING\t" in m]
    assert pending==sum(mixed.SAMPLES[:3])
    assert "\tRESOLVED\t" in published[pending+1]
    # Commit only the observed prefix. Even when raw rows are ahead, act on each marker once.
    for limit in (pending,pending+1,pending+1,pending+2,len(published)):
        with patch.object(publication, "publication_files",return_value=published[:limit]):
            actual = lab.samples(folder,meta,boot,reader)
            assert len(actual)==limit
            if limit==pending+1:
                assert boot["stepStates"][-1]=="PENDING" and len(boot["queues"])==pending
    umbra.retain(lab,boot,folder)
    reader.collect(lab,folder)
    lab.town_observations(boot,folder)
    boot["writeReturned"] = True   # synthetic, never published
    lab.samples(folder,meta,boot,reader,True)
    assert boot["queues"]==trace.q
    assert [m["metric"] for m in umbra.alarms(boot)]==["reserved"]
    assert umbra.evidence(lab,boot,first_step=True)["surveys"]==len(trace.q)
    assert [b["surveys"] for b in mixed.service(boot,first_step=True)]==[13,13,8,13,7,7,13]
    refused(umbra.evidence,lab,boot)
    refused(mixed.service,boot)
    fresh = dict(boot)
    other = publication.Publications(fresh)
    with patch.object(publication,"publication_files",return_value=published[:pending]):
        lab.samples(folder,meta,fresh,other)
    umbra.retain(lab,fresh,folder)
    other.collect(lab,folder)
    lab.samples(folder,meta,fresh,other,True)
    assert fresh["stepStates"] == boot["stepStates"]
    # Never take an exemption from the reported status alone.
    for key, index, edit in (
        ("publications",pending,lambda r:r.replace("PENDING","NORMAL")),
        ("publications",pending,lambda r:r.replace("\tTrue\t","\tFalse\t")),
        ("publications",pending,lambda r:r.replace("\t4/4\t","\t4/3\t")),
        ("publications",pending+1,lambda r:r.replace("RESOLVED","PENDING")),
        ("guard",pending,lambda r:r.replace("\treserved","\t-")),
        ("guard",pending,lambda r:r.replace("\t0\treserved","\t1\treserved")),
        ("queues",pending-1,lambda r:r[:-1]+[0]),
        ("closedCounts",pending,lambda r:"\t".join("1" if i==23 else x for i,x in enumerate(r.split("\t"))))):
        damaged = deepcopy(boot)
        damaged[key][index]=edit(damaged[key][index])
        assert damaged[key]!=boot[key]
        refused(publication.prefixes,damaged,True)
    for key in ("publications","queues","closedCounts","town","guard"):
        damaged = deepcopy(boot)
        damaged[key].pop()
        refused(publication.prefixes,damaged,True)
    for k in ("guard","publications","closedCounts"):
        damaged=deepcopy(boot)
        damaged[k].pop(pending)
        refused(publication.prefixes,damaged,True)
    refused(lab.pressure,meta,boot,folder)
    refused(lab.pressure,{"args":vars(args),"addressLimit":2147483648,"umbra":{}},dict(boot),folder)
    # A partial final publication must not suppress evidence of the terminal pressure.
    part = folder/"decision-999.part"
    part.write_text("unfinished",encoding="utf8")
    stopped = dict(boot)
    last = publication.Publications(stopped)
    last.collect(lab,folder)
    assert stopped["incomplete"] and stopped["rows"] == boot["rows"] and stopped["publications"] == published
    refused(lab.samples,folder,meta,stopped,last,True)
    print("Five-person gate held then released. Full prefix, batch, reread, 16 damaged records, partial seal and legacy stops checked.")


def passive_host(folder, trace):
    _, meta = study.enrollment()
    meta.update(testPolicy=lab.TEST_POLICY,addressLimit=2147483648)
    boot = dict(index=1, save=True, locked=1486, testPolicy=lab.TEST_POLICY)
    reader = study.observe(boot,study.SECONDS[1])
    published = publication.publication_files(lab,folder)
    ready = sum(mixed.SAMPLES[:3])
    assert all(s.split("\t")[4:7] == ["NORMAL","False","-"] for s in published)
    assert published[ready].split("\t")[7:12] == ["3","3","0","0","1"]
    for limit in (ready,ready+1,ready+1,ready+3,len(published)):
        with patch.object(publication,"publication_files",return_value=published[:limit]):
            assert len(lab.samples(folder,meta,boot,reader)) == limit
    umbra.retain(lab,boot,folder)
    reader.collect(lab,folder)
    lab.town_observations(boot,folder)
    boot["writeReturned"] = True   # simulated final state, no files saved
    lab.samples(folder,meta,boot,reader,True)
    states = mixed.service(boot,first_step=True)
    assert [b["surveys"] for b in states] == mixed.SAMPLES
    assert states[2]["eligibleUnserved"] == 1 and states[2]["served"] == 4
    assert umbra.evidence(lab,boot,first_step=True)["surveys"] == sum(mixed.SAMPLES)
    assert {m["metric"] for m in boot["rawGrowth"]} == {"handles","queue","reserved"}
    assert {m["stride"] for m in boot["rawGrowth"]} == {1,3}
    for key, pos, value in (("guard",12,"1"),("guard",9,"0"),("closedCounts",23,"1"),
                            ("closedCounts",14,str(1792*1024*1024)),("closedCounts",4,"0"),
                            ("publications",7,"2"),("publications",4,"PENDING"),("publications",12,"True")):
        damaged = deepcopy(boot)
        fields = damaged[key][ready].split("\t")
        assert fields[pos] != value
        fields[pos] = value
        damaged[key][ready] = "\t".join(fields)
        refused(publication.prefixes,damaged,True)
    for key in ("publications","queues","closedCounts","town","guard"):
        damaged = deepcopy(boot)
        damaged[key].pop()
        refused(publication.prefixes,damaged,True)
    print("Growth recorded",len(boot["rawGrowth"]),"windows. Unserved at five. All 25 admitted. 13 damaged histories rejected.")


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    with tempfile.TemporaryDirectory(prefix="population-policy-") as temp:
        path = Path(temp).resolve()
        build(path)
        trace = cohort()
        with patch.object(lab,"stage",path,create=True), patch.object(lab,"native_control",False,create=True):
            host(feed(path,trace),trace)

    with tempfile.TemporaryDirectory(prefix="population-passive-") as temp:
        path = Path(temp).resolve()
        build(path, passive=True)
        trace = cohort(passive=True)
        with patch.object(lab,"stage",path,create=True), patch.object(lab,"native_control",False,create=True):
            passive_host(feed(path,trace),trace)
