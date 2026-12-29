"""M4 competition between paid construction tools for one existing listed site."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import loot_trial
import matched
import retreat_trial
import umbra
from umbra import one

ARGS = ["lw364","--world","empty","--cpu","six","--probe","PlotRace","--seconds","120","--cold","--periods","2"]
SECONDS = (8, 120, 8)
REGISTRY = "e2c943853a1e076aef5a4f5e844d07bfa4e773b8316c02cd30421470348b7503"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == retreat_trial.TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered plot competition")


def install(lab, meta):
    clean, files = loot_trial.stage_residents(lab, meta)
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw359.json.gz").read_bytes())
    lab.require(sha256(raw).hexdigest() == "c148bf80402dfa4ff5a8b40a37895c9ca92d64b9096ead1c60d14970db0df10d",
                "Changed candidate anchor")
    old = json.loads(raw)["lootStage"]
    lab.require(files == old["inputs"] and clean == old["clean"], "Changed resident behavior")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    session = lab.safe(base/"LWSession.cs")
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            PlotRace.Seal();").encode())
    meta["probes"]["Session"] = lab.sha(session)
    meta["plotInputs"] = dict(residents=files, seconds=SECONDS, driver=lab.sha(Path(__file__)),
                              sites=lab.sha(lab.stage/"Data/Shardfolk/BuilderPlots.cfg"),
                              observations=lab.sha(lab.here/"PlotRace.cs.txt"))


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    fault = lab.safe(folder/"plot-stop.txt")
    if fault.is_file():
        reason = fault.read_text("utf-8-sig")
        if re.fullmatch(r"[a-z ]{1,50}",reason):
            boot["plotStop"] = reason
        boot["incomplete"] = True
    path = lab.safe(folder/"plot-race.tsv")
    if not path.is_file() or not 0 < path.stat().st_size < 1024*1024:
        boot["incomplete"] = True
        return
    raw = path.read_text("utf-8-sig")
    lines = raw.splitlines()
    allowed = r"(?:cut|event|initial|pause|equity|buy|total|person|activity|bill|item|home|poll|holder)"
    boot["race"] = [s for s in lines if re.fullmatch(allowed + r"(?:\t[-A-Za-z0-9_./ +]{0,80}){1,35}",s)]
    if not raw.endswith("\n") or lines != boot["race"] or len(lines) > 5000:
        boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def before_read(lab, meta):
    prior = meta["boots"][-1]
    lab.require(prior["save"] and prior["pair"]["sequence"] == len(meta["boots"]) and
                prior.get("plotVerified") and image(lab) == prior["plotImage"], "Changed plot predecessor")
    prior["rechecked"] = True


def verify_closed(lab, meta):
    boot = meta["boots"][-1]
    index = boot["index"]
    files = boot["plotImage"] = image(lab)
    assert len(files) == (43 if index == 0 else 66)
    if index:
        boot["oldPair"] = lab.verify_pair(previous=True)
        assert boot["oldPair"] == meta["boots"][0]["pair"]
    if index == 2:
        assert files == meta["boots"][1]["plotImage"]
    from check_plot_race import verify
    verify(meta)
    boot["plotVerified"] = True
