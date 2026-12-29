"""Guarded Socialite and Merchant visits to one taxed private stall and a finite outlet."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import matched
import umbra
from umbra import one

ARGS = ["lw372","--world","empty","--cpu","six","--probe","Resale","--seconds","8","--cold","--periods","2"]
SECONDS = (8, 8, 8)
TREE = "0474ff9af4c000b2c9793a8741aaea78f85156df"
REGISTRY = "00116d960324a93b17ddeab58e6281374acb8e081208a429ae07226dbd27b4e8"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered resale competition")


def install(lab, meta):
    lab.require(lab.git("rev-parse","HEAD:Data") == TREE, "Changed integrated tree")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            Resale.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    meta["resaleInputs"] = dict(tree=TREE, seconds=SECONDS, driver=lab.sha(Path(__file__)),
                              checker=lab.sha(lab.here/"check_resale.py"), lab=lab.sha(lab.here/"lab.py"),
                              observations=lab.sha(lab.here/"Resale.cs.txt"))


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    fault = lab.safe(folder/"resale-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["resaleStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"resale.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 1024*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    allowed = r"(?:cut|shop|row|buyer|lot|bill|held|post|look|terms|purchase|recheck|delivery|poll|holder)"
    boot["resale"] = [s for s in lines if re.fullmatch(allowed + r"(?:\t[-A-Za-z0-9_./ +]{0,80}){1,35}",s)]
    if not raw.endswith("\n") or lines != boot["resale"] or len(lines) > 5000:
        boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def before_read(lab, meta):
    prior = meta["boots"][-1]
    lab.require(prior["save"] and prior["pair"]["sequence"] == len(meta["boots"]) and
                prior.get("resaleVerified") and image(lab) == prior["resaleImage"], "Changed resale predecessor")
    prior["rechecked"] = True


def verify_closed(lab, meta):
    boot = meta["boots"][-1]
    index = boot["index"]
    files = boot["resaleImage"] = image(lab)
    assert len(files) == (43 if index == 0 else 66)
    if index:
        boot["oldPair"] = lab.verify_pair(previous=True)
        assert boot["oldPair"] == meta["boots"][0]["pair"]
    if index == 2:
        boot["sameImage"] = files == meta["boots"][1]["resaleImage"]
        assert boot["sameImage"]
    from check_resale import verify
    verify(meta)
    boot["resaleVerified"] = True
