"""A synthetic player estate across upgrade, two candidate reopens and exact original rollback."""
from contextlib import contextmanager
from hashlib import sha256
import copy
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

import matched
import umbra
from umbra import one

ARGS = ["lw376","--world","empty","--cpu","six","--probe","EstateBridge","--seconds","8","--cold","--periods","2"]
OLD = "4a549cf5dc08db817eb39f424c0ec8e9baabe149"
NEW = "078fafbb1eb9e6c36cff2ad9633489b6d23c8994"
TREE = "5bcef1d5ebb1ca24d33be3979aa59bd5d56cfbcf"
REGISTRIES = {OLD: "c6661bb9c324a4b70fc2a2fc4d3f9ff7ff7cc608b5d8c04ca0b5556095d863f5",
              NEW: "31a5afb984122d596ef62a2a179379066ba411e3054848adfa08edcf1acdad3f"}


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and lab.git("rev-parse",NEW+":Data") == TREE and not receipt.exists()
                and all(re.fullmatch("[a-f0-9]{64}", pin) for pin in REGISTRIES.values())
                and not lab.git("status","--porcelain"), "Only registered property recovery")


def install(lab, meta, *, candidate=NEW, tree=TREE):
    probe = meta['args']['probe']
    lab.require(probe in ('EstateBridge','QuestBridge'), 'Unknown bridge')
    old = lab.native_control
    lab.require(lab.control == OLD and meta["source"] == (OLD if old else candidate)
                and lab.git("rev-parse","HEAD:Data") == tree and not meta["edits"], "Estate source")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    define = "#define NATIVE_CONTROL\n" if old else ""
    code = session.read_text("utf-8-sig")
    guarded = umbra.session(code.removeprefix(define))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and code.startswith(define)
                and sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed observation")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, (define + one(guarded, before, before+"\n            "+probe+".Seal();")).encode())
    meta["probes"]["Session"] = lab.sha(session)
    if old:
        # Main has no resident assembly. Require its exact native status and zero bodies.
        guard = lab.safe(base/"LWUmbraGuard.cs")
        lab.atomic(guard, one(guard.read_text("utf-8-sig"), '(string)line[10] != "True"',
                              '(string)line[10] != "absent" || (int)line[8] != 0 || (int)line[9] != 0').encode())
        meta["probes"]["UmbraGuard"] = lab.sha(guard)
        fixture = lab.safe(base/("LW"+probe+".cs"))
        lab.atomic(fixture, define.encode()+fixture.read_bytes())
        meta["probes"][probe] = lab.sha(fixture)
    meta["bridgeInputs"] = dict(driver=lab.sha(Path(__file__)), lab=lab.sha(lab.here/"lab.py"),
        umbra=lab.sha(lab.here/"umbra.py"), checker=lab.sha(lab.here/"check_estate_bridge.py"),
        observations=lab.sha(lab.here/(probe+".cs.txt")), originalGuard=umbra.GUARD)

def collect(lab, boot, folder, *, quest=False):
    umbra.retain(lab, boot, folder, native=lab.native_control)
    stop = lab.safe(folder/"estate-stop.txt")
    if stop.exists():
        reason = stop.read_text("utf-8-sig")
        if re.fullmatch(r"[a-zA-Z ]{1,60}",reason):
            boot["estateStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"estate.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 256*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    typed = r"(?:seed|keys|cut|person|weapon|bag|pets|bill|custodian|house|door|secure|listing|sale|corpse|time|access|checkout|poll)"
    if quest:
        typed = r"(?:books|foe|bound|stone|timer|box|exit|summon|poll)"
    boot["estate"] = [s for s in lines if re.fullmatch(typed+r"(?:\t[-A-Za-z0-9_ ]{1,40}){1,30}",s)]
    if not raw.endswith("\n") or lines != boot["estate"] or len(lines) > 1000:
        boot["incomplete"] = True


def digest(data):
    return sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode("ascii")).hexdigest()


def files(lab, root):
    for p in root.rglob("*"):
        lab.safe(p)
        lab.require(not p.is_symlink() and not p.is_junction(), "Link in staged property")
        if p.is_file():
            lab.require(p.stat().st_nlink == 1, "Shared staged file")
            yield p


def inventory(lab):
    return {p.relative_to(lab.stage).as_posix():lab.sha(p) for p in files(lab,lab.stage)}


def software(lab, info, package, original=None):
    # Before launch, so neither a save nor any account data belongs to the software archive.
    root = lab.stage
    if original is not None:
        lab.require(not list(root.iterdir()) and lab.sha(package) == original["archive"], "Wrong rollback source")
        with zipfile.ZipFile(package) as z:
            for name in z.namelist():
                lab.require(not Path(name).anchor and ".." not in Path(name).parts, "Invalid archive entry")
                lab.safe(root/name)
            z.extractall(root)
    lab.require(not (root/"Saves").exists() and not (root/"ShardfolkState").exists(), "Software already has a save")
    items = inventory(lab)
    lab.require(items["ConficturaServer.exe"] == info["exe"] and
                items["ConficturaServer.exe.config"] == info["config"] and
                items["docs/turn-based-combat/compatibility-register.csv"] == info["register"] and
                not any(Path(name).name.lower()=="accounts.xml" for name in items), "Unpaired software")
    result = dict(count=len(items), digest=digest(items),
                  settings=items["Info/settings.xml"], colors=items["Info/colors.set"],
                  exe=info["exe"], config=info["config"], registry=info["register"])
    if lab.native_control:
        if original is None:
            with zipfile.ZipFile(package,"x",compression=zipfile.ZIP_STORED) as z:
                for p in root.rglob("*"):
                    z.write(lab.safe(p),p.relative_to(root).as_posix())
        result["archive"] = lab.sha(package)
    if original is not None:
        lab.require(result == original, "Restored software differs")
    return result


def load_original(lab, image, before):
    lab.require(not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists(), "Occupied image")
    lab.require(len(image) == 20 and set(before) == set(image), "Original file set")
    for name, data in image.items():
        path = lab.safe(lab.stage/name)
        lab.require(name.startswith("Saves/") and ".." not in Path(name).parts
                    and sha256(data).hexdigest() == before[name], "Mixed or changed save")
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open("xb") as f:
            f.write(data)
    loaded = native_files(lab)
    lab.require(loaded == before, "Pre-upgrade fingerprint drift")
    return loaded


def native_files(lab):
    root = lab.safe(lab.stage/"Saves")
    result = {p.relative_to(lab.stage).as_posix(): lab.sha(p) for p in files(lab,root)}
    lab.require(len(result) == 20 and not (lab.stage/"ShardfolkState").exists(), "Native image")
    return result


@contextmanager
def workspace(lab, owner, used):
    lab.require(lab.stage == owner and owner.parent == lab.scratch and owner.resolve() == owner,
                "Not the sole authorized workspace")
    lab.continuation_room(used)
    with tempfile.TemporaryDirectory(dir=lab.scratch,prefix="run-") as name:
        lab.stage = Path(name)
        try:
            lab.require(lab.stage.resolve() == lab.stage and lab.stage.parent == lab.scratch
                        and lab.stage != owner, "Not a disposable child")
            yield
        except Exception:
            lab.diagnostics()
            raise
        finally:
            lab.stage = owner
    lab.require(not Path(name).exists(), "Child stage still present")


def series(lab, args, meta, used, *, check=None, release=None):
    if check is None:
        import check_estate_bridge as check
    owner = lab.stage
    package = lab.safe(owner/"original.zip")
    source, target = copy.copy(args), copy.copy(args)
    source.source, target.source = OLD, NEW
    if release:
        check = release
        target.source, target.arch = release.NEW, "x64"
    main = meta["original"] = dict(args=vars(source),boots=[])
    current = meta["candidate"] = dict(args=vars(target),boots=[])

    def room(extra=0):
        lab.continuation_room(used+lab.usage([owner])+extra)
        amount = lab.usage([owner,lab.stage])
        meta["stageMiB"] = max(meta.get("stageMiB",0),round(amount/lab.MiB,3))

    def boot(info, options, env, i):
        room()
        lab.launch(info,options,env,i,i < 3)
        event = info["boots"][-1]
        if lab.native_control:
            event["image"] = native_files(lab)
        else:
            event["image"] = {p.as_posix(): h for p,h in matched.stage_files(lab).items()}
        event["current"] = lab.verify_pair()
        if i in (2,3):
            event["previous"] = lab.verify_pair(True)
        check.verify(meta,i)
        event["verified"] = True
        return event

    with workspace(lab,owner,used):
        env = lab.prepare(main,source)
        room(lab.usage([lab.stage])+8*lab.MiB)
        main["software"] = software(lab,main,package)
        here = str(lab.stage)
        initial = boot(main,source,env,0)
        before = initial["image"]
        lab.require(lab.usage([lab.stage/"Saves"]) <= 64*lab.MiB, "Unexpected original size")
        image = {name:lab.safe(lab.stage/name).read_bytes() for name in before}
        lab.require(before == native_files(lab), "Original changed after shutdown")
    with workspace(lab,owner,used):
        fresh = lab.prepare(current,target)
        current["software"] = software(lab,current,None)
        current["input"] = load_original(lab,image,before)
        for i in (1,2,3):
            last = boot(current,target,fresh,i)
            if release and i == 1:
                unsold = matched.Parent(lab,last["current"])
        if release:
            # Distinct rollback proof. Retain the complete sold state and reopen
            # the preceding unsold pair with the same isolated candidate.
            import pair_restore
            pair_restore.detached(lab,"old",last["image"])
            unsold.copy_into_empty(lab)
            boot(current,target,fresh,5)
    with workspace(lab,owner,used):
        lab.native_control = True
        main["restored"] = software(lab,main,package,main["software"])
        main["input"] = load_original(lab,image,before)
        restored = {k:v.replace(here,str(lab.stage)) for k,v in env.items()}
        lab.require(restored["LW_ROOT"] == str(lab.stage) and all(here not in v for v in restored.values()),
                    "Stale location")
        boot(main,source,restored,4)
    meta["bridgeClosed"] = True
