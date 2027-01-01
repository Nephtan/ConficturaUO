"""Compare the last seven-suite source set to the candidate without running a shard."""
from collections import Counter, defaultdict
from pathlib import Path
from hashlib import sha256
import base64
import gzip
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile

from check_candidate import git, DATA, ROOT
from inventory import roslyn, framework
import candidate_image

ORIGINAL = "078fafbb1eb9e6c36cff2ad9633489b6d23c8994"
OLD = "5bcef1d5ebb1ca24d33be3979aa59bd5d56cfbcf"
HERE = Path(__file__).resolve().parent
SOURCE = HERE / "CandidateChanges.cs.txt"


def files(tree):
    out = {}
    for entry in git("ls-tree", "-rz", tree).split(b"\0"):
        if not entry:
            continue
        meta, name = entry.decode("utf-8").split("\t", 1)
        mode, kind, blob = meta.split()
        assert kind == "blob"
        out["Data/" + name] = blob
    return out


def contents(blobs):
    rows = "\n".join(blobs) + "\n"
    data = subprocess.check_output(["git","cat-file","--batch"], cwd=ROOT, timeout=90, input=rows.encode())
    stream = io.BytesIO(data)
    result = {}
    for blob in blobs:
        key, kind, size = stream.readline().decode().split()
        assert key == blob and kind == "blob"
        raw = stream.read(int(size))
        assert len(raw)==int(size) and stream.read(1)==b"\n"
        result[blob] = raw
    assert not stream.read(1)
    return result


def run(texts):
    # Parse committed source bytes as text. The only executable input is the small syntax reader.
    payload = bytearray()
    for i,(file,raw) in enumerate(texts):
        defines = "TRACE" if file.startswith("Data/System/Source/") else "Framework_2_0,x64"
        payload.extend(("%d\t%s\t" % (i,defines)).encode("ascii") + base64.b64encode(raw) + b"\n")
    with tempfile.TemporaryDirectory(dir=ROOT/"output",prefix="syntax-") as scratch:
        folder = Path(scratch)
        assert folder.resolve()==folder and folder.parent == ROOT/"output"
        flags = ["Microsoft.CodeAnalysis", "Microsoft.CodeAnalysis.CSharp", "System.Collections.Immutable",
                 "System.Reflection.Metadata", "System.Memory", "System.Runtime.CompilerServices.Unsafe"]
        for name in roslyn.glob("*.dll"):
            shutil.copyfile(name,folder/name.name)
        shutil.copyfile(roslyn/"csc.exe.config",folder/"Review.exe.config")
        shutil.copyfile(SOURCE,folder/"Review.cs")
        command = [str(roslyn/"csc.exe"),"/nologo","/noconfig","/platform:x64","/optimize+","/out:Review.exe",
                   "/langversion:latest","/reference:"+str(framework/"Facades/netstandard.dll")]
        command += ["/reference:"+r+".dll" for r in flags]
        command += ["/reference:"+str(framework/(n+".dll")) for n in ("System","System.Core")]
        subprocess.run(command+["Review.cs"],cwd=folder,check=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
        output = subprocess.check_output([str(folder/"Review.exe")],input=payload,cwd=folder,timeout=90,
                                         creationflags=subprocess.CREATE_NO_WINDOW).decode("utf-8-sig")
    result = []
    for row in output.splitlines():
        if row.startswith("begin\t"):
            assert int(row.split("\t")[1]) == len(result)
            result.append([])
        else:
            kind, start, end, type_name, info = row.split("\t")
            assert 0 < int(start) <= int(end)
            result[-1].append((kind, type_name, info, int(start), int(end)))
    assert len(result) == len(texts)
    return result


def changes(build=candidate_image.REVIEW):
    candidate_image.changes(build)
    assert __debug__ and git("rev-parse",ORIGINAL+":Data").decode().strip() == OLD
    if build in (candidate_image.SPEECH, candidate_image.RECOVERY):
        assert git("rev-parse","HEAD:Data").decode().strip() == build.tree
    assert not git("status","--porcelain","--untracked-files=all","--","Data")
    assert not git("diff","--name-only",ORIGINAL,build.commit,"--","tests","Spawns","Info/settings.xml",
                   "Info/colors.set","*.dll","scripts/Test-*.ps1","scripts/foundation_fixture_runner.py")
    before, after = files(OLD), files(build.tree)
    paths = sorted(p for p in before.keys()|after.keys() if before.get(p) != after.get(p))
    expected = {candidate_image.REVIEW:98, candidate_image.SPEECH:103, candidate_image.RECOVERY:123}
    assert len(paths)==expected[build] and [p for p in paths if not p.endswith(".cs")]==["Data/Scripts/Scripts.csproj"]
    assert not before.keys()-after.keys()
    source = [p for p in paths if p.endswith(".cs")]
    assert len(source) == len(paths)-1
    keys = [(i,p,side[p]) for p in source for i,side in enumerate((before,after)) if p in side]
    texts = contents(sorted(set(k for _,_,k in keys)))
    # The sidecar keeps its v0 declarations. The source of the service list has changed.
    path = "Data/Scripts/Custom/Shardfolk/ResidentStore.cs"
    def state(tree):
        content = texts[tree[path]].decode("utf-8-sig")
        assert "Check(state.Version == 0 " in content
        return content[content.index("namespace Server.Custom.Confictura.Shardfolk"):
                       content.index("internal static class ResidentStore")]
    old_call = "CharacterClone.Capture(result.Services, SavedUtc);"
    assert state(before).count(old_call) == 1
    assert state(before).replace(old_call, "CharacterClone.Capture(result.Services);") == state(after)
    rows = [defaultdict(list),defaultdict(list)]
    data = run([(path,texts[b]) for _,path,b in keys])
    for (side,path,blob), entries in zip(keys,data):
        rows[side][path] = entries
    return source, (before,after), rows

# Lexical order of direct calls. Conditional fields require the readers and cold controls as well.
LAYOUT = {
    "CharacterClone": ("base.Serialize(writer) writer.Write(1) writer.Write(Original) writer.Write(Fallen) "
                       "writer.Write((Item)Memorial) writer.Write(m_LiveBody) base.Deserialize(reader) "
                       "reader.ReadInt() reader.ReadMobile() reader.ReadBool() reader.ReadItem() reader.ReadInt()"),
    "DoubleTombstone": ("base.Serialize(writer) writer.Write(1) writer.Write((Mobile)m_Body) writer.Write(m_Owner) "
                        "writer.Write(m_Site) writer.Write(m_Facet) writer.Write(m_Until) writer.Write((Mobile)m_Resident) "
                        "writer.Write(m_Death) base.Deserialize(reader) reader.ReadInt() reader.ReadMobile() "
                        "reader.ReadString() reader.ReadPoint3D() reader.ReadMap() reader.ReadDateTime() "
                        "reader.ReadMobile() reader.ReadLong()"),
    "ResidentMobile": ("base.Serialize(writer) writer.Write((int)3) writer.Write(m_World) writer.Write(m_Profile) "
                       "writer.Write(m_Incarnation) writer.Write((byte)Opening) writer.Write(MemorialSerial) "
                       "PersonalKit.Write(writer,Kit) base.Deserialize(reader) reader.ReadInt() reader.ReadString() "
                       "reader.ReadString() reader.ReadString() reader.ReadByte() reader.ReadInt() PersonalKit.Read(reader,this)"),
    "PersonalKit": ("writer.Write(kit==null?-1:kit.m_Cost) writer.Write(kit.m_Pieces.Count) writer.Write(piece.Asset) "
                    "writer.Write(piece.Asset.GetType().FullName) writer.Write(piece.Units) writer.Write(piece.Cost) "
                    "reader.ReadInt() reader.ReadInt() reader.ReadItem() reader.ReadString() reader.ReadInt() reader.ReadInt()")
}


def check_layout(current):
    for name, expected in LAYOUT.items():
        entries, = [items for path,items in current.items() if Path(path).stem==name]
        calls = [v for k,t,v,_,_ in entries if k=="field"]
        assert calls == expected.split(), name
        if name != "PersonalKit":
            constructors = [v for k,t,v,_,_ in entries if k=="method" and t.endswith("."+name) and
                            v.startswith(".ctor(Serial) ")]
            assert len(constructors)==1, name


def index(entries):
    result = {}
    for kind,scope,value,start,end in entries:
        if kind == "method":
            signature,digest = value.rsplit(" ",1)
            key = scope+"."+signature
            assert key not in result
            result[key] = (digest,start,end)
    return result


def surface(source, images, pair, build=candidate_image.REVIEW):
    check_layout(pair[1])
    events = []
    for table in pair:
        events.append(Counter((path,k,t,v) for path,li in table.items()
                              for k,t,v,_,_ in li if k in ("register","event")))
    removed = sorted(r[-1] for r in (events[0]-events[1]).elements())
    added = sorted(r[-1] for r in (events[1]-events[0]).elements())
    assert removed == ["EventSink.Disconnected+=OnDisconnected"]
    assert added == ["Core.Slice+=ReportSave","Core.Slice-=ReportSave","World.SnapshotStatus+=ResidentStore.Status"]

    names = Counter()
    counts = Counter()
    sizes = Counter()
    diff = ["path\tbefore\tcandidate\tunchanged\tmodified\tremoved\tadded\totherRemoved\totherAdded\tchangedInterfaces"]
    for path in source:
        before, after = [index(t.get(path,[])) for t in pair]
        delta = Counter()
        notable = []
        for key in sorted(before.keys() | after.keys()):
            status = ("added" if key not in before else "removed" if key not in after else
                      "unchanged" if before[key][0] == after[key][0] else "modified")
            delta[status] += 1
            if status == "unchanged":
                continue
            method = key.split("(")[0].split(".")[-1]
            if method in ("Serialize","Deserialize","OnResponse","Initialize","Configure","OnSave","OnLoad","Save","Load"):
                names[method] += 1
                line = str(after[key][1]) if key in after else "-"
                notable.append(method+":"+line)
        counts.update(delta)
        assert path in pair[1] and (path in pair[0]) == (path in images[0])
        for k in ("type","register","event"):
            sizes[k] += sum(item[0]==k for item in pair[1][path])
        old, new = [Counter((t,v) for k,t,v,_,_ in tab.get(path,[]) if k=="member") for tab in pair]
        other = [str(sum((old-new).values())), str(sum((new-old).values()))]
        assert delta["added"] or delta["modified"] or delta["removed"] or old != new
        diff.append("\t".join([path,images[0].get(path,"-"),images[1][path]] +
                    [str(delta[k]) for k in ("unchanged","modified","removed","added")] +
                    other + [",".join(notable) or "-"]))
    if build == candidate_image.RECOVERY:
        assert names==dict(Serialize=3,Deserialize=4,OnResponse=6,Initialize=2,Configure=1,Save=3)
        assert sizes==dict(type=443,register=85,event=35)
        for name, size in (("PlayerMobile",263),("Corpse",59)):
            path, = [p for p in source if Path(p).stem==name]
            before, after = ([v for k,t,v,_,_ in tab[path] if k=="field"] for tab in pair)
            assert before==after and len(after)==size
    else:
        assert names==dict(Serialize=3,Deserialize=3,OnResponse=2,Initialize=2,Configure=1,Save=3)
        assert sizes==(dict(type=376,register=74,event=29) if build==candidate_image.SPEECH else
                       dict(type=359,register=73,event=29))
    return ("\n".join(diff)+"\n").encode(), dict(counts), dict(sizes)


def controls(pair):
    edited = dict(pair[1])
    tried = 0
    for name in LAYOUT:
        path, = [p for p in edited if Path(p).stem==name]
        original = edited[path]
        i = next(i for i,r in enumerate(original) if r[0]=="field" and r[2].startswith("reader.Read"))
        j = next(j for j,r in enumerate(original) if j>i and r[0]=="field" and r[2]!=original[i][2])
        for bad in (original[:i]+original[i+1:],original.copy()):
            if len(bad)==len(original):
                bad[i],bad[j]=bad[j],bad[i]
            edited[path] = bad
            try:
                check_layout(edited)
            except AssertionError:
                tried += 1
            else:
                raise AssertionError("Missed changed read order")
        edited[path] = original
    return tried


def revised(table):
    import check_hearing
    def rows(raw):
        lines = raw.decode("utf8").splitlines()[1:]
        result = {line.split("\t",1)[0]:line for line in lines}
        assert len(result)==len(lines)
        return result
    old = rows((ROOT/"docs/living-world/evidence/m4-170-changes.tsv").read_bytes())
    new = rows(table)
    assert len(old)==97 and len(new)==102 and old.keys() <= new.keys()
    assert {p for p in new if new[p]!=old.get(p)} == check_hearing.CHANGED


def recovery(table):
    build = candidate_image.RECOVERY
    folder = ROOT/"docs/living-world/evidence"
    def by_file(lines):
        return {s.split("\t",1)[0]:s for s in lines[1:]}
    old = by_file((folder/"m4-185-changes.tsv").read_text("utf-8").splitlines())
    now = by_file(table.decode().splitlines())
    updated = set(candidate_image.inputs(build)[0]["updatedScripts"])
    assert len(old)==102 and len(now)==122 and old.keys() <= now.keys()
    assert {p for p,v in now.items() if old.get(p)!=v} == updated

    # Keep failed history visible and distinguish same executable from same game tree.
    gaps = {}
    for n, count in ((438,48),(440,47),(441,46),(442,44),(443,16),(444,3),(445,1),(446,0),(447,0),(448,0)):
        label = "lw%d" % n
        raw = gzip.decompress((folder/(label+".json.gz")).read_bytes())
        record = json.loads(raw)
        assert record["args"]["label"]==label and record["success"]==(n!=444) and not record["edits"]
        assert record["source"]==record["head"] and re.fullmatch(r"[0-9a-f]{40}",record["source"])
        tree = git("rev-parse",record["source"]+":Data").decode().strip()
        assert tree==record["dataTree"]
        diff = git("diff","--no-renames","--name-only",tree,build.tree).decode().splitlines()
        assert len(diff)==count and {"Data/"+p for p in diff}<=updated
        assert (record["exe"]==candidate_image.SHA)==(n not in (440,441,443))
        gaps[label] = count
    return gaps


def earlier(build=candidate_image.REVIEW):
    # Compare source trees before the per-visit instrumentation. Never infer runtime coverage from a match.
    counts = {}
    folder = ROOT / "docs/living-world/evidence"
    extra = {Path(p).stem for p in git("diff","--no-renames","--name-only",DATA,build.tree).decode().splitlines()}
    sizes = (79,63,48,47,18,18,11,11,11,8,8) if build==candidate_image.SPEECH else (73,57,42,41,11,11,4,4,4,0,0)
    for n, expected in zip((382,389,395,397,407,414,418,420,421,429,432),sizes,strict=True):
        label = "lw%d" % n
        data = gzip.decompress((folder/(label+".json.gz")).read_bytes())
        record = json.loads(data)
        assert record["success"] and record["args"]["label"] == label and not record["edits"]
        assert record["source"] == record["head"] and re.fullmatch(r"[0-9a-f]{40}",record["source"])
        tree = git("rev-parse",record["source"]+":Data").decode().strip()
        assert record["dataTree"]==tree
        diffs = git("diff","--no-renames","--name-only",tree,build.tree).decode().splitlines()
        changed = {Path(name).stem for name in diffs}
        assert len(diffs)==expected
        assert "CharacterClone" not in changed
        if n>=395:
            assert "DoubleTombstone" not in changed
        if n>=407:
            assert not changed.intersection(LAYOUT)
        if n in (418,420,421):
            assert changed == {"ParallelSaveStrategy","SequentialFileWriter","DailyLife","CompanionLife"} | extra
        counts[label] = len(diffs)
    return counts


if __name__ == "__main__":
    modes = {(): (candidate_image.REVIEW,170), ("--speech",): (candidate_image.SPEECH,185),
             ("--recovery",): (candidate_image.RECOVERY,205)}
    key = tuple(sys.argv[1:-1] if sys.argv[-1]=="--table" else sys.argv[1:])
    if not __debug__ or key not in modes:
        raise SystemExit("Optional --speech or --recovery and optional --table")
    build, number = modes[key]
    register = "m4-%d-changes.tsv" % number
    paths, blobs, rows = changes(build)
    table, methods, totals = surface(paths,blobs,rows,build)
    assert controls(rows)==8
    if build==candidate_image.SPEECH:
        revised(table)
    prior = recovery(table) if build==candidate_image.RECOVERY else earlier(build)
    if "--table" in sys.argv:
        sys.stdout.buffer.write(table)
    else:
        assert table == (ROOT/"docs/living-world/evidence"/register).read_bytes().replace(b"\r\n",b"\n")
        print(OLD,build.tree,len(paths),"C# paths",sha256(table).hexdigest())
        print(methods,totals,"8 exclusions")
        print("Changed Data paths since source snapshots",prior)
