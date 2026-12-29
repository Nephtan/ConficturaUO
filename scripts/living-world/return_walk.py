"""One bowyer, single-spend custody across an interrupted walk and two bootstrap checks."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import matched
import umbra
from umbra import one

ARGS = ["lw380","--world","empty","--cpu","six","--probe","ReturnWalk","--seconds","8","--cold","--periods","2"]
SECONDS = (8, 8, 8)
TREE = "5bcef1d5ebb1ca24d33be3979aa59bd5d56cfbcf"
REGISTRY = "1a1406c5aca1a678fc833b08b9b0de807e13ea8b335322e0ade5268ad0e980c6"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered moving customer")


def install(lab, meta):
    lab.require(lab.git("rev-parse","HEAD:Data") == TREE, "Changed integrated tree")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            ReturnWalk.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    staged = {}
    for name, anchor, change in [
            ("Data/Shardfolk/Settlements.cfg","target|0","target|1"),
            ("Data/Scripts/Custom/Shardfolk/TradeBook.cs", "            bool success = effect();",
             "            LW.ReturnWalk.Pending(actor, receipt);\n            bool success = effect();")]:
        f = lab.safe(lab.stage/name)
        original = lab.sha(f)
        lab.atomic(f,one(f.read_text("utf-8-sig"), anchor, change).encode())
        staged[name] = [original, lab.sha(f)]
    meta["return_walkInputs"] = dict(tree=TREE, observed=staged, seconds=SECONDS, driver=lab.sha(Path(__file__)),
                              checker=lab.sha(lab.here/"check_return_walk.py"), lab=lab.sha(lab.here/"lab.py"),
                              observations=lab.sha(lab.here/"ReturnWalk.cs.txt"))


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    fault = lab.safe(folder/"return_walk-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["return_walkStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"return_walk.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 1024*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    allowed = r"(?:cut|person|bill|asset|pending|quote|shelf|road|motion|again|replay|poll|holder)"
    boot["return_walk"] = [s for s in lines if re.fullmatch(allowed + r"(?:\t[-A-Za-z0-9_./ +]{0,80}){1,35}",s)]
    if not raw.endswith("\n") or lines != boot["return_walk"] or len(lines) > 5000:
        boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def before_read(lab, meta):
    prior = meta["boots"][-1]
    lab.require(prior["save"] and prior["pair"]["sequence"] == len(meta["boots"]) and
                prior.get("return_walkVerified") and image(lab) == prior["return_walkImage"], "Changed return_walk predecessor")
    prior["rechecked"] = True


def verify_closed(lab, meta):
    boot = meta["boots"][-1]
    index = boot["index"]
    files = boot["return_walkImage"] = image(lab)
    assert len(files) == (43 if index == 0 else 66)
    if index:
        boot["oldPair"] = lab.verify_pair(previous=True)
        assert boot["oldPair"] == meta["boots"][0]["pair"]
    if index == 2:
        boot["sameImage"] = files == meta["boots"][1]["return_walkImage"]
        assert boot["sameImage"]
    from check_return_walk import verify
    verify(meta)
    boot["return_walkVerified"] = True
