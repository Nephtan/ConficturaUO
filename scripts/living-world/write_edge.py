"""Recover an interrupted publication from its intact parent. No admission or client."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import matched
from pair_restore import TREE, detached, image
import umbra
from umbra import one

ARGS = ["lw378","--world","empty","--cpu","six","--probe","WriteEdge","--seconds","8","--cold","--periods","2"]
REGISTRY = "ff6e994570ff1fc46f0983ee3ec146fc245cf69419a45cbc38ba02e7d0df2552"
CONFIG = "Data/Shardfolk/Population.cfg"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered fault test")


def install(lab, meta):
    lab.require(lab.git("rev-parse","HEAD:Data") == TREE, "Changed integrated tree")
    lab.install(meta,"UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    for anchor, extra in [
        ("UmbraGuard.BeforeWrite(name);","WriteEdge.Seal();"),
        ("long pause = elapsed.ElapsedTicks;", "WriteEdge.SaveReturned();"),
        ("World.WaitForWriteCompletion();", '''if (WriteEdge.Drained(saves - before))
            {
                Settings("end");
                Environment.Exit(73);
                throw new InvalidOperationException("Unpublished generation");
            }''')]:
        guarded = one(guarded,anchor,anchor+"\n            "+extra)
    lab.atomic(session,guarded.encode())
    meta["probes"]["Session"] = lab.sha(session)
    store = lab.safe(base/"Custom/Shardfolk/ResidentStore.cs")
    original = lab.sha(store)
    src = one(store.read_text("utf-8-sig"),"            Idle.WaitOne();",
              "            LW.WriteEdge.Enter();\n            Idle.WaitOne();")
    anchor = "                f.Write(data, 0, data.Length);\n                f.Flush(true);"
    src = one(src,anchor,anchor.replace("f.Flush", "LW.WriteEdge.BeforeFlush(path);\n                f.Flush"))
    anchor = "File.Replace(pointer, Head, rotate ? Previous : null);"
    src = one(src,anchor,'''using (LW.WriteEdge.Hold(Head, rotate))
            {
                try
                {
                    File.Replace(pointer, Head, rotate ? Previous : null);
                }
                catch (IOException e)
                {
                    LW.WriteEdge.Denied(e);
                    throw;
                }
            }''')
    src = one(src,"                    Idle.Set();","                    LW.WriteEdge.Signalling();\n                    Idle.Set();")
    lab.atomic(store,src.encode())
    meta["edgeInputs"] = dict(tree=TREE, store=[original,lab.sha(store)], driver=lab.sha(Path(__file__)),
                              checker=lab.sha(lab.here/"check_write_edge.py"), lab=lab.sha(lab.here/"lab.py"),
                              helper=lab.sha(lab.here/"pair_restore.py"), observer=lab.sha(lab.here/"WriteEdge.cs.txt"),
                              parent=lab.sha(lab.here/"matched.py"), config=lab.sha(lab.safe(lab.stage/CONFIG)))


def collect(lab, boot, folder):
    umbra.retain(lab,boot,folder)
    fault = lab.safe(folder/"edge-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["edgeStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"edge.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 32768:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    boot["edge"] = [s for s in lines if re.fullmatch(
        r"(?:state|poll|time|result|refused)(?:\t[-A-Za-z0-9_, ]{1,72}){1,16}",s)]
    if not raw.endswith("\n") or lines != boot["edge"] or len(lines) > 64:
        boot["incomplete"] = True
    boot["outputs"] = [n for n in ("runtime.tsv","counts.tsv","queues.tsv","save.tsv","writer.tsv","done")
                       if lab.safe(folder/n).exists()]


def verify_closed(lab, meta):
    from check_write_edge import verify
    b = meta["boots"][-1]
    b.update(image=image(lab),current=lab.verify_pair())
    verify(meta)
    b["verified"] = True


def rejected(lab, meta, folder):
    from check_write_edge import verify
    b = meta["boots"][-1]
    assert b["index"] == 1 and b["exit"] == 73 and b["save"] and not b["writeReturned"]
    b["image"] = image(lab)
    root = lab.safe(lab.stage/"ShardfolkState")
    generation = lab.safe(root/"pending").read_text("utf-8-sig")
    assert re.fullmatch("[0-9a-f]{32}",generation)
    pointer = lab.safe(root/(generation+".next")).read_text("utf-8-sig")
    key = "0000000000000002-"+generation
    manifest = lab.safe(root/key/"manifest.sha256")
    assert pointer == key+" "+lab.sha(manifest).upper()
    b.update(nextPointer=pointer, entries=manifest.read_text("utf-8-sig").splitlines())
    try:
        lab.verify_pair()
    except RuntimeError as e:
        assert str(e) == "Generation key"
        b["hostVeto"] = str(e)
    else:
        raise RuntimeError("Unpublished generation accepted")
    verify(meta)
    b["vetoVerified"] = True
    folder.rename(lab.safe(lab.stage/"_lw1"))
    print("Native write returned but publication refused. No successful save marker.",flush=True)


def veto(lab, args, meta, env, used, index, expected):
    from check_write_edge import opening
    lab.continuation_room(used)
    assert index in (90,91) and image(lab) == expected
    config = lab.safe(lab.stage/CONFIG)
    pin = lab.sha(config)
    try:
        lab.launch(meta,args,env,index,False)
    except RuntimeError as error:
        b = meta["boots"][-1]
        if str(error) != "Runtime did not reach startup" or b["index"] != index or b["exit"] != 73:
            raise
        b.update(before=expected,after=image(lab),config=[pin,lab.sha(config)])
        opening(b,index,expected,meta["edgeInputs"]["config"])
        cut = lab.safe(lab.stage/"_lw")
        cut.rename(lab.safe(lab.stage/("_lw"+str(index))))
        meta["refusals"].append(meta["boots"].pop())
        print("Rejected before service",index,flush=True)
    else:
        raise RuntimeError("Unsafe startup")


def finish(lab, args, meta, env, used):
    assert __debug__ and args.world == "empty" and not args.people and args.probe == "WriteEdge"
    seed, = meta["boots"]
    assert seed["verified"] and seed["pair"]["sequence"] == 1
    first = matched.Parent(lab,seed["pair"])
    lab.continuation_room(used)
    lab.launch(meta,args,env,1,True)
    damaged = meta["boots"][-1]
    assert damaged["vetoVerified"]
    meta["refusals"] = []
    veto(lab,args,meta,env,used,90,damaged["image"])
    detached(lab,"pending",damaged["image"])
    first.copy_into_empty(lab)
    config = lab.safe(lab.stage/CONFIG)
    old = config.read_bytes()
    assert int(old.decode("utf-8-sig")) == 32 and lab.sha(config) == meta["edgeInputs"]["config"]
    lab.atomic(config,b"4097\n")
    try:
        veto(lab,args,meta,env,used,91,seed["image"])
    finally:
        lab.atomic(config,old)
    meta["restoredConfig"] = lab.sha(config)
    assert config.read_bytes() == old and image(lab) == seed["image"] and lab.verify_pair() == first.pair
    lab.continuation_room(used)
    try:
        lab.launch(meta,args,env,2,False)
    finally:
        b = meta["boots"][-1]
        if b["index"] == 2 and "exit" in b:
            b["readUnchanged"] = matched.stage_files(lab) == first.hashes
    assert b["readUnchanged"] and b["verified"] and lab.verify_pair() == first.pair
