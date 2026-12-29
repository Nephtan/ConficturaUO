"""Bounded test of finite equipment, marker expiry and two restarts on two locked characters."""
from hashlib import sha256
from pathlib import Path
import re
import sys

import matched
import umbra
from umbra import one

ARGS = ["lw382","--world","empty","--cpu","six","--probe","DoubleStock","--seconds","8","--cold","--periods","2"]
SECONDS = (8, 8, 8)
TREE = "a810ddef675720508f662a135e91259047078fb0"
REGISTRY = "4e25647163c00929052700b33b5b2d8b3264b321182c2f58e8c50173d059823e"


def registration(label):
    if label == "lw388":
        import double_return
        return double_return
    return sys.modules[__name__]


def lock(lab):
    spec = registration(sys.argv[1])
    receipt = lab.root / "docs/living-world/evidence" / (spec.ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == spec.ARGS and lab.git("rev-parse","HEAD:Data") == spec.TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered locked double supply case")


def install(lab, meta):
    spec = registration(meta["args"]["label"])
    lab.require(lab.git("rev-parse","HEAD:Data") == spec.TREE, "Changed integrated tree")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            DoubleStock.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    meta["double_stockInputs"] = dict(tree=spec.TREE, seconds=SECONDS, driver=lab.sha(Path(__file__)),
                              checker=lab.sha(lab.here/"check_double_stock.py"), lab=lab.sha(lab.here/"lab.py"),
                              observations=lab.sha(lab.here/"DoubleStock.cs.txt"))
    if spec is not sys.modules[__name__]:
        spec.install(lab, meta)


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    fault = lab.safe(folder/"double_stock-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["double_stockStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"double_stock.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 1024*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    allowed = r"(?:cut|actor|asset|poll|grave|mounted|shot|death|aid|spell|expired)"
    if meta["args"]["label"] == "lw388":
        allowed = r"(?:cut|actor|asset|poll|filter|contact|interest|interrupted|withdraw|offer|returned|custody|pending|absent)"
    boot["double_stock"] = [s for s in lines if re.fullmatch(allowed + r"(?:\t[-A-Za-z0-9_./ +]{0,80}){1,35}",s)]
    if not raw.endswith("\n") or lines != boot["double_stock"] or len(lines) > 5000:
        boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def before_read(lab, meta):
    prior = meta["boots"][-1]
    lab.require(prior["save"] and prior["pair"]["sequence"] == len(meta["boots"]) and
                prior.get("double_stockVerified") and image(lab) == prior["double_stockImage"], "Changed double_stock predecessor")
    prior["rechecked"] = True


def verify_closed(lab, meta):
    boot = meta["boots"][-1]
    index = boot["index"]
    files = boot["double_stockImage"] = image(lab)
    assert len(files) == (43 if index == 0 else 66)
    if index:
        boot["oldPair"] = lab.verify_pair(previous=True)
        assert boot["oldPair"] == meta["boots"][0]["pair"]
    if index == 2:
        boot["sameImage"] = files == meta["boots"][1]["double_stockImage"]
        assert boot["sameImage"]
    if meta["args"]["label"] == "lw388":
        from double_return import verify
    else:
        from check_double_stock import verify
    verify(meta)
    boot["double_stockVerified"] = True
