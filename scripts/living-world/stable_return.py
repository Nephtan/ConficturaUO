"""M4. A cold save while loaded companions are still in the stable, before token return."""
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

ARGS = ["lw362","--world","empty","--cpu","six","--probe","StableReturn","--seconds","14","--cold","--periods","3"]
SECONDS = (12, 2, 14, 8)
REGISTRY = "2d767c5ea128aec0cfab63a7503ec53323807b191520a9ca5e9ae7bd4376d654"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse","HEAD:Data") == retreat_trial.TREE
                and not receipt.exists() and not lab.git("status","--porcelain"), "Only registered temporary custody")


def build(lab):
    text = (lab.here/"ContractSave.cs.txt").read_text("utf-8-sig")
    text = one(text, "using Server.Mobiles;", """using Server.Mobiles;
using Server.Misc;
using Server.Custom.Confictura.Stabling;
using Server.Custom.Confictura.Shardfolk;""")
    text = one(text, "new Account[12]", "new Account[5]")
    text = text[:text.index("            LW.Session.Observed")] + "            Watch();\n        }\n\n" + \
           text[text.index("        private static void Log"):]
    text = text[:text.index("        private static void Check")]
    text = one(text, "i == 11 ?", "i == 4 ?")
    text = one(text, "ContractTrial.Token(i,", "ContractTrial.Token(i+7,")
    text = one(text, "i == 11 &&", "i == 4 &&")
    text = text[:text.index("                Gold cargo")] + """                if (i < 4)
                {
                    body.Fame = 140+i;
                    body.Hunger = 7+i;
                }
""" + text[text.index("                body.Frozen"):]
    text = one(text, "cargo == null ? 0 : cargo.Serial.Value", "0")
    return text + (lab.here/"StableReturn.cs.txt").read_text("utf-8-sig") + "\n    }\n}\n"


def install(lab, meta):
    clean, files = loot_trial.stage_residents(lab, meta)
    raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw359.json.gz").read_bytes())
    lab.require(sha256(raw).hexdigest() == "c148bf80402dfa4ff5a8b40a37895c9ca92d64b9096ead1c60d14970db0df10d",
                "Changed candidate anchor")
    old = json.loads(raw)["lootStage"]
    lab.require(files == old["inputs"] and clean == old["clean"], "Changed resident behavior")
    lab.install(meta, "UmbraGuard")
    base = lab.stage/lab.SCRIPT
    script, session = (lab.safe(base/part) for part in ("LWStableReturn.cs","LWSession.cs"))
    guarded = umbra.session(session.read_text("utf-8-sig"))
    lab.require(not script.exists() and meta["probes"]["UmbraGuard"] == umbra.GUARD and
                sha256(guarded.encode()).hexdigest() == umbra.STAGED["LWSession"], "Changed pressure handling")
    lab.atomic(script, build(lab).encode())
    before = "            UmbraGuard.BeforeWrite(name);"
    lab.atomic(session, one(guarded, before, before+"\n            ConficturaLab.ContractSave.Seal();").encode())
    meta["probes"].update(StableReturn=lab.sha(script), Session=lab.sha(session))
    meta["stableInputs"] = dict(residents=files, seconds=SECONDS, driver=lab.sha(Path(__file__)),
                                template=lab.sha(lab.here/"ContractSave.cs.txt"),
                                observations=lab.sha(lab.here/"StableReturn.cs.txt"))


def collect(lab, boot, folder):
    umbra.retain(lab, boot, folder)
    for dest, name, pattern in (
        ("contracts","contract-save.tsv",r"(?:new|state)(?:\t[-A-Za-z0-9_]+){1,40}"),
        ("contractPolls","contract-polls.tsv",r"poll\t(?:pulse|end)(?:\t\d+){5}"),
    ):
        path = lab.safe(folder / name)
        if not path.is_file() or not 0 < path.stat().st_size < 128*1024:
            boot["incomplete"] = True
            continue
        raw = path.read_text("utf-8-sig")
        lines = raw.splitlines()
        boot[dest] = [line for line in lines if re.fullmatch(pattern, line)]
        if not raw.endswith("\n") or lines != boot[dest]:
            boot["incomplete"] = True


def image(lab):
    return {p.as_posix(): h for p, h in matched.stage_files(lab).items()}


def before_read(lab, meta):
    prior = meta["boots"][-1]
    lab.require(prior["save"] and prior["pair"]["sequence"] == len(meta["boots"]) and
                prior.get("stableVerified") and image(lab) == prior["stableImage"], "Changed stable predecessor")
    prior["rechecked"] = True


def verify_closed(lab, meta):
    boot = meta["boots"][-1]
    index = boot["index"]
    files = boot["stableImage"] = image(lab)
    assert len(files) == (43 if index == 0 else 66)
    if index:
        boot["oldPair"] = lab.verify_pair(previous=True)
        assert boot["oldPair"] == meta["boots"][min(index-1,1)]["pair"]
    if index == 3:
        assert files == meta["boots"][2]["stableImage"]
    from check_stable_return import verify
    verify(meta)
    boot["stableVerified"] = True
