"""Read-only source comparison for the selected private build. Never start the shard."""
from collections import Counter
import json
from pathlib import Path
import shutil
import sys
import zipfile

import candidate_image as image
import inventory
import lab
import release_paths as paths

ARCHIVE = "bcaacd218e6cdbd54991bb184aa85a86da78ecb1284d6030b1edd6be1a461f4e"
PRIOR = image.RECOVERY.commit
CURRENT = image.ROSTER.commit
OUTPUT = paths.EVIDENCE / "m4-231-delta.json"
STORIES = ("07/party-spoils-ef8", "11/road-crowd-ef9", "11/road-reload-eg0",
           "11/britain-watch-eg5", "11/britain-watch-eg9", "11/britain-memory-eh0",
           "10/eh2-voice", "10/eh3-voice", "10/eh4-voice")
PARTY = {"CompanionCombat":"JoinedFight", "CompanionFormation":"Approach",
         "CompanionParty":"AskForRoom", "CompanionStance":"TravelTogether",
         "Acquaintance":"Arrival"}
SAMPLE = ("BaseCreature", "CompanionGrowth", "Corpse", "HuntChoice", "ResidentDefense",
          "BaseSubChampion", "LordBlackThornBot", "InvasionSite", "InvasionSites",
          "Party", "BaseWeapon", "ResidentMobile", "InvasionWave", "TownGuards",
          "GuardedRegion", "Behavior", "HuntRound", "RoadDanger", "DungeonRoad",
          "ResidentPortal", "ResidentLoss", "DialogueProvider", "CharacterClone",
          "SpellHelper", "Notoriety", "Mobile", "BaseHealer", "PlayerMobile",
          "StallOrder", "BuilderWork", "LocalTalk", "WorkshopOrders", "TownTrade",
          "WorkGear", "DailyLife", "OmniAI Core", "XmlQuest")
FAMILIES = set(PARTY) | set(SAMPLE)
INV = {"Initialize","Configure","Serialize","Deserialize","OnResponse","Save","Load","OnSave","OnLoad"}


def history():
    src = paths.EARLY / "07/checkpoint-bcaacd218e6c.json"
    assert image.digest(src.read_bytes()) == "a073ec94800fab5fcd0448b04201826237cb1f2a511ead42bd64a44067bb62ea"
    records, checked = {}, {}
    for case in STORIES:
        item, (file, names) = paths.retained(case, {ARCHIVE[:12]:src}, checked)
        assert item["revision"] == ARCHIVE and item["sessions"] > 0
        records[case] = dict(sha256=item["sha256"], sessions=item["sessions"])
    assert len(checked) == 1
    files = {}
    with zipfile.ZipFile(file) as z:
        for name, pin in names.items():
            if name.endswith(".cs") and Path(name).stem in FAMILIES:
                raw = z.read("TestShard/"+name)
                assert image.digest(raw) == pin
                files[name] = raw
    assert len(files) == len(FAMILIES) and {Path(k).stem for k in files} == FAMILIES
    return dict(candidate=ARCHIVE, cases=records, archive=item["archive"], checkpoint=item["record"]), files


def packages():
    before = image.RECOVERY
    after = image.ROSTER
    first, exe, config = image.inputs(before)
    last, actual, settings = image.inputs(after)
    assert (actual, settings) == (exe, config)
    assert lab.git("rev-parse", "HEAD:Data") == after.tree
    assert lab.git("diff","--name-only",PRIOR,CURRENT,"--","Data").splitlines() == sorted(image.ROSTER_PATHS)
    with zipfile.ZipFile(before.local) as a, zipfile.ZipFile(after.local) as b:
        assert sorted(a.namelist()) == sorted(b.namelist())
        changed = {p for p in a.namelist() if a.read(p) != b.read(p)}
        assert changed == image.ROSTER_PATHS | {image.source.CSV}
        assert len(a.namelist()) == 611
        direct = paths.objects((tag,n) for tag in (PRIOR,CURRENT) for n in image.ROSTER_PATHS)
        for src, payload in ((PRIOR,a), (CURRENT,b)):
            for filename in image.ROSTER_PATHS:
                assert paths.lines(payload.read(filename)) == paths.lines(direct[src,filename][1])
    controls = json.loads((paths.EVIDENCE/"m4-220-controls.json").read_bytes())
    for label, result, expected in (("Original",first,1),("Fixed",last,0)):
        case = controls[label]
        assert case["exit"] == 0 and case["lines"][0].endswith(result["commit"]+" "+result["scripts"]["sha256"])
        assert "valid follow=1 extra after disconnect=%d roster=0 left=1"%expected in case["lines"]
        for title in ("guard","during","combat","arrival","yield"):
            assert sum(s.startswith(title+" invalidated="+str(bool(expected))+" ") for s in case["lines"]) == 1
    return dict(first=before.archive, selected=after.archive, executable=image.SHA,
                unchangedEntries=611-len(changed), changed=sorted(changed))


def parse(blobs):
    # The same compiler and tokens as inv08. Remove only the nine-name filter
    # in a temporary copy, so ordinary party methods are included too.
    tool = (lab.here/"MethodSites.cs.txt").read_text(encoding="utf8")
    assert image.digest(tool.encode()) == "66c833dafb60bc19cadd0eae7b3f0ec59e1f56551e8f7a1390fba834f884d721"
    a, b = tool.index("switch (name)"), tool.index("string arguments =")
    tool = tool[:a] + tool[b:]
    listing = {}
    with lab.exclusive():
        work = lab.stage
        env = lab.environment(work)
        (work/"MethodSites.cs").write_text(tool,encoding="utf8")
        material = {}
        for (rev, name), data in sorted(blobs.items()):
            key = image.digest(data)
            listing[rev,name] = key
            material[key] = data
        for key, data in material.items():
            (work/key).write_bytes(data)
        (work/"inputs.tsv").write_bytes("".join("\t".join([rev,p,h])+"\n"
                                        for (rev,p),h in listing.items()).encode())
        for dll in inventory.roslyn.glob("*.dll"):
            shutil.copyfile(dll, work/dll.name)
        shutil.copyfile(inventory.roslyn/"csc.exe.config", work/"MethodSites.exe.config")
        refs = ("Microsoft.CodeAnalysis","Microsoft.CodeAnalysis.CSharp","System.Collections.Immutable",
                "System.Reflection.Metadata","System.Memory","System.Runtime.CompilerServices.Unsafe")
        lab.command([str(inventory.roslyn/"csc.exe"), "/nologo", "/platform:x64", "/optimize+",
                     "/out:MethodSites.exe", "/reference:"+str(inventory.framework/"Facades/netstandard.dll")]
                    + ["/reference:"+r+".dll" for r in refs] + ["MethodSites.cs"], "build.log", env)
        lab.command([str(work/"MethodSites.exe")], "methods.log", env)
        rows = (work/"methods.tsv").read_text(encoding="utf8").splitlines()
    found = {}
    for line in rows:
        tag, path, h, kind, *rest = line.split("\t")
        key = tag,path
        assert listing[key] == h
        if kind=="tree":
            assert key not in found and not rest
            found[key] = {}
        else:
            signature, start, end, digest = rest
            found[key].setdefault(signature,[]).append((digest,int(start),int(end)))
    assert set(found) == set(blobs)
    return found


def changes(a, b):
    def tokens(group, name):
        return Counter(row[0] for row in group.get(name,()))
    return sorted(k for k in a.keys() | b.keys() if tokens(a,k) != tokens(b,k))


def single(methods, name):
    [(h,x,y)] = methods[name]
    return dict(tokens=h,start=x,end=y)


def without(raw, scope):
    lines = paths.lines(raw).splitlines(keepends=True)
    return lines[:scope["start"]-1]+lines[scope["end"]:]


def inspect():
    lab.preflight()
    versions = packages()
    ref, old = history()
    source = paths.objects([(CURRENT,p) for p in old]+[(PRIOR,p) for p in image.ROSTER_PATHS])
    assert len(source) == len(old)+len(PARTY)
    blobs = {k:v for k,(_,v) in source.items()}
    blobs.update({(ARCHIVE,p):v for p,v in old.items()})
    found = parse(blobs)
    effects = {}
    for name in sorted(image.ROSTER_PATHS):
        prior, now = found[PRIOR,name],found[CURRENT,name]
        [target] = changes(prior, now)
        focus = PARTY[Path(name).stem]
        assert target.split("::")[1].startswith(focus+"(") and focus not in INV
        a, b = single(prior,target),single(now,target)
        assert without(blobs[PRIOR,name],a) == without(blobs[CURRENT,name],b)
        effects[name] = dict(signature=target, previous=a, current=b)
    # The only files which could affect inv08 had one ordinary edit each.
    # Match the filtered token sets, including multiplicity and methods that
    # were unchanged in inv08. No source-level equality is gameplay credit.
    from gzip import decompress
    register = decompress((paths.EVIDENCE/paths.methods.NAME).read_bytes())
    assert image.digest(register) == paths.METHODS
    names = Counter()
    for line in register.decode().splitlines():
        row = line.split("\t")
        if len(row) == 8 and row[0] == PRIOR[:8] and row[1] in effects:
            names[row[1],row[4],row[7]] += 1
    assert names == Counter((p,sig,h) for p in effects for sig,marks in found[CURRENT,p].items()
                            if sig.split("::")[1].split("(")[0] in INV for h,_,_ in marks)
    sites = {row[1] for row in paths.keys() if row[2] and row[0] in effects}
    assert len(sites)==2 and sites <= {sig for _,sig,_ in names}
    # Died is the solo hunt path. Its changed constructor call now binds
    # the source spawner serial. Never classify that method as identical.
    solo = {}
    comparison = {}
    named = {"CompanionGrowth":("ShareRemains","Teaches"), "CompanionCombat":("Uncontested","Bound"),
             "HuntChoice":("Ordinary",), "BaseCreature":("GetLootingRights","OnDeath"),
             "Corpse":("CheckLoot",), "BaseSubChampion":("OnDeath",)}
    continuity = {}
    for path in sorted(old):
        a,b = found[ARCHIVE,path], found[CURRENT,path]
        changed = changes(a,b)
        if Path(path).stem=="HuntRound":
            [died] = [s for s in changed if "::Died(" in s]
            def body(revision, group):
                cut = single(group, died)
                return paths.lines(blobs[revision,path]).splitlines()[cut["start"]-1:cut["end"]]
            old_call = "new HuntLoot(hunter, fight.m_Profile, remains);"
            new_call = "new HuntLoot(hunter, fight.m_Profile, remains, fight.m_Source.Serial);"
            previous = "\n".join(body(ARCHIVE,a))
            assert previous.count(old_call)==1 and previous.replace(old_call,new_call)=="\n".join(body(CURRENT,b))
            solo = dict(previous=single(a,died), current=single(b,died), signature=died, call=new_call)
        for method in named.get(Path(path).stem, ()):
            [name] = [sig for sig in a if sig.split("::")[1].startswith(method+"(")]
            prior, now = single(a,name),single(b,name)
            assert prior["tokens"] == now["tokens"], name
            continuity[name] = dict(path=path, previous=prior, current=now)
        comparison[path] = dict(sameSource=paths.lines(old[path])==paths.lines(blobs[CURRENT,path]),
                                sameSignatures=len((a.keys() & b.keys()) - set(changed)),
                                old=image.digest(old[path]), current=source[CURRENT,path][0],
                                changed=changed)
    assert len(continuity)==sum(map(len,named.values()))
    return dict(identity=versions, archive=ref, fromRevision=PRIOR, toRevision=CURRENT,
                party=effects, siteCount=sum(names.values()), inheritedSites=sorted(sites),
                storyFiles=comparison, census=paths.METHODS, sameMethods=continuity, soloHunt=solo)



def rights():
    cases = json.loads(paths.name_of(STORIES[0]).read_text("utf-8-sig"))["cases"]
    expected = {"single":(1,1), "contest":(2,2), "company":(1,2), "away":(0,0),
                "edge":(1,2), "pet":(1,2), "excluded":(0,0), "wounded":(1,0)}
    assert cases.keys()==expected.keys()
    outcomes = {}
    for key, (owner, holder) in expected.items():
        record = cases[key]
        start, end = (record[s][-1].split(",") for s in ("corpse","final"))
        assert start[:4]==end[:4] and start[3]==(str(owner)+";" if owner else "")
        assert start[8] == end[8] and start[11]==start[0] and end[11]==(str(holder) if holder else start[0])
        assert (record["takenAt"] is not None)==bool(holder)
        outcomes[key] = dict(listed=owner or None, finalHolder=holder or None)
    assert cases["contest"]["lethal"][-1].split(",")[-1]=="4:193:False;2:150:False;"
    roads = {}
    for case, recovery in zip(STORIES[1:3], ("Gold","ThighBoots"), strict=True):
        evidence = json.loads(paths.name_of(case).read_text("utf-8-sig"))
        rows = evidence["items"]
        first, last = rows[0],rows[-1]
        assert first[6]=="513;" and first[4]=="542" and last[6]=="521;" and last[4]=="521"
        assert first[2]!=last[2] and first[3]!=last[3]
        def objects(row):
            return [v.split(":") for v in row[13].split(";") if v]
        [item] = [v for v in objects(last) if v[4]=="521"]
        assert item[1]==recovery and item[-1]=="False"
        assert any(v[:3]==item[:3] and v[4]==last[3] for row in rows if row[3]==last[3] for v in objects(row))
        roads[case] = dict(item=recovery, units=int(item[2]), holder=int(item[4]))
    return dict(cases=outcomes, roads=roads)


def britain():
    # The changed invasion controller calls native creatures with their own death overrides.
    # Count the actual types on this street and separate automatic reputation from loot.
    import re
    root = "Data/Scripts/Custom/Invasion System/"
    waves = root+"InvasionSites.cs"
    combat = root+"Add Ins/Metal Assemblies/ASSEMBLY/"
    classes = {"MechGargoyle":"MechGargoyle", "Overseer":"Overseer", "IronDragon":"IronDragon",
               "RunicGolemInvader":"runicGolem", "MetalDaemon":"MetalDaemon"}
    files = [combat+n+".cs" for n in [*classes.values(),"BaseAssembly"]]
    keys = paths.objects([(CURRENT,waves)] + [(rev,p) for p in files for rev in (image.BASE,CURRENT)])
    for path in files:
        assert keys[image.BASE,path] == keys[CURRENT,path]
    for name,stem in classes.items():
        assert ("class "+name+" : BaseAssembly") in paths.lines(keys[CURRENT,combat+stem+".cs"][1])
    block = paths.lines(keys[CURRENT,waves][1]).split("sites[14] = ")[1].split("sites[15] = ")[0]
    assert "the City of Britain" in block
    roster = Counter()
    for count, role in re.findall(r'new Order\((\d+),[\d, ]+"(\w+)"\)',block):
        roster[role]+=int(count)
    assert sum(roster.values()) == 69 and set(roster)==set(classes)|{"LordBlackThornBot"}
    assert roster["LordBlackThornBot"]==1
    from gzip import decompress
    rows = []
    for visit, sha, count in ((469,"1869eb79d5b12b645d6d8ca59338b8e5d17b590a30c2526c6b0712caa4cba528",3),
                              (470,"ee3915e73403b750e60e5b9fc4673068debfb4a680d4e2cff0eb3f6ce93f1773",1)):
        data = decompress((paths.EVIDENCE/("lw%d.json.gz"%visit)).read_bytes())
        assert image.digest(data) == sha
        log = json.loads(data)
        assert log["candidate"] == image.ROSTER.archive and len(log["boots"])==count
        for boot in log["boots"]:
            assert boot["voices"]
            rows.extend(row for row in boot["voices"] if row.startswith("killed\t"))
    assert not rows
    return dict(orders=roster, inherited={path:keys[CURRENT,path][0] for path in files},
                source="InvasionSites.cs settlement 14", recordedDeaths=bool(rows))


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--record"],["--check"]):
        raise SystemExit("use --check with assertions enabled")
    record = inspect()
    record["earlierLoot"] = rights()
    record["street"] = britain()
    data = image.encoded(record)
    if sys.argv[1:] == ["--record"]:
        with OUTPUT.open("xb") as stream:
            stream.write(data)
    assert OUTPUT.read_bytes().replace(b"\r\n",b"\n")==data
    files = record["storyFiles"].values()
    print("inherited",len(files),"same files",sum(row["sameSource"] for row in files),
          "matching method keys",sum(row["sameSignatures"] for row in files),
          "other method keys",sum(len(row["changed"]) for row in files))
    print("five targeted methods, both filtered sites unchanged, eight earlier rights cases, two road transfers")
    print("source comparison only", image.digest(data))
