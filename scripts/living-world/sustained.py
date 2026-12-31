"""Real timer, fixed-size clocks and a restore from slot six. Local synthetic lab only."""
import base64
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import zlib

import check_backup_package as package
import check_backup_slot as strict
import check_save_town as timing
import crowd
import launch_activity as activity
import loop_town
import save_bills
import save_town as study
import visit_rotation
import wide_world


def install(lab, meta, edit):
    lab.install(meta, "StreetFlow")
    meta["timeDrivers"]["sustained.py"] = lab.sha(lab.here/"sustained.py")
    meta["timeDrivers"]["launch_activity.py"] = lab.sha(lab.here/"launch_activity.py")
    clocks = meta["saveClocks"]

    def source(key):
        return lab.safe(lab.stage/lab.SCRIPT/key).read_text("utf-8-sig")

    def change(key, *pairs):
        first = clocks.get(key)
        edit(key, pairs)
        if first:
            assert first[1] == clocks[key][0]
            clocks[key][0] = first[0]
        if key.startswith("LW"):
            name = key[2:-3]
            assert meta["probes"][name] == (first[1] if first else clocks[key][0])
            meta["probes"][name] = clocks[key][1]

    # The real timer remains registered. No forced save, altered clock or in-loop wait.
    entry = "        protected override void OnTick()\n        {"
    call = "                Save(true);\n            }\n            else"
    change("System/Misc/AutoSave.cs",
           (entry, entry+"\n            LW.SaveTown.BeginTimer();"),
           (call, call.replace("Save(true);","Save(true);\n                LW.SaveTown.EndTimer();")))
    name = "LWSaveTown.cs"
    text = source(name)
    trigger = text[text.index("        private sealed class Trigger"):text.index("        private static readonly FieldInfo")]
    request = text[text.index("        private static void Request()"):text.index("            Require(Budget >=")]
    captured = """        internal static void BeginTimer()
        {
            Captured = ResidentRegistry.ActiveCount;
            Require(Boot == 0 && !Busy && Number < 31 && Captured <= Target && ResidentRegistry.Healthy &&
                !World.Saving && !ResidentStore.Writing && ResidentStore.Failure == null &&
                AutoSave.BackupFailure == null && AutoSave.SavesEnabled && !AutoRestart.Restarting &&
                NetState.Instances.Count == 0 && World.LWSignals == Number);
"""
    change(name, (trigger,""), ("private static Trigger Pulse;", "private static int Captured;"),
           ("            if (Number == 30)", "            if (Number == 24 || Number == 30)"),
           ('Identities("last");','Identities(Number == 24 ? "recovery" : "last");'),
           ('Crowd.Fingerprint("snapshot");','Crowd.Fingerprint(Number == 24 ? "recovery" : "snapshot");'),
           ("Boot <= 1","Boot <= 2"), ("                    Pulse = new Trigger();\n",""),
           ("                    Timer.DelayCall(TimeSpan.FromSeconds(75), TimeSpan.FromSeconds(8), Request);\n",""),
           (request, captured),
           ("            Mark(0);\n            Pulse.Fire();",
            """            Core.LWTrack(true);
            Mark(0);
        }

        internal static void EndTimer()
        {"""),
           ("history[0].Residents == Target","history[0].Residents == Captured"),
           ("            Busy = false;", """            Row("population", Number, Captured);
            Core.LWTrack(false);
            Busy = false;"""))
    # Additional boot reads G25 from a verified copy. Compare its deserialized ledger independently.
    change("LWSaveBills.cs",("state.Sequence != 31","(state.Sequence != 31 && state.Sequence != 25)"))
    name = "LWLoopTown.cs"
    text = source(name)
    notices = text[text.index("        private struct Notice"):text.index("        private static readonly List<string> Rows")]
    tail = text[text.index("                foreach (Notice n in Notices)"):text.index("            }\n        }\n    }\n}")]
    change(name, (notices, "        private static int Total;\n"),
           ("            Notices.Add(new Notice { When = Stopwatch.GetTimestamp(), Actor = actor.Serial.Value, Kind = kind });",
            "            ++Total;\n            StreetFlow.Note(actor, kind);"),
           ("Notices.Count);", "Total);\n            StreetFlow.Pulse();"),
           ("            Core.LWExport();", "            Core.LWExport();\n            StreetFlow.Export(people);"),
           (tail,""))
    change("LWWideWorld.cs", ("            int closing = Minute();",
           "            Core.LWPeriod(phase);\n            StreetFlow.Zones(phase);\n            int closing = Minute();"))
    at_end = "                Observing = false;\n                Flush();"
    change("LWCrowd.cs",
           ("            ++t.N[kind];", "            ++t.N[kind];\n            StreetFlow.Double(kind);"),
           (at_end, at_end+"\n                Core.LWRanges();"))
    local = """            bool local = body.Map == original.LogoutMap && Within(home, body.Location) &&
                Region.Find(home, body.Map) == body.Region && RoadGraph.PublicFloor(body.Map, home);"""
    reason = """            int reason = body.Map != original.LogoutMap ? 1 : !Within(home, body.Location) ? 2 :
                Region.Find(home, body.Map) != body.Region ? 3 : !RoadGraph.PublicFloor(body.Map, home) ? 4 : 0;
            bool local = reason == 0;"""
    visit = "                plan.Visit(body, home, local, now);"
    change("Custom/Shardfolk/CompanionLife.cs",(local,reason),
           (visit,"                LW.StreetFlow.Locality(body, reason);\n"+visit))
    terminal = "            Trips.Remove(body);\n            if (result != \"arrived\")"
    change("Custom/Shardfolk/ResidentTravel.cs", (terminal,"""            if (result == "no-route")
                DailyLife.LWFailed(body, trip.Epoch, trip.Destination, trip.Goal, trip.Local, trip.Route,
                    trip.Spot, trip.Reach, trip.Attempts, trip.CheckApproaches, trip.Nearby);
"""+terminal))
    helper = """        internal static void LWFailed(ResidentMobile body, long epoch, Map map, Point3D goal, bool local,
            RoadGraph.Search search, Point3D spot, int reach, int retries, bool checkedAll, bool nearby)
        {
            Outing trip;
            Waypoint stop = Days.TryGetValue(body, out trip) && trip.Epoch == epoch && trip.Walking ? trip.Target : null;
            if (stop != null && (stop.Facet != map || stop.Focus != goal))
                stop = null;
            Server.Mobiles.BaseVendor vendor = stop == null ? null : stop.Entity as Server.Mobiles.BaseVendor;
            int outcome = 0;
            if (search != null)
            {
                if (!search.Exhausted)
                    outcome = 1;
                else if (!local || search.Origin != body.Location || !search.AtStart || search.ClearApproach ||
                    search.Surveyor != body || search.Expanded > 512 || stop == null)
                    outcome = 2;
                else
                    outcome = HasApproach(search, stop) ? 3 : 4;
            }

            int memory = 0;
            if (stop != null)
            {
                if (trip.Missed(stop))
                    memory |= 1;
                if ((trip.MissedShop != null && trip.MissedShop.Matches(stop)) ||
                    (trip.PriorShopMiss != null && trip.PriorShopMiss.Matches(stop)))
                    memory |= 2;
            }

            LW.StreetFlow.Failed(body, epoch, map, goal, local,
                stop == null ? "-" : trip.Work.ToString(), stop == null ? "-" : stop.Purpose.ToString(),
                vendor == null ? "-" : vendor.GetType().Name, stop == null ? 0 : stop.Generation, outcome,
                search == null ? 0 : search.Expanded, memory, spot, reach, retries,
                checkedAll, nearby, search != null && search.Goal == spot);
        }

"""
    anchor = "        private static bool HasApproach(RoadGraph.Search route, Waypoint stop)"
    change("Custom/Shardfolk/DailyLife.cs", (anchor, helper+anchor))
    assert "new AutoSave().Start();" in source("System/Misc/AutoSave.cs")
    assert "Trigger" not in source("LWSaveTown.cs") and "Pulse.Fire()" not in source("LWSaveTown.cs")


def collect(lab, event, folder):
    # Text emitted exclusively by the above probes. No player names or dialogue.
    for name, regex in (("streets",r"(?:pulse|actor|counts|miss)(?:\t[-a-zA-Z0-9_]{1,80}){3,26}"),
                        ("zones",r"[0-2]\t[01](?:\t[0-9]{1,10}){5}"),
                        ("ranks",r"(?:[0-2]\t\d{1,10}(?:\t\d{1,10}){5002}|-1(?:\t\d{1,10}){3})")):
        file = lab.safe(folder/(name+".tsv"))
        if file.is_file() and 0 < file.stat().st_size <= 16*lab.MiB:
            raw = file.read_bytes()
            if all(re.fullmatch(regex,r) for r in raw.decode("utf-8-sig").splitlines()):
                event[name] = dict(bytes=len(raw),digest=sha256(raw).hexdigest(),
                                   payload=base64.b64encode(zlib.compress(raw, 6)).decode("ascii"))


def restore_map(arm):
    # Recreate both copies of the G25 files from slot six alone, pinned by G24, G25 and G26.
    marks = study.records(arm["boots"][0], "save")
    timing.verify_images(arm, marks)
    slot = arm["slotsAfter"][5]
    pins = marks[24][6], marks[23][6]
    keys, info = strict.paired(slot["files"], *pins, world=slot["world"], receipt_sha256=marks[25][7])
    assert set(info) <= strict.INFO and set(info) >= strict.BASE
    native = {k:v for k,v in slot["files"].items() if k.startswith(package.STATE)}
    for name in package.NATIVE:
        native[name] = native[package.STATE+keys[0]+"/"+name] = slot["files"][name[6:]]
    assert len(native) == 66 and list(package.verify(native, *pins)) == list(keys)
    return slot, pins, info, native


def recover(lab, meta, args, env):
    from matched import stage_files
    slot, pins, info, files = restore_map(meta)
    source = lab.safe(lab.stage/"Backups/Paired"/slot["label"])
    strict.slot(source, *pins, slot["pin"])
    lab.require(package.inventory(source, flat=True) == slot["files"], "Changed slot")
    size = sum(lab.safe(source/k).stat().st_size*(1 if k.startswith(("Info/", package.STATE)) else 2)
               for k in slot["files"])
    study.room(lab, meta["otherBytes"], size)
    prior, fresh = [lab.safe(lab.stage/k) for k in ("set-aside", "restoring")]
    prior.mkdir()
    fresh.mkdir()

    def copy_one(name, dest):
        raw = lab.safe(source/name)
        out = lab.safe(fresh/dest)
        out.parent.mkdir(parents=True,exist_ok=True)
        with raw.open("rb") as f, out.open("xb") as g:
            shutil.copyfileobj(f,g)
        lab.require(lab.sha(out) == slot["files"][name], "Restored file changed")

    key = slot["keys"][0]
    for rel in slot["files"]:
        if rel.startswith("Info/"):
            continue
        if rel.startswith(package.STATE):
            copy_one(rel,rel)
        else:
            copy_one(rel,"Saves/"+rel)
            copy_one(rel,package.STATE+key+"/Saves/"+rel)
    package.package(fresh, *pins)
    meta["restored"] = package.inventory(fresh)
    lab.require(meta["restored"] == files, "Expanded slot mismatch")
    for rel in ("Info","Info/Articles","Info/Custom"):
        lab.require(lab.safe(source/rel).is_dir(), "Missing settings directory")
        lab.safe(fresh/rel).mkdir()
    for rel in info:
        copy_one(rel,rel)
    for name in ("Saves","ShardfolkState","Info"):
        lab.safe(lab.stage/name).rename(lab.safe(prior/name))
        lab.safe(fresh/name).rename(lab.safe(lab.stage/name))
    meta["restoredInfo"] = visit_rotation.info(lab)
    lab.require(meta["restoredInfo"] == info and not list(fresh.iterdir()) and
                all(lab.safe(lab.stage/d).is_dir() for d in ("Info/Articles","Info/Custom")), "Info mismatch")
    meta["restoredBills"] = save_bills.ledger(lab.stage, files, key, 25)
    meta["restoredBytes"] = study.room(lab,meta["otherBytes"])
    print("Verified recovery copy and settings. Cold G25", flush=True)
    lab.launch(meta,args,env,2,False)
    lab.available(lab.port)
    meta["restoredRead"] = {p.as_posix():h for p,h in stage_files(lab).items()}
    meta["restoredInfoAfter"] = visit_rotation.info(lab)
    lab.require(meta["restoredRead"] == files and meta["restoredInfoAfter"] == info, "Cold recovery write")
    meta["reopenedBytes"] = study.room(lab,meta["otherBytes"])


def rows(boot, key):
    return [r.split("\t") for r in loop_town.unpack(boot, key).decode("utf-8-sig").splitlines()]


def all_saves(marks, dispatch, clocks, hz):
    """Preserve full original pass indices. Missing or spliced intervals cannot supply a measurement."""
    assert len(marks) == len(dispatch) == 31 and hz > 0
    assert all(list(row) == sorted(row) for row in clocks.values())
    assert all(k < j and clocks[k][-1] <= clocks[j][0] for k,j in zip(clocks, list(clocks)[1:]))
    result = []
    last = count = 0
    for n, original in enumerate(marks, 1):
        local = list(original)
        start, finish = int(local[1]), int(local[4])
        window = [clocks[i] for i in range(start-1, finish+1)]
        count += len(window)
        local[1],local[4] = "1", str(len(window)-1)
        m = timing.measure(local, n, window, hz, last, dispatch[n-1])
        m.update(index=start, after=finish)
        last = m["observed"]
        result.append(m)
    assert count == len(clocks)
    return result


def series(arm, observations, fixed):
    from bisect import bisect_right
    boot = arm["boots"][0]
    assert boot["strategies"] == ["parallel"]*31
    marks = study.records(boot, "save")
    assert len(marks) == len({m[5][17:] for m in marks}) == 31
    assert study.records(boot, "end") == [["31","0","0","31"]]
    assert study.records(boot,"roster")==[["recovery","400",marks[23][5]],["last","400",marks[29][5]],
                                          ["end","400",marks[30][5]]]
    assert timing.people(boot,"recovery",400) == fixed
    assert timing.people(boot,"end",400) == fixed
    for key, seq in (("pair",31),("previous",30)):
        assert boot[key] == dict(sequence=seq, files=21, manifest=marks[seq-1][6])
    loops = list(struct.iter_unpack("<11q", loop_town.unpack(boot,"clock")))
    clocks = {v[0]:v[1:] for v in loops}
    assert len(loops) == len(clocks)
    hz = int(boot["runtime"][-1])
    measured = all_saves(marks, study.records(boot,"dispatch"), clocks, hz)
    assert measured[-1]["after"] < int(observations[-1][3])
    assert [int(r["saves"]) for r in boot["rows"]] == [
        bisect_right([int(m[13]) for m in marks],int(s[1])) for s in observations]
    assert boot["rows"][-1]["saves"] == 31
    cuts = study.records(boot,"prepared")
    assert len(cuts)==2
    for record,(before,after) in zip((measured[24],measured[30]),cuts):
        assert clocks[record["index"]][3] <= int(before) <= int(after) <= record["start"]
    (active,target,step), = study.records(boot, "active")
    assert target == "400" and 0 < int(step) < int(observations[-1][3])
    assert any(int(s[3]) == int(step) and s[4:6] == ["400","0"] for s in observations)
    population = [list(map(int,r)) for r in study.records(boot,"population")]
    assert [n for n,_ in population] == list(range(1,32))
    # The first real timer can fire during admission. Never give a partial generation full-load credit.
    arrivals = [int(r[1]) for r in rows(boot,"events") if r[0]=="start"]
    assert len(arrivals) == 400 and sorted(arrivals) == arrivals and arrivals[-1] <= int(active)
    for m, (n,count) in zip(measured, population):
        assert count == bisect_right(arrivals, m["start"])
        m.update(residents=count, steady=m["start"] >= int(active))
    return measured, int(active)


def histogram(boot, pulses, groups):
    data = [list(map(int,r)) for r in rows(boot,"ranks")]
    assert data[-1] == [-1,0,0,0]
    assert len(data) == len(groups)+1
    count = 0
    hist = []
    for group, end, *buckets in data[:-1]:
        assert len(buckets) == 5002 and group == len(hist) and min(buckets) >= 0
        assert count+sum(buckets) == end
        count = end
        hist.append(buckets)
    assert count == pulses[-1][0] and sum(b[-1] for b in hist) == sum(p[9] for p in pulses)
    return hist


def percentile(buckets, percent):
    # 0.1 ms bins with a single >500 ms tail. Report the bin upper edge.
    remaining = (sum(buckets)*percent+99)//100
    if not remaining:
        return None
    for i,n in enumerate(buckets):
        remaining -= n
        if remaining <= 0:
            return i/10 if i < 5001 else ">500"
    raise ValueError("missing sample")


def streets(boot, fixed, trace):
    events = rows(boot,"events")
    samples = [line for line in events if line[0] == "sample"]
    starts = [r for r in events if r[0]=="start"]
    ids = [int(r[1]) for r in events if r[0]=="actor"]
    assert len(ids) == 400 and set(ids)==set(fixed)
    assert len(samples) == len(boot["rows"]) and samples[0][2]=="started" and samples[-1][2]=="end"
    assert not any(r[0]=="n" for r in events)
    if boot["save"]:
        assert len(starts)==400 and set(int(r[2]) for r in starts)==set(fixed)
        for r in starts:
            f = fixed[int(r[2])]
            assert f[4:8] == [r[3], *r[5:8]] and f[8:10] == r[8:10]
    else:
        assert not starts
    pulses, actors, misses = [], {}, []
    counts = None
    for tag, *data in rows(boot, "streets"):
        if tag == "pulse":
            p = list(map(int,data))
            assert len(p)==25 and 0<=p[1]<1440 and min(p)>=0 and p[2]>=p[3]+p[4] and p[4]>=p[5]+p[6]
            assert p[7] >= p[8] and p[2] >= p[7] and p[18]==0
            pulses.append(p)
        elif tag == "actor":
            ident,*a=map(int,data)
            assert ident in fixed and ident not in actors and len(a)==16 and a[7]==0 and min(a)>=0
            assert (a[0]>0)==(a[8]>0) and a[0]<=a[1] and a[4]<=a[11] and a[5]<=a[11]
            actors[ident]=a
        elif tag == "miss":
            serial,epoch,start,stop,n,steps,local,dz,ordinal=map(int,data[:9])
            work,purpose,host=data[9:12]
            status,expanded,memory,*detail=map(int,data[12:])
            assert len(detail)==7 and all(v in (0,1) for v in detail[2:5])
            assert serial in fixed and 0<=start<=stop and n>=0 and steps>=0 and local in (0,1)
            assert ordinal>0 and 0<=status<=4 and 0<=memory<=3 and expanded>=0
            assert status<3 or (local==1 and purpose!="-" and expanded<=512)
            misses.append((serial,epoch,start,stop,n,steps,local,dz,ordinal,work,purpose,host,status,expanded,memory,*detail))
        else:
            assert tag=="counts" and counts is None
            counts=list(map(int,data))
    assert len(pulses)==len(samples) and set(actors)==set(fixed)
    assert counts[:2]==[400,len(misses)] and counts[2]>=0
    assert all(int(s[3])==p[0] and int(s[4])==r["residents"] and s[2]==r["kind"]
               for p,s,r in zip(pulses,samples,boot["rows"]))
    assert all(b[0]>=a[0] and int(t[1])>=int(s[1]) for a,b,s,t in zip(pulses,pulses[1:],samples,samples[1:]))
    assert all(sum(p[k+9] for p in pulses)==sum(a[k+7] for a in actors.values()) for k in range(1,8))
    assert int(samples[-1][6])==sum(sum(a[8:]) for a in actors.values())
    for k in (0,2,3,4,5,6,7):
        assert sum(p[k+17] for p in pulses)==sum(v[k] for v in trace["totals"].values())
    hist=histogram(boot,pulses,trace["phases"])
    return dict(samples=samples, pulses=pulses, actors=actors, misses=misses, counts=counts, ranks=hist)


def verify(arm):
    import owner_world
    assert arm["args"]["label"]==study.LONG_LABEL and arm["target"]==400
    assert arm["saveSeriesClosed"] and arm["sourceUnchanged"] and arm["testPolicy"]=="M4-95"
    info = arm["input"]
    assert info["pin"]==owner_world.PIN and info["native"]==owner_world.TOTALS and info["chat"]==0
    assert len(arm["worldBefore"])==11 and arm["worldBefore"]=={"Saves/"+k:v for k,v in info["projection"].items()}
    assert set(arm["admission"])=={"Population","HomeQuotas","Places","Settlements"}
    assert all(old!=new for old,new in arm["admission"].values())
    tree,registry = study.registration(study.LONG_LABEL)
    assert arm["dataTree"]==tree and registry and arm["registryProof"]["inputs"]==registry
    assert arm["stageBytes"]+arm["otherBytes"]+arm["budget"] == (6*1024-648)*1024**2
    assert max(arm[k] for k in ("writtenBytes","readBytes","restoredBytes","reopenedBytes"))+arm["otherBytes"] < (6*1024-600)*1024**2
    expected = dict(local=True,console=False,automaticAccounts=False,testCenter=False,
                    autoSave=True,intervalSeconds=600,logoutSave=False)
    first, cold, backup = arm["boots"]
    fixed = timing.people(first, "last", 400)
    captures = []
    marks = study.records(first,"save")
    for i,b in enumerate(arm["boots"]):
        assert b["index"]==i and b["save"]==(i==0) and b["forceCompile"] and b["audited"]
        assert b["configuration"]["matched"]==91 and b["locked"]==2123
        assert all(e==expected for e in b["configuration"]["effective"].values())
        assert b["runtime"]==first["runtime"] and b["exe"]==first["exe"]
        assert b["exit"]==0xffffffff and not b.get("forced")
        assert all(r["accounts"]==2123 and r["clients"]==r["carry"]==0 and r["healthy"]=="True" for r in b["rows"])
        if i:
            wide_world.check(dict(arm,boots=[first,b]))
            assert not b["strategies"] and not study.records(b,"save") and not study.records(b,"dispatch")
            assert all(r["saves"]==0 and r["residents"]==r["bodies"]==400 for r in b["rows"])
            assert study.records(b,"end")==[["0","0","0","0"]]
            key = marks[30 if i==1 else 24][5]
            assert study.records(b,"roster")==[[k,"400",key] for k in ("opened","end")]
            assert fixed==timing.people(b,"opened",400)==timing.people(b,"end",400)
            crowd.compare_groups((first,b),recovery=True)
        trace = crowd.facts(b,fixed,633,recovery=True)
        trace["turns"] = crowd.priority_rows(b,trace)
        trace["rounds"] = activity.reconcile_rounds(trace)
        trace["day"] = wide_world.choices(b,trace)
        trace["zones"] = [list(map(int,r)) for r in rows(b,"zones")]
        assert len(trace["zones"])==len(trace["day"])
        for z,d in zip(trace["zones"],trace["day"]):
            assert z[:2]==d[:2] and z[2]==sum(d[5:7]) and sum(z[3:])==d[4]
        trace.update(streets(b,fixed,trace))
        captures.append(trace)
    live,reopened,restored = captures
    times,active = series(arm,live["samples"],fixed)
    assert live["links"]["snapshot"]==reopened["links"]["open"]
    assert live["links"]["recovery"]==restored["links"]["open"]
    assert live["phases"][1][0]>=active and times[15]["idle"]<=live["phases"][2][0]<times[16]["start"]
    _,_,settings,files = restore_map(arm)
    assert arm["restored"]==arm["restoredRead"]==files
    assert arm["restoredInfo"]==arm["restoredInfoAfter"]==settings
    save_bills.verify(arm,fixed,marks[30][5])
    restored_rows = [s for s in backup["automatic"] if s.split("\t",1)[0] in ("balance","bill","ledger")]
    assert restored_rows==arm["restoredBills"]
    save_bills.validate(restored_rows,fixed,marks[24][5],25)
    return times, active, captures


def controls():
    # A measured earlier ordered series, reduced to just the exact retained save windows.
    path=Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw430.json.gz"
    raw=gzip.decompress(path.read_bytes())
    assert sha256(raw).hexdigest()=="b2fef5f9c95227de8b541a4102a687ef614d62e0df609aade315e6f630b34f42"
    arm=json.loads(raw)
    t, old, _, _=crowd.verify(arm)
    first=arm["boots"][0]
    marks = study.records(first,"save")
    dispatch = study.records(first,"dispatch")
    windows = {j:t["loops"][j] for r in old for j in range(r["index"]-1,r["after"]+1)}
    def read(v):
        return all_saves(marks,dispatch,v,t["hz"])
    assert read(windows)==old
    for k in (old[0]["index"]-1,old[0]["index"],old[1]["after"],old[-1]["after"]):
        bad = dict(windows)
        del bad[k]
        try:
            read(bad)
        except (KeyError,AssertionError):
            continue
        raise AssertionError("missing clock accepted")
    slot, pins, settings, restored=restore_map(arm)
    assert len(restored)==66 and settings and restored!=arm["image"]
    def rejected():
        try:
            restore_map(arm)
        except (AssertionError,ValueError,RuntimeError):
            return
        raise AssertionError("damaged backup accepted")
    for name in ("Info/settings.xml","Items/Items.bin",package.STATE+"HEAD"):
        original = slot["files"][name]
        slot["files"][name] = "1"*64
        rejected()
        slot["files"][name] = original
    arm["slotsAfter"].reverse()
    rejected()
    arm["slotsAfter"].reverse()
    assert restore_map(arm)[-1]==restored
    hist=[0]*5002
    hist[25],hist[5001]=19,1
    assert percentile(hist,95)==2.5 and percentile(hist,99)==">500"
    print("31 matched save measurements, 66 reconstructed paths, tail histogram, 8 negatives")


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    if sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:]==["--prepare"]:
        timing.preflight(study.LONG_ARGS)
    elif sys.argv[1:]==["--closed"]:
        path=Path(__file__).resolve().parents[2]/("docs/living-world/evidence/"+study.LONG_LABEL+".json.gz")
        raw=gzip.decompress(path.read_bytes())
        arm=json.loads(raw)
        assert arm["success"]
        times,active,captures=verify(arm)
        hz=int(arm["boots"][0]["runtime"][-1])
        full=(int(captures[0]["samples"][-1][1])-active)/hz
        print(sha256(raw).hexdigest(), "seconds at full roster",round(full,2))
        print("Warm with 400",sum(m["steady"] for m in times[1:]),"of 30")
        print("Loop p95 by phase", [percentile(h,95) for h in captures[0]["ranks"]])
        print("G31 and slot G25 both match on readback")
    else:
        raise SystemExit("--prepare, --controls or --closed")


if __name__=="__main__":
    main()
