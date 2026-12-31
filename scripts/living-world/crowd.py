"""Isolated launch-population study. The copy has no chat, original accounts or client."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

import loop_town
import save_town as saves
import visit_rotation


def project(lab):
    import owner_world as world
    # Delegate only the 11-file projection. The observation station and launcher are never installed.
    previous = world.lab
    try:
        world.lab = lab
        record = world.stage()
    finally:
        world.lab = previous
    assert record.pop("temporaryResidents") == 4  # old visit-specific metadata
    assert record["files"] == 11 and record["accounts"] == record["chat"] == record["savedResidents"] == 0
    return dict(record, included=11, originalAccounts=0)


def placement(name, raw):
    """Reproduce the distributed fp437 admission policy from Lab/rungs.py, keeping the current search."""
    changed = []
    for line in raw.decode("utf-8-sig").splitlines():
        parts = line.split("|")
        if name == "Population":
            assert line == "32"
            line = "400"
        elif name == "Settlements" and line == "target|0":
            line = "target|400"
        elif name == "HomeQuotas" and parts[0] != "Atlantis":
            line = parts[0]+"|400|40"
        elif name == "Places" and parts[0] == "profile" and int(parts[2]) > 0:
            parts[2] = str(max(int(parts[2]), 40))
            line = "|".join(parts)
        changed.append(line)
    return ("\n".join(changed)+"\n").encode()


def admission(lab, meta):
    files = {}
    for stem in ("Population", "HomeQuotas", "Places", "Settlements"):
        path = lab.safe(lab.stage/"Data/Shardfolk"/(stem+".cfg"))
        original = path.read_bytes()
        before = lab.sha(path)
        lab.atomic(path, placement(stem,original))
        files[stem] = [before,lab.sha(path)]
    meta["admission"] = files
    meta["planBefore"], meta["planAfter"] = files["Settlements"]


def install(lab, meta, edit, clock):
    lab.install(meta, "Crowd")
    growth = meta["args"]["label"] in saves.EXPANDED
    wide = meta["args"]["label"] in saves.WIDE_RUNS
    if wide:
        lab.install(meta, "WideWorld")
        meta["timeDrivers"]["wide_world.py"] = lab.sha(lab.here/"wide_world.py")
    if growth:
        lab.install(meta, "Growth")
        head = "            foreach (Mobile actor in World.Mobiles.Values)"
        edit("LWSlots.cs", [(head, "            Growth.Prepare(create);\n"+head)])
        trigger = "        public static bool IsValidRegion(PlayerMobile player)"
        edit("Custom/PvE/CloneOfflinePlayerCharacters/CloneOfflinePlayerCharacters.cs",
            [(trigger, "        internal static bool LWPermitted(Region r) { return Permitted(r); }\n\n"+trigger)])
        visit = "                    Doubles.Add(c);"
        enumerate_actors = "            Enumerate();"
        edit("LWCrowd.cs", [
            ("            Summarize(0);", ("            WideWorld.End(Phase);\n" if wide else "")+
             "            LW.CivicTrace.Flush(Phase);\n            Summarize(0);"),
            (visit, """                {
                    Doubles.Add(c);
                    if (Growth.Added(c))
                        Local[c] = true;
                }"""),(enumerate_actors,enumerate_actors+"\n            Growth.Fingerprint(cut);")])
        for name in ("Crowd", "Slots"):
            before, after = meta["saveClocks"]["LW"+name+".cs"]
            assert meta["probes"][name] == before
            meta["probes"][name] = after
    for name in ("crowd.py", "owner_world.py"):
        meta["timeDrivers"][name] = lab.sha(lab.here/name)
    start = '            if (cut == "started")'
    ready = '                Row("active", Ready, Target, Core.LWCompleted);'
    last = '                Identities("last");'
    clock.extend([
        ("Target == 0 || Target == 25", "Target == 400"),
        ("Session.Locked == 1486", "Session.Locked == 2123" if growth else "Session.Locked == 1490"),
        (start, '            Crowd.Observe(cut, Boot);\n'+start),
        (ready, ready+'\n                if (Boot == 0 && cut != "end") Crowd.Change(1);'),
        (last, last+'\n                Crowd.Fingerprint("snapshot");')])
    if wide:
        clock.append(("            Crowd.Observe(cut, Boot);",
                      '            if (cut == "started") WideWorld.Check();\n            Crowd.Observe(cut, Boot);'))
    # The first sixteen saves include G1. Change sectors outside the measured save and before G17.
    done = "            Largest = Math.Max(Largest, NativeBytes);"
    clock.append((done, done+'\n            if (Number == 16) Crowd.Change(2);'))
    activity(edit, growth, wide)


def wide_interest():
    # Record the decisions already made by Visit, Choose and Approach. No second search or clock read.
    selected = "            m_Until = now.AddSeconds(35);"
    approach = "            if (now < m_Until && AtHost(body) && Day(body))"
    fail = "            Leave(now);\n            return false;"
    return [
        ("if (!local || !Day(body))","if (LW.WideWorld.Stay(body, local, !local || !Day(body)))"),
        (selected, selected+"\n            LW.WideWorld.Scan(body, seen, m_Host != null);"),
        (approach, "            LW.WideWorld.Mark(body, 6);\n"+approach),
        (fail, "            LW.WideWorld.Mark(body, now >= m_Until ? 7 : 8);\n"+fail)]


def activity(edit, growth, wide=False):
    tick = "            CompanionParty.Check();\n            ResidentRegistry.Settle();"
    planned = "                        DailyLife.Plan(body, profile, now, out retry, borrowed);"
    edit("Custom/Shardfolk/ActorRoutine.cs", [
        (tick,"            LW.Crowd.Tick();\n"+tick),
        (planned,planned+"\n                        LW.Crowd.Plan(body, profile, retry, entry.Next != null, borrowed);")])
    think = "        private bool ThinkDouble(CharacterClone body)\n        {"
    edit("Custom/ThirdParty/OmniAI/OmniAI Core.cs", [
        (think,think+"\n            LW.Crowd.Double(body, 0);")])
    wander = "        internal static bool Wander(CharacterClone body, BaseAI shell)\n        {"
    visit = "                    m_Action = Activity.Visiting;"
    quiet = "        private void Quiet(CharacterClone body, Interest focus, DateTime now)\n        {"
    priority = []
    if growth:
        priority = [
            ("m_Ticket = Waiting.AddLast(this);", "m_Ticket = Waiting.AddLast(this);\n                LW.CivicTrace.Join(this, body);"),
            ("                    Held.Add(plan);", "                {\n                    Held.Add(plan);\n                    LW.CivicTrace.Offer(plan);\n                }"),
            ("            plan.Withdraw();\n            return true;", "            LW.CivicTrace.Serve(plan);\n            plan.Withdraw();\n            return true;"),
            ("            Held.Remove(this);", "            LW.CivicTrace.Leave(this);\n            Held.Remove(this);")]
    if wide:
        priority.extend(wide_interest())
    edit("Custom/Shardfolk/CompanionLife.cs", priority + [
        (wander,wander+"\n            LW.Crowd.Double(body, 2);"),
        ("DailyLife.CivicSlot(body, now)", "LW.Crowd.Request(body, now)"),
        ("            return body.Move(direction);", """            bool moved = body.Move(direction);
            if (moved)
                LW.Crowd.Double(body, 5);
            return moved;"""),
        (visit,visit+"\n                    LW.Crowd.Double(body, 6);"),
        (quiet,quiet+"\n            LW.Crowd.Double(body, 7);\n            if (focus == null) LW.Crowd.Double(body, 8);")])


def collect(lab, event, folder):
    saves.collect(lab, event, folder, maximum=8*lab.MiB)
    timing = lab.safe(folder/"turns.tsv")
    if timing.is_file() and 0 < timing.stat().st_size < 4096:
        lines = timing.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"[012]\t[01](?:\t[0-9]{1,19}){10}", x) for x in lines):
            event["turnWait"] = lines
    added = lab.safe(folder/"growth.tsv")
    if added.is_file() and 0 < added.stat().st_size < 4096:
        lines = added.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(?:open|recovery|snapshot|end)\t633\t[0-9]{1,6}\t[A-F0-9]{64}(?:\t[0-9]{1,3}){32}", x)
               for x in lines):
            event["growth"] = lines
    path = lab.safe(folder/"crowd.tsv")
    if path.is_file() and 0 < path.stat().st_size <= 4*lab.MiB:
        lines = path.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"(?:phase|period|sample|links|plans|totals)(?:\t(?:[0-9]{1,20}|[A-F0-9]{64}|recovery|snapshot|open|end)){3,28}", x) for x in lines):
            event["crowd"] = lines


def series(lab, args, meta, used):
    import owner_world as source
    from matched import stage_files
    env = lab.prepare(meta,args)
    tree, registry = saves.registration(args.label)
    assert meta["dataTree"] == tree and meta["registryProof"]["inputs"] == registry and meta["testPolicy"] == "M4-95"
    admission(lab, meta)
    before = source.inventory(source.SOURCE,True)
    source.check_copy(lab.stage/"Saves",before)
    assert source.PIN == meta["input"]["pin"]
    meta.update(target=400, settingsBefore=lab.sha(lab.stage/"Info/settings.xml"),
                worldBefore={"Saves/"+k:v[2] for k,v in before.items()}, otherBytes=used)
    meta["stageBytes"] = saves.room(lab,used,(17*144+48)*lab.MiB)
    meta["budget"] = 6*lab.GiB - used - meta["stageBytes"] - (600+48)*lab.MiB
    env.update(LW_TARGET="400", LW_BUDGET=str(meta["budget"]))
    print("December 23 launch population. MiB per image",meta["budget"]//17//lab.MiB,flush=True)
    try:
        lab.launch(meta,args,env,0,True)
        lab.available(lab.port)
        meta["writtenBytes"] = saves.room(lab,used)
        meta["infoAfter"] = visit_rotation.info(lab)
        saves.keep(lab,meta)
        print("Verified six slots. Cold G31",flush=True)
        lab.launch(meta,args,env,1,False)
        lab.available(lab.port)
        meta["readBytes"] = saves.room(lab,used)
        meta["readImage"] = {p.as_posix():h for p,h in stage_files(lab).items()}
        lab.require(meta["readImage"] == meta["image"], "Cold write")
        if args.label == saves.LONG_LABEL:
            import sustained
            sustained.recover(lab, meta, args, env)
        for key, pair in meta["admission"].items():
            assert lab.sha(lab.stage/"Data/Shardfolk"/(key+".cfg")) == pair[1]
        meta["saveSeriesClosed"] = True
    finally:
        meta["sourceUnchanged"] = source.inventory(source.SOURCE, True) == before
        assert meta["sourceUnchanged"]
    if args.label == saves.LONG_LABEL:
        sustained.verify(meta)
    else:
        verify(meta)


def facts(boot, fixed, added=0, *, recovery=False, single=False):
    rows = [x.split("\t") for x in boot["crowd"]]
    links = {}
    phases, periods, totals, plans = {}, {}, {}, {}
    samples = []
    for kind, *fields in rows:
        if kind == "links":
            cut, number, staff, invalid, old, first, new, second = fields
            assert cut not in links and int(number) == int(staff)+int(old)+int(new)
            assert int(invalid) == 0 and int(old) > 0 and int(new) == added
            assert all(re.fullmatch("[A-F0-9]{64}", value) for value in (first,second))
            links[cut] = fields[1:]
            continue
        stage, *data = map(int, fields)
        assert min(data) >= 0
        if kind == "sample":
            stamp, index, residents, *census = data
            assert len(census)==12 and 0 <= residents <= 400 and len(samples) < len(boot["rows"])
            assert boot["rows"][len(samples)]["residents"] == residents
            for offset in (0,6):
                loaded, bound, alive, active, available, both = census[offset:offset+6]
                assert loaded >= bound >= 0 and loaded >= alive >= available >= both
                assert loaded >= active >= both
            assert census[6] == added
            samples.append([stage, stamp, index, residents, *census])
        elif kind == "phase":
            stamp, areas, radius = data
            assert stage == len(phases) and radius == 2 and (areas == 0 if not stage else 1<=areas<=16)
            phases[stage] = data
        elif kind == "period":
            stamp, pulses, worst, slow = data
            assert stage == len(periods) and stamp >= phases[stage][0] and pulses >= slow
            periods[stage] = data
        elif kind == "totals":
            group, observed, *counts = data
            assert (stage,group) not in totals and group in (0,1) and len(counts)==24
            assert all(k <= min(n,observed) for n,k in zip(counts[:12],counts[12:]))
            assert counts[0] >= counts[1] and counts[2] >= counts[3] >= counts[4]
            assert counts[7] >= counts[8] and (not group or observed <= added)
            totals[stage,group] = counts
        else:
            assert kind=="plans"
            actor,*n=data
            assert len(n)==14 and (stage,actor) not in plans and actor in fixed
            assert n[0]>=n[3]+n[6] and n[0]>=n[1]>=n[4] and n[3]>=n[4] and n[6]>=n[7]
            assert n[7] == n[2]+n[5]+n[8]+(n[13]>0)
            plans[stage,actor] = n
    cold = single or boot["index"]
    cuts = {"open","end"} if cold else {"open","snapshot","end"}
    if recovery and not cold:
        cuts.add("recovery")
    assert set(links) == cuts
    assert len(samples)==len(boot["rows"]) and samples[0][0]==0
    assert len(phases)==len(periods)==(1 if cold else 3)
    assert set(totals)=={(stage,g) for stage in phases for g in (0,1)}
    assert set(plans)=={(stage,actor) for stage in phases for actor in fixed}
    assert all(phases[k][0] <= stamp <= periods[k][0] for k,stamp,*_ in samples)
    assert all(a[0]<=b[0] and a[1]<b[1] and a[2]<=b[2] for a,b in zip(samples,samples[1:]))
    for stage in phases:
        for group in range(2):
            # Reconcile sampled presence, eligibility and their intersection independently.
            assert totals[stage,group][9:12] == [sum(r[j+6*group] for r in samples if r[0]==stage) for j in (7,8,9)]
    return dict(links=links, phases=phases, periods=periods, totals=totals, plans=plans, samples=samples)


def verify(arm):
    import owner_world, check_save_town
    assert arm["args"]["label"] in saves.CROWDS and arm["target"]==400
    assert arm["saveSeriesClosed"] and arm["sourceUnchanged"]
    info=arm["input"]
    assert info["pin"]==owner_world.PIN and info["native"]==owner_world.TOTALS and info["chat"]==0
    assert arm["worldBefore"]=={"Saves/"+k:v for k,v in info["projection"].items()}
    assert arm["worldBefore"]==arm["legacy"] and len(arm["admission"])==4
    for key, pair in arm["admission"].items():
        assert key in ("Population","HomeQuotas","Places","Settlements") and pair[0]!=pair[1]
    t, series=check_save_town.check_arm(arm)
    boot,cold=arm["boots"]
    roster=check_save_town.people(boot,"last",400)
    added = 633 if arm["args"]["label"] in saves.EXPANDED else 0
    warm, read = facts(boot,roster,added),facts(cold,roster,added)
    if added:
        compare_groups((boot,cold))
        warm["turns"] = priority_rows(boot, warm)
        read["turns"] = priority_rows(cold, read)
    assert warm["links"]["snapshot"]==read["links"]["open"]
    assert warm["phases"][1][0] < series[0]["start"] and series[15]["idle"] <= warm["phases"][2][0] < series[16]["start"]
    return t,series,warm,read



def priority_rows(boot, trace):
    data = {}
    expected = [(k,g) for k in trace["phases"] for g in (0,1)]
    records = [list(map(int,x.split("\t"))) for x in boot["turnWait"]]
    assert [tuple(v[:2]) for v in records]==expected
    previous = [0,0]
    for k,g,prior,new,held,served,cancelled,left,oldest,median,p95,worst in records:
        requested,granted = trace["totals"][k,g][3:5]
        assert prior==previous[g] and prior+new==served+cancelled+left
        assert new <= requested-granted and served<=granted
        assert 0<=median<=p95<=worst and (served or not worst) and (left or not oldest)
        previous[g] = left
        data[k,g] = [prior,new,held,served,cancelled,left,oldest,median,p95,worst]
    return data


def expected_cohort():
    # Compare the actual 32-row allocation to a fractional, independently calculated quantile table.
    # Persistent test inputs are anonymous and the original workbook is never needed to run the study.
    from fractions import Fraction
    source = Path(__file__).with_name("Growth.cs.txt").read_text(encoding="utf-8")
    table = "\n".join(line for line in source.splitlines() if "(int)SkillName." in line)
    assert hashlib.sha256(table.encode()).hexdigest()=="ae485e510b80eab4a52d86f1b462cbaa53840420c4f21b96bd605cdd961aad35"
    rows = re.findall(r"^ +\{ (\d+), \(int\)SkillName\.(\w+), \(int\)SkillName\.(\w+), ([\d, ]+) \},$",source,re.M)
    assert len(rows)==32
    result, limited = [], 0
    for pair in range(14):
        per_pair = sum(i%14==pair for i in range(633))
        cumulative = 0
        variants = list(v for i, main, support, v in rows if int(i)==pair)
        assert variants
        for fields in variants:
            pool, count, strength, dex, intel, skill, secondary, style = map(int,fields.split(", "))
            assert 0<count<=pool and 0<min(strength,dex,intel) and 500<=skill<=1000
            assert (500<=secondary<=1000 or (pair==9 and secondary==0)) and 0<=style<=2
            raw = [strength,dex,intel]
            stats = raw if sum(raw) <= 250 else [v*250//sum(raw) for v in raw]
            assert min(stats)>=10 and sum(stats)<=250
            result.append(sum(Fraction(cumulative,pool)<=Fraction(2*i+1,2*per_pair)<Fraction(cumulative+count,pool)
                              for i in range(per_pair)))
            if raw!=stats:
                limited += result[-1]
            cumulative+=count
        assert cumulative==pool
    assert sum(result)==633 and min(result)>0 and limited==25
    return result


def compare_groups(boots, *, recovery=False):
    observations = [line.split("\t") for cut in boots for line in cut["growth"]]
    expected = ["open","snapshot","end","open","end"]
    if recovery:
        expected.insert(1,"recovery")
    assert [row[0] for row in observations]==expected
    assert all(row[1:] == observations[0][1:] for row in observations)
    first = observations[0]
    assert first[1]=="633" and int(first[2])>=633*5 and re.fullmatch("[0-9A-F]{64}",first[3])
    assert list(map(int,first[4:]))==expected_cohort()


def growth_controls():
    groups = expected_cohort()
    first = ["633","4544","D"*64,*map(str,groups)]
    lines = ["\t".join([label,*first]) for label in ("open","snapshot","end","open","end")]
    def check(s):
        compare_groups([{"growth":s[:3]},{"growth":s[3:]}])
    check(lines)
    tried=0
    for index,field in [(i,k) for i in range(5) for k in (1,2,3,5)]:
        edited=lines.copy()
        row=edited[index].split("\t")
        row[field]="A"*64 if field==3 else "0"
        edited[index]="\t".join(row)
        try:
            check(edited)
        except AssertionError:
            tried+=1
        else:
            raise AssertionError((index,field))
    assert tried==20
    print("32 groups, 633 new originals and 20 contradictory summaries checked.")


def controls():
    growth_controls()
    import copy
    from collections import Counter
    import check_save_town
    root=Path(__file__).resolve().parents[2]
    data=root/"Data/Shardfolk"
    for stem, expected in (("Population",1),("HomeQuotas",6),("Places",11),("Settlements",1)):
        original=(data/(stem+".cfg")).read_bytes()
        old=original.decode("utf-8-sig").splitlines()
        new=placement(stem,original).decode().splitlines()
        assert len(new)==len(old) and sum(x!=y for x,y in zip(old,new))==expected
        if stem=="Places":
            assert all(a.split("|")[3:]==b.split("|")[3:] for a,b in zip(old,new))
        elif stem=="Settlements":
            assert [v for v in new if v.startswith("target|")]==["target|400"]
            assert Counter(v.split("|")[1] for v in new if v.startswith("town|"))=={
                "0":13,"1":16,"2":1,"3":1,"4":1,"5":2}
    def row(*parts):return "\t".join(map(str,parts))
    rows=[]
    for cut in ("open","end"):
        rows.append(row("links",cut,871,0,0,871,"A"*64,0,"B"*64))
    rows += [row("phase",0,12,0,2),row("sample",0,13,0,1,871,871,870,1,869,1,*([0]*6)),
             row("totals",0,0,869,*([1]*12),*([1]*12)),
             row("totals",0,1,0,*([0]*24)), row("plans",0,1,4,1,0,2,0,1,2,1,0,0,0,0,1,0),
             row("period",0,32,4,7,0)]
    rows[4]=row("totals",0,0,869,*([1]*10),869,1,*([1]*10),869,1)
    def test(lines):return facts(dict(index=1,rows=[dict(residents=1)],crowd=lines),{1})
    test(rows)
    for at,field,value in ((0,4,1),(0,5,870),(1,1,"open"),(2,4,0),(3,4,2),(3,7,400),(3,10,2),
                           (4,8,3),(4,7,0),(5,3,1),(6,2,2),(6,10,0),(7,2,8)):
        changed=copy.copy(rows)
        line=changed[at].split("\t")
        line[field]=str(value)
        changed[at]=row(*line)
        try:
            test(changed)
        except AssertionError:
            continue
        raise AssertionError((at,field))
    for old in (410,416,426):
        meta=json.loads(gzip.decompress((root/("docs/living-world/evidence/lw%d.json.gz"%old)).read_bytes()))
        timeline=check_save_town.compare(meta)[1][0]
        assert len(timeline["roster"])==25
        for entry in timeline["roster"]:
            events=[(p,k) for p,a,k in timeline["events"] if int(a)==entry["serial"]]
            counts=Counter(k for _,k in events)
            assert all(entry[v]==counts[k] for k,v in enumerate(loop_town.NOTICES) if k)
            assert entry["first"]==round(timeline["at"](next(p for p,k in events if k==1)),4)
    print("Placement ceilings, 13 contradictory censuses and 186 historical callbacks verified.")


if __name__ == "__main__":
    import check_save_town
    if sys.argv[1:]==["--verify-growth"]:
        check_save_town.preflight(saves.GROWTH_ARGS)
    elif sys.argv[1:]==["--verify-inputs"]:
        check_save_town.preflight(saves.CROWD_ARGS)
    elif sys.argv[1:]==["--controls"]:
        controls()
    elif sys.argv[1:] in (["--closed"],["--growth"]):
        label = saves.GROWTH_LABEL if sys.argv[1]=="--growth" else saves.CROWD_LABEL
        path=Path(__file__).resolve().parents[2]/("docs/living-world/evidence/"+label+".json.gz")
        raw=gzip.decompress(path.read_bytes())
        data=json.loads(raw)
        assert data["success"]
        t,m,run,cold=verify(data)
        print(hashlib.sha256(raw).hexdigest(), "residents",len(t["roster"]),"pairs",run["links"]["snapshot"][3::2])
        print("Think to activity, totals then distinct",run["totals"])
        check_save_town.show(t,m)
    else:
        raise SystemExit("Choose --verify-inputs, --verify-growth, --controls, --closed or --growth")
