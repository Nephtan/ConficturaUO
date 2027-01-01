"""Freeze or recheck the local x64 change archive. No installation or server invocation."""
from collections import Counter, namedtuple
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


Build = namedtuple("Build","commit tree archive local record")
REVIEW = Build(COMMIT,source.DATA,ARCHIVE,LOCAL,RECORD)
SPEECH = Build("c1b8a1d278dd74f0876166b5301f80eff9b66def",
               "073e097aab7b9c021479f039379b47cd805c79e9",
               "164a8f1f0cb53bf4d6abdb37001d61182f760363107cf770fb570c1b77bc607d",
               lab.scratch/"candidate-073e097a-x64.zip",
               source.ROOT/"docs/living-world/evidence/m4-179-x64.json")


RECOVERY = Build("54e43a64122cca4688ecabd6602e40f04fe87c22",
                 "0eea37fba9e54043e0c29347d592dd44db2d5479",
                 "ff8f44f8d9b114f9bc948b53601603029d5cc15c50c410853138a80d92ccdd28",
                 lab.scratch/"candidate-0eea37fb-x64.zip",
                 source.ROOT/"docs/living-world/evidence/m4-205-x64.json")


ROSTER = Build("02fa15b47139611cee7b8307c40b00960ac4f925",
               "4f758c37342e9c32b816fc99336ea14c6004fc9d",
               "dfcb476c0d2147943960042510bde2967bbb5e90b59e1bf63e56e70a2dea2203",
               lab.scratch/"candidate-4f758c37-x64.zip",
               source.ROOT/"docs/living-world/evidence/m4-220-x64.json")
ROSTER_PATHS = {"Data/Scripts/Custom/Shardfolk/"+name+".cs" for name in
                ("CompanionFormation","CompanionParty","CompanionCombat","Acquaintance","CompanionStance")}

GUIDED = Build("d369748630fc65a3006fe3bda5d52aa14bc304a0",
               "7412ece4039017f70e2c70c456f16ce851addcca",
               "1cd7421bcf41e7824b2006678888780b939ff34f94079085d1178a0b2690717c",
               lab.scratch/"candidate-7412ece4-x64.zip",
               source.ROOT/"docs/living-world/evidence/m4-242-x64.json")
GUIDED_PATH = "Data/Scripts/Custom/Shardfolk/DialogueProvider.cs"


def guided_source(selected, registry):
    import check_hearing
    assert digest(registry) == "356bf1fce95c82967e80dd63d2f7fa80d25cb85ada37fe21f8c1f383b5d817fc"
    prior, prior_uses = source.catalogue(source.git("show", ROSTER.commit+":"+source.CSV))
    now, uses = source.catalogue(registry)
    assert prior.keys() == now.keys() and {k for k in now if prior[k]!=now[k]} == {GUIDED_PATH}
    assert prior_uses == uses
    check_hearing.privacy(selected)
    source.analyze(selected, registry, replaced=131, retired_timer=True)
    return source.compare(selected)


def roster_source(selected, registry):
    import check_hearing
    assert digest(registry)=="7ecb0a59e20cf71cb5e316c3a71af94271b4efdd552cd3bd43c67b51114e98da"
    prior, prior_uses = source.catalogue(source.git("show",RECOVERY.commit+":"+source.CSV))
    now, uses = source.catalogue(registry)
    assert prior.keys()==now.keys() and {k for k in now if prior[k]!=now[k]}==ROSTER_PATHS
    # Regeneration also retired one stale wall timer entry from the no-decay repair.
    marker = "Data/Scripts/Custom/PvE/CloneOfflinePlayerCharacters/DoubleTombstone.cs"
    assert prior_uses.pop((marker,"Timer.DelayCall"))=="WallClockUnaffected"
    assert prior_uses==uses and b"Timer.DelayCall" not in selected[marker]
    check_hearing.privacy(selected)
    source.analyze(selected,registry,replaced=130,retired_timer=True)
    return source.compare(selected)


def recovery_source(selected, registry):
    import check_hearing
    # The stock compiler receipt came from the last gameplay change. The subsequent
    # nomination also includes the test drivers, player guide and sealed results.
    raw = (RECOVERY.record.parent/"m4-202-stock.json").read_bytes().replace(b"\r\n", b"\n")
    assert digest(raw) == "01861ee6812dd04599e79d4902c03493101688b1ebf6f6d68f68bda913cff69a"
    smoke = json.loads(raw)["1ededb0f"]
    assert smoke["exit"] == 0 and smoke["core"] == SHA and digest(registry) == smoke["register"]
    assert source.git("rev-parse","1ededb0f:Data").decode().strip() == RECOVERY.tree
    changed = smoke["changed"]
    assert len(changed)==48 and all(k.startswith("Data/Scripts/") and k.endswith(".cs") for k in changed)
    # Only the 48 edits were LF in the earlier development compile. Keep the
    # delivered bytes intact. Check the actual archive separately, including CRLF.
    edited = {k:selected[k].replace(b"\r\n", b"\n") for k in changed}
    assert {k:digest(v) for k,v in edited.items()} == changed
    previous, old_dispositions = source.catalogue(source.git("show", SPEECH.commit+":"+source.CSV))
    now, dispositions = source.catalogue(registry)
    assert now.keys() == previous.keys() and old_dispositions == dispositions
    assert {k for k,v in now.items() if previous[k]!=v} == set(changed)
    scripts = {k:v for k,v in selected.items() if k.startswith("Data/Scripts/") and k.endswith(".cs")}
    assert inventory(dict(scripts, **edited))==smoke["scripts"]
    assert inventory(scripts)["sha256"]=="8e49f8d053e4ece139dfe5c26d956c33e9562e850dc8392cea9d81251caf8219"
    check_hearing.privacy(selected)
    source.analyze(selected, registry, replaced=130)
    return source.compare(selected), set(changed)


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


def changes(build):
    git = source.git
    # The base supplies all unchanged files, including map data, assembly references and libraries.
    assert build in (REVIEW,SPEECH,RECOVERY,ROSTER,GUIDED)
    assert git("rev-parse",build.commit+":Data").decode().strip()==build.tree
    fixed = ["Data", "Spawns", "Info", "*.dll", PROGRAM, CONFIG, source.CSV]
    if build == SPEECH:
        import check_hearing
        assert check_hearing.delta(build.commit)==build.tree
    elif build == GUIDED:
        assert not git("diff","--name-only",build.commit,"HEAD","--",*fixed)
        assert set(git("diff","--name-only",ROSTER.commit,build.commit,"--",*fixed).decode().splitlines())=={GUIDED_PATH,source.CSV}
    elif build == ROSTER:
        assert not git("diff","--name-only",build.commit,"HEAD","--",*fixed)
        assert set(git("diff","--name-only",RECOVERY.commit,build.commit,"--",*fixed).decode().splitlines())==ROSTER_PATHS|{source.CSV}
    elif build == RECOVERY:
        assert not git("diff","--name-only",build.commit,"HEAD","--",*fixed)
        assert not git("diff","--name-only",SPEECH.commit,build.commit,"--",PROGRAM)
    assert not git("status","--porcelain","--untracked-files=all","--",*fixed)
    paths = git("diff","-z","--no-renames","--name-status",BASE,build.commit,"--",*fixed[:-3],CONFIG).decode().split("\0")
    assert paths.pop()=="" and len(paths)==2*(608 if build in (RECOVERY,ROSTER,GUIDED) else 602)
    changes = dict(zip(paths[1::2],paths[::2],strict=True))
    assert Counter(changes.values())=={"A":141,"M":467 if build in (RECOVERY,ROSTER,GUIDED) else 461}
    assert all(k.startswith(tuple(s+"/" for s in STEMS)) for k in changes)
    return changes


def tree(rev):
    stems = ["Data/Scripts", "Data/System/Source", "Data/TurnBasedCombat",
             "Data/System/CFG/Assemblies.cfg", CONFIG, "*.dll"]
    if rev in (COMMIT,SPEECH.commit,RECOVERY.commit,ROSTER.commit,GUIDED.commit):
        stems.append("Data/Shardfolk")
    raw = source.git("archive","--format=zip","-0",rev,*stems)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files = {p.filename:z.read(p) for p in z.infolist() if not p.is_dir()}
        assert len(files)==sum(not p.is_dir() for p in z.infolist())
        return files


def assemble(build=REVIEW):
    differences = changes(build)
    stock = tree(BASE)
    current = tree(build.commit)
    assert not stock.keys()-current.keys()
    assert {p: ("A" if p not in stock else "M") for p,v in current.items() if stock.get(p)!=v}==differences
    registry = source.git("show",build.commit+":"+source.CSV)
    selected = {k:v for k,v in current.items() if k.startswith(("Data/Scripts/", "Data/System/Source/"))
                and k.endswith((".cs",".csproj",".config",".ico"))}
    if build == SPEECH:
        import check_hearing
        linked = check_hearing.verify(selected,registry)
    elif build == RECOVERY:
        linked, updates = recovery_source(selected,registry)
    elif build == ROSTER:
        linked = roster_source(selected,registry)
    elif build == GUIDED:
        linked = guided_source(selected,registry)
    else:
        assert digest(registry)=="0a2656a2b07dbde083026dd1ac23031f1aba693ce6e75cc7687518af78e19900"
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
    assert len(payload)==len({p.casefold() for p in payload})==len(differences)+3
    # Reconstruct every staged byte in the source scope before relying on the delta.
    restored = dict(stock)
    restored.update(payload)
    assert restored == dict(current,**{PROGRAM:code,source.CSV:registry})
    evidence = dict(base=BASE,commit=build.commit,data=build.tree,architecture="Release|x64",exe=SHA,
                    config=linked["config"],dependencies=libs,core=linked["coreInputs"],
                    linkedEvidence=source.ARTIFACTS[432],register=digest(registry),
                    changed=Counter(differences.values()),package=inventory(payload),
                    candidate=inventory(restored),baseline=inventory(stock),
                    scripts=inventory({p:v for p,v in current.items() if p.startswith("Data/Scripts/")
                                       and p.endswith(".cs")}))
    if build == SPEECH:
        previous,old_exe,old_config = inputs(REVIEW)
        assert exe.read_bytes()==old_exe and current[CONFIG]==old_config
        assert all(evidence[k]==previous[k] for k in ("baseline","base","core","dependencies","exe","config","changed"))
        with zipfile.ZipFile(REVIEW.local) as original:
            assert set(original.namelist())==set(payload)
            assert {k for k,v in payload.items() if v!=original.read(k)}==check_hearing.CHANGED|{source.CSV}
        evidence.update(predecessor=REVIEW.archive, speechFiles=sorted(check_hearing.CHANGED))
    elif build == RECOVERY:
        previous, old_exe, old_config = inputs(SPEECH)
        assert old_exe == code and old_config == payload[CONFIG]
        assert all(evidence[k]==previous[k] for k in ("baseline","base","core","dependencies","exe","config"))
        with zipfile.ZipFile(SPEECH.local) as original:
            names = set(original.namelist())
            assert names <= set(payload) and len(set(payload)-names)==6
            assert {k for k,v in payload.items() if k not in names or v!=original.read(k)} == updates|{source.CSV}
        evidence.update(predecessor=SPEECH.archive,updatedScripts=sorted(updates))
    elif build == ROSTER:
        previous,old_exe,old_config = inputs(RECOVERY)
        assert old_exe==code and old_config==payload[CONFIG]
        assert all(evidence[k]==previous[k] for k in ("baseline","base","core","dependencies","exe","config","changed"))
        with zipfile.ZipFile(RECOVERY.local) as original:
            assert set(original.namelist())==set(payload)
            assert {k for k,v in payload.items() if v!=original.read(k)}==ROSTER_PATHS|{source.CSV}
        evidence.update(predecessor=RECOVERY.archive,updatedScripts=sorted(ROSTER_PATHS))
    elif build == GUIDED:
        import free_component
        previous,old_exe,old_config = inputs(ROSTER)
        assert old_exe==code and old_config==payload[CONFIG]
        assert all(evidence[k]==previous[k] for k in ("baseline","base","core","dependencies","exe","config","changed"))
        with zipfile.ZipFile(ROSTER.local) as original:
            assert set(original.namelist())==set(payload)
            assert {k for k,v in payload.items() if v!=original.read(k)}=={GUIDED_PATH,source.CSV}
        # The optional lab component is installed only during the supervised visit.
        # It must match its own seal and is deliberately absent from the game ZIP.
        worker = free_component.build(lab.research)
        assert digest(worker)==free_component.WORKER
        evidence.update(predecessor=ROSTER.archive,updatedScripts=[GUIDED_PATH],freeWorker=digest(worker))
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


def inputs(build=REVIEW):
    assert build in (SPEECH,REVIEW,RECOVERY,ROSTER,GUIDED)
    # Only the read-back archive can supply the candidate program, never an arbitrary local build.
    assert regular(build.record)<64*1024
    detail = build.record.read_bytes()
    if build == SPEECH:
        assert digest(detail.replace(b"\r\n",b"\n"))=="831406e00f9c8204390717c22b2114f8bcff38cafb96a76fd90565812bfcdf1d"
    elif build == RECOVERY:
        assert digest(detail.replace(b"\r\n",b"\n"))=="a5649be4df2062fe7122f9fb1748f13ebf93104b913552cfeed5886ee86a37fe"
    elif build == ROSTER:
        assert digest(detail.replace(b"\r\n",b"\n"))=="6493a9f17e5d7071438fc6501d775472f82c6728c80e5121e0944dc71a3bcda1"
    elif build == GUIDED:
        assert digest(detail.replace(b"\r\n",b"\n"))=="06a522aa4821965606961ae092a8678dd514fa25b5cdd09f8e44b1678cdc4d5b"
    record = json.loads(detail)
    assert record["commit"]==build.commit and record["data"]==build.tree and record["exe"]==SHA
    assert regular(build.local)==record["size"]<32*lab.MiB
    raw = build.local.read_bytes()
    assert digest(raw)==record["zip"]==build.archive
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(set(z.namelist()))==len(z.namelist())==(611 if build in (RECOVERY,ROSTER,GUIDED) else 605)
        exe,configuration = z.read(PROGRAM),z.read(CONFIG)
    assert digest(exe)==SHA and source.image(exe,"x64") and digest(configuration)==record["config"]
    return record,exe,configuration


def controls(data, payload):
    # Change expected bytes and membership in memory. Never write a broken stage.
    for name in (source.CSV, "Data/Shardfolk/Population.cfg", PROGRAM, CONFIG, "Data/Scripts/Custom/Shardfolk/LocalTalk.cs"):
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
    print("10 omitted or changed input controls")


def main(action,build=REVIEW):
    lab.space()
    payload,record = assemble(build)
    data = pack(payload)
    assert 0<len(data)<32*lab.MiB and digest(data)==build.archive
    record.update(size=len(data),zip=build.archive)
    # No replacement of either the review record or an existing local archive.
    assert json.loads(build.record.read_bytes())==record
    if action=="--rebuild":
        assert not os.path.lexists(build.local) and build.local.parent.resolve()==build.local.parent
        with build.local.open("xb") as f:
            f.write(data)
    observed,exe,cfg = inputs(build)
    assert build.local.read_bytes()==data
    controls(data,payload)
    matches(data,payload)
    assert observed==record and exe==payload[PROGRAM] and cfg==payload[CONFIG]
    # Never install changes or touch any local settings.
    print("verified",record["zip"],record["size"],record["package"],record["scripts"])


if __name__=="__main__":
    options = {():REVIEW, ("--speech",):SPEECH, ("--recovery",):RECOVERY, ("--roster",):ROSTER, ("--guided",):GUIDED}
    if not __debug__ or sys.argv[1:2] not in (["--rebuild"],["--check"]) or tuple(sys.argv[2:]) not in options:
        raise SystemExit("--check or --rebuild followed by optional --speech, --recovery, --roster or --guided")
    main(sys.argv[1],options[tuple(sys.argv[2:])])
