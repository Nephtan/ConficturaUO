"""Freeze or recheck the local x64 change archive. No installation or server invocation."""
from collections import Counter
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile

import check_candidate as source
import lab

BASE = "4a549cf5dc08db817eb39f424c0ec8e9baabe149"
COMMIT = "c6e980fa7caac25fb544c01de64fdd2b08cce6a0"
ARCHIVE = "83c3efcfa38ce32e5d689bfc90002d1e2802550ef7bfaf6d977d3c40917f003d"
PROGRAM = "ConficturaServer.exe"
CONFIG = PROGRAM + ".config"
LOCAL = lab.scratch/"candidate-40fbd254-x64.zip"
RECORD = source.ROOT/"docs/living-world/evidence/m4-172-x64.json"
STEMS = ("Data/Scripts", "Data/System/Source", "Data/Shardfolk")
SHA = "ac95bf896a94f04661faa0a8c6c620e88a1fda7f60a151449c29c721c080d0c2"


def digest(data):
    return sha256(data).hexdigest()


def encoded(record):
    return (json.dumps(record, indent=2, sort_keys=True)+"\n").encode("ascii")


def inventory(blobs):
    entries = {name:digest(value) for name,value in blobs.items()}
    return dict(files=len(entries), bytes=sum(map(len,blobs.values())), sha256=digest(encoded(entries)))


def regular(path):
    s = path.lstat()
    assert path.resolve()==path and stat.S_ISREG(s.st_mode) and s.st_nlink == 1
    assert not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return s.st_size


def changes():
    git = source.git
    # The base supplies all unchanged files, including map data, assembly references and libraries.
    assert git("rev-parse",COMMIT+":Data").decode().strip()==source.DATA
    fixed = ["Data", "Spawns", "Info", "*.dll", PROGRAM, CONFIG, source.CSV]
    assert not git("diff","--name-only",COMMIT,"HEAD","--",*fixed)
    assert not git("status","--porcelain","--untracked-files=all","--",*fixed)
    paths = git("diff","-z","--no-renames","--name-status",BASE,COMMIT,"--",*fixed[:-3],CONFIG).decode().split("\0")
    assert paths.pop()=="" and len(paths)==2*602
    changes = dict(zip(paths[1::2],paths[::2],strict=True))
    assert Counter(changes.values())=={"A":141,"M":461}
    assert all(k.startswith(tuple(s+"/" for s in STEMS)) for k in changes)
    return changes


def tree(rev):
    stems = ["Data/Scripts", "Data/System/Source", "Data/TurnBasedCombat",
             "Data/System/CFG/Assemblies.cfg", CONFIG, "*.dll"]
    if rev == COMMIT:
        stems.append("Data/Shardfolk")
    raw = source.git("archive","--format=zip","-0",rev,*stems)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = {p.filename:z.read(p) for p in z.infolist() if not p.is_dir()}
        assert len(files)==sum(not p.is_dir() for p in z.infolist())
        return files


def assemble():
    differences = changes()
    stock = tree(BASE)
    current = tree(COMMIT)
    assert not stock.keys()-current.keys()
    assert {p: ("A" if p not in stock else "M") for p,v in current.items() if stock.get(p)!=v}==differences
    registry = source.git("show",COMMIT+":"+source.CSV)
    assert digest(registry)=="0a2656a2b07dbde083026dd1ac23031f1aba693ce6e75cc7687518af78e19900"
    selected = {k:v for k,v in current.items() if k.startswith(("Data/Scripts/", "Data/System/Source/"))
                and k.endswith((".cs",".csproj",".config",".ico"))}
    source.analyze(selected,registry)
    linked = source.compare(selected)
    assert digest(current[CONFIG])==linked["config"]==digest(current["Data/System/Source/app.config"])
    libs = {k:digest(v) for k,v in current.items() if k.endswith(".dll") and "/" not in k}
    assert libs == linked["dependencies"] and len(libs)==4
    assert current["Data/Shardfolk/Population.cfg"].strip()==b"32"
    assert b"target|0" in current["Data/Shardfolk/Settlements.cfg"].splitlines()
    exe = lab.scratch/"lw432.exe"
    assert 0 < regular(exe) < 4*lab.MiB
    code = exe.read_bytes()
    assert digest(code)==SHA==linked["exe"] and source.image(code,"x64")
    payload = {name:current[name] for name in differences}
    payload.update({PROGRAM:code,CONFIG:current[CONFIG],source.CSV:registry})
    assert len(payload)==len({p.casefold() for p in payload})==605
    # Reconstruct every staged byte in the source scope before relying on the delta.
    restored = dict(stock)
    restored.update(payload)
    assert restored == dict(current,**{PROGRAM:code,source.CSV:registry})
    evidence = dict(base=BASE,commit=COMMIT,data=source.DATA,architecture="Release|x64",exe=SHA,
                    config=linked["config"],dependencies=libs,core=linked["coreInputs"],
                    linkedEvidence=source.ARTIFACTS[432],register=digest(registry),
                    changed=Counter(differences.values()),package=inventory(payload),
                    candidate=inventory(restored),baseline=inventory(stock),
                    scripts=inventory({p:v for p,v in current.items() if p.startswith("Data/Scripts/")
                                       and p.endswith(".cs")}))
    return payload,evidence


def pack(payload):
    out = io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for name in sorted(payload):
            parts = PurePosixPath(name).parts
            assert parts and not Path(name).anchor and "\\" not in name and ".." not in parts
            assert not set(p.lower() for p in parts).intersection(
                ("saves","shardfolkstate","backups","accounts","chatbeta8","_lw","logs","bin","obj","info"))
            z.writestr(zipfile.ZipInfo(name),payload[name],compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return out.getvalue()


def matches(raw, payload):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert z.namelist()==sorted(payload)
        for item in z.infolist():
            expected = payload[item.filename]
            assert item.file_size==len(expected) and z.read(item)==expected


def inputs():
    # Only the read-back archive can supply the candidate program, never an arbitrary local build.
    assert regular(RECORD)<64*1024
    record = json.loads(RECORD.read_bytes())
    assert record["commit"]==COMMIT and record["data"]==source.DATA and record["exe"]==SHA
    assert regular(LOCAL)==record["size"]<32*lab.MiB
    raw = LOCAL.read_bytes()
    assert digest(raw)==record["zip"]==ARCHIVE
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(set(z.namelist()))==len(z.namelist())==605
        exe,configuration = z.read(PROGRAM),z.read(CONFIG)
    assert digest(exe)==SHA and source.image(exe,"x64") and digest(configuration)==record["config"]
    return record,exe,configuration


def controls(data, payload):
    # Change expected bytes and membership in memory. Never write a broken stage.
    for name in (source.CSV, "Data/Shardfolk/Population.cfg", PROGRAM, CONFIG):
        for drop in (False, True):
            wrong = payload.copy()
            if drop:
                del wrong[name]
            else:
                wrong[name] = bytes([wrong[name][0]^1])+wrong[name][1:]
            try:
                matches(data, wrong)
            except AssertionError:
                continue
            raise AssertionError("Changed package was accepted")
    print("8 omitted or changed input controls")


def main(action):
    lab.space()
    payload,record = assemble()
    data = pack(payload)
    assert 0<len(data)<32*lab.MiB and digest(data)==ARCHIVE
    record.update(size=len(data),zip=ARCHIVE)
    # No replacement of either the review record or an existing local archive.
    assert json.loads(RECORD.read_bytes())==record
    if action=="--rebuild":
        assert not os.path.lexists(LOCAL) and LOCAL.parent.resolve()==LOCAL.parent
        with LOCAL.open("xb") as f:
            f.write(data)
    observed,exe,cfg = inputs()
    assert LOCAL.read_bytes()==data
    controls(data,payload)
    matches(data,payload)
    assert observed==record and exe==payload[PROGRAM] and cfg==payload[CONFIG]
    # Never install changes or touch any local settings.
    print("verified",record["zip"],record["size"],record["package"],record["scripts"])


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in (["--rebuild"],["--check"]):
        raise SystemExit("Use --check, or --rebuild only for a missing local archive.")
    main(sys.argv[1])
