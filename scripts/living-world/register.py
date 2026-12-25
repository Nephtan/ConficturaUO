"""Reuse only byte-identical compatibility data from a completed disposable trial.

Runtime compilation always uses -nocache. This is not a script cache. The server
independently checks every canonical source hash in the compatibility register.
"""
import gzip
import hashlib
import json
from pathlib import Path
import time


def proof(lab):
    items = {}
    for path in (lab.stage / lab.SCRIPT).rglob("*.cs"):
        key = path.relative_to(lab.stage)
        if not any(x.lower() in ("bin", "obj") for x in key.parts):
            lab.require(not path.is_symlink(), "Unexpected linked script")
            items[key.as_posix()] = lab.sha(path)
    for fixed in (lab.register, lab.inventory):
        items[fixed] = lab.sha(lab.safe(lab.stage / fixed))
    items["pwsh"] = lab.sha(Path(lab.pwsh))
    raw = json.dumps(items, ensure_ascii=True, sort_keys=True).encode("ascii")
    return dict(inputs=hashlib.sha256(raw).hexdigest(), files=len(items)-3, driver=lab.sha(Path(__file__)))


def install(lab, args, meta, env):
    start = time.monotonic()
    folder = lab.safe(lab.stage / "docs/turn-based-combat")
    out = lab.safe(folder / "compatibility-register.csv")
    details = proof(lab)
    prior = args.reuse_register
    if prior:
        receipt = lab.scratch / (prior + ".json")
        lab.require(receipt.resolve() == receipt and receipt.is_file(), "Missing compatibility source")
        record = json.loads(receipt.read_bytes())
        lab.require(record["success"] and record["args"]["label"] == prior and
                    all(record["registryProof"][key] == value for key, value in details.items()),
                    "Compatibility input changed")
        previous = lab.scratch / (record["registryProof"].get("original", prior) + ".csv.gz")
        lab.require(previous.parent == lab.scratch and previous.resolve() == previous and previous.is_file() and
                    previous.stat().st_size < 4*lab.MiB, "Bad compatibility source")
        raw = gzip.decompress(previous.read_bytes())
        lab.require(hashlib.sha256(raw).hexdigest() == record["register"], "Compatibility register changed")
        folder.mkdir(exist_ok=True, parents=True)
        lab.atomic(out, raw)
        details.update(original=previous.name.split(".")[0], prior=lab.sha(receipt))
    else:
        lab.command([lab.pwsh, "-NoProfile", "-NonInteractive", "-File", str(lab.stage / lab.register),
                     "-RepositoryRoot", str(lab.stage)], "register.log", env)
        if args.keep_register:
            with (lab.scratch / (args.label + ".csv.gz")).open("xb") as dest:
                dest.write(gzip.compress(out.read_bytes(), mtime=0))
    meta["register"] = lab.sha(out)
    details["seconds"] = round(time.monotonic()-start, 3)
    meta["registryProof"] = details
    print("Compatibility", details["files"], "scripts", details["seconds"], "seconds",
          "fresh" if not prior else "identical to " + prior, flush=True)
