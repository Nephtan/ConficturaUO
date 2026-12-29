"""Save and cold-recover two distinct synthetic generations around six rejected children."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import matched
import umbra
from umbra import one

ARGS = ["lw375","--world","empty","--cpu","six","--probe","PairRestore","--seconds","8","--cold","--periods","2"]
SECONDS = (8, 8, 8, 8)
FAULTS = {90:"pending", 91:"missing", 92:"truncated", 93:"stale", 94:"target", 95:"identity"}
TREE = "5bcef1d5ebb1ca24d33be3979aa59bd5d56cfbcf"
REGISTRY = "187b663b9e5260acaaa481b2e95a5a3d8327949bf9cc71551e8b904e60bef8bd"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered recovery")


def install(lab, meta):
    lab.require(lab.git("rev-parse","HEAD:Data") == TREE, "Changed integrated tree")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            PairRestore.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    watched = {}
    for name, anchor, replacement in [
            ("TradeBook", "            bool success = effect();",
             "            LW.PairRestore.Pending(actor, receipt);\n            bool success = effect();"),
            ("ToolStock", 'throw new InvalidDataException("Invalid tool batch.");',
             'throw LW.PairRestore.Invalid(new InvalidDataException("Invalid tool batch."));')]:
        file = lab.safe(base/"Custom/Shardfolk"/(name+".cs"))
        original = lab.sha(file)
        lab.atomic(file, one(file.read_text("utf-8-sig"), anchor, replacement).encode())
        watched[name] = [original,lab.sha(file)]
    meta["pair_restoreInputs"] = dict(tree=TREE, seconds=SECONDS, watched=watched, driver=lab.sha(Path(__file__)),
                              checker=lab.sha(lab.here/"check_pair_restore.py"), lab=lab.sha(lab.here/"lab.py"),
                              observations=lab.sha(lab.here/"PairRestore.cs.txt"))


def collect(lab, boot, folder):
    if boot["index"] in FAULTS:
        refusal = lab.safe(folder/"refused.tsv")
        if refusal.is_file() and refusal.stat().st_size < 128:
            row = refusal.read_text("utf-8-sig")
            if re.fullmatch(r"9[0-5]\t(open|bind|other)(?:\t(?:True|False|[01])){5}",row):
                boot["refused"] = row
        return
    umbra.retain(lab, boot, folder)
    fault = lab.safe(folder/"pair_restore-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["pair_restoreStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"pair_restore.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 1024*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    allowed = r"(?:command|cut|person|pending|bill|asset|goal|poll|holder)"
    boot["pair_restore"] = [s for s in lines if re.fullmatch(allowed + r"(?:\t[-A-Za-z0-9_./ +]{0,80}){1,35}",s)]
    if not raw.endswith("\n") or lines != boot["pair_restore"] or len(lines) > 5000:
        boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def verify_closed(lab, meta):
    b = meta["boots"][-1]
    i = b["index"]
    b["image"] = image(lab)
    b["current"] = lab.verify_pair()
    if i in (1, 3):
        b["previous"] = lab.verify_pair(True)
        assert b["previous"] == meta["boots"][0]["pair"]
    from check_pair_restore import verify
    verify(meta)
    b["verified"] = True


def damage(files, case):
    """Return a fresh child. The native world always stays intact."""
    out = files.copy()
    root = Path("ShardfolkState")
    head = root/"HEAD"
    key, manifest_sha = files[head].decode("utf-8-sig").split()
    assert re.fullmatch(r"\d{16}-[a-f0-9]{32}",key) and key.startswith("0000000000000002-")
    bundle = root/key
    manifest, profile = bundle/"manifest.sha256", bundle/"profiles.xml"
    xml = files[profile]
    if case == "pending":
        assert root/"pending" not in out
        out[root/"pending"] = b"interrupted"
    elif case == "missing":
        del out[profile]
    elif case == "truncated":
        out[profile] = xml[:len(xml)//2]
    elif case == "stale":
        out[head] = files[root/"PREVIOUS"]
    else:
        if case == "target":
            assert xml.count(b"<Target>5</Target>") == 20
            out[profile] = xml.replace(b"<Target>5</Target>",b"<Target>4</Target>",1)
        elif case == "identity":
            old, = re.findall(rb"<Incarnation>([a-f0-9]{32})</Incarnation>",xml)
            other = (b"0" if old[:1] != b"0" else b"1")+old[1:]
            assert xml.count(old) == 1 and other not in xml
            out[profile] = xml.replace(old,other)
        else:
            raise ValueError(case)
        digest = lambda b: sha256(b).hexdigest().upper().encode()
        assert digest(files[manifest]) == manifest_sha.encode()
        before = digest(xml)+b"  profiles.xml"
        assert files[manifest].count(before) == 1
        out[manifest] = files[manifest].replace(before,digest(out[profile])+b"  profiles.xml")
        out[head] = files[head].replace(manifest_sha.encode(),digest(out[manifest]))
    assert all(p.parts[0] == "ShardfolkState" for p in set(files)|set(out) if files.get(p) != out.get(p))
    return out


def detached(lab, label, expected):
    """Move only the two verified private roots of this run. Keep all copies to normal stage removal."""
    lab.available(lab.port)
    assert lab.stage.parent == lab.scratch and lab.stage.name.startswith("run-")
    assert image(lab) == expected and label in ("original","old") + tuple(FAULTS.values())
    closed = lab.safe(lab.stage/("hold-"+label))
    assert closed.parent == lab.stage
    closed.mkdir()
    for name in ("Saves","ShardfolkState"):
        path = lab.safe(lab.stage/name)
        target = lab.safe(closed/name)
        assert path.parent == lab.stage and target.parent == closed and not target.exists()
        assert path.is_dir() and not path.is_junction() and not path.is_symlink()
        path.rename(target)
    assert {p.relative_to(closed).as_posix(): lab.sha(lab.safe(p))
            for p in closed.rglob("*") if p.is_file()} == expected


def check_child(lab, case, first):
    # A pending writer blocks resolution of BOTH pointers. Compare the complete
    # file sets independently, before and after each refusal.
    results = []
    for previous in (True, False):
        try:
            verified = lab.verify_pair(previous)
        except FileNotFoundError:
            state = "missing"
        except RuntimeError as error:
            state = str(error)
        else:
            if previous:
                assert verified == first
            state = "verified-"+str(verified["sequence"])
        results.append(state)
    expected = {"pending":"Generation key", "missing":"missing", "truncated":"Generation digest",
                "stale":"Native copy differs", "target":"verified-2", "identity":"verified-2"}
    assert results == ["Generation key" if case == "pending" else "verified-1",expected[case]], (case,results)
    return results


def veto(lab, args, meta, env, used, parent, index):
    from check_pair_restore import check_veto
    lab.continuation_room(used)
    assert index in FAULTS and len(meta["boots"]) == 2
    case = FAULTS[index]
    orig = {k: parent.blocks[v] for k,v in parent.hashes.items()}
    child = damage(orig,case)
    assert not any((lab.stage/n).exists() for n in ("Saves","ShardfolkState","_lw"))
    for path,content in child.items():
        out = lab.safe(lab.stage/path)
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as f:
            f.write(content)
    before = {k.as_posix():sha256(v).hexdigest() for k,v in child.items()}
    assert image(lab) == before
    precheck = check_child(lab,case,meta["boots"][0]["pair"])
    try:
        lab.launch(meta, args, env, index, False)
    except RuntimeError as error:
        event = meta["boots"][-1]
        if str(error) != "Runtime did not reach startup" or event["index"] != index or event["exit"] != 73:
            raise
        cut = lab.safe(lab.stage/"_lw")
        event.update(case=case, precheck=precheck, before=before, after=image(lab),
                     outputs=[name for name in ("runtime.tsv","save.tsv","writer.tsv","done","counts.tsv",
                                                 "queues.tsv","pair_restore.tsv") if (cut/name).exists()])
        check_veto(event, meta["boots"][1]["image"])
        cut.rename(lab.safe(lab.stage/("_lw"+str(index))))
        meta["refusals"].append(meta["boots"].pop())
        detached(lab,case,before)
        print("Blocked before service",case,flush=True)
    else:
        raise RuntimeError("Fault reached service")


def finish(lab, args, meta, env, used):
    assert __debug__ and args.world == "empty" and not args.people and args.probe == "PairRestore"
    assert len(meta["boots"]) == 1 and meta["boots"][0]["verified"]
    first = matched.Parent(lab, meta["boots"][0]["pair"],1)
    lab.continuation_room(used)
    lab.launch(meta,args,env,1,True)
    assert meta["boots"][1]["verified"] and lab.verify_pair(True) == first.pair
    latest = matched.Parent(lab, meta["boots"][1]["pair"],2)
    detached(lab,"original",meta["boots"][1]["image"])
    meta["refusals"] = []
    for index in FAULTS:
        veto(lab,args,meta,env,used,latest,index)
    for i,parent in enumerate((first,latest),2):
        lab.continuation_room(used)
        parent.copy_into_empty(lab)
        lab.continuation_room(used)
        try:
            lab.launch(meta,args,env,i,False)
        finally:
            end = meta["boots"][-1]
            if end["index"] == i and "exit" in end:
                end["readUnchanged"] = matched.stage_files(lab) == parent.hashes
        assert end["readUnchanged"] and end["verified"] and lab.verify_pair() == parent.pair
        if i == 2:
            detached(lab,"old",meta["boots"][0]["image"])
