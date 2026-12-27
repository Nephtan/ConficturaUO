"""Genuine v3 first save, v4 import, seeded comparison and old-reader recovery on one lab lease."""
from copy import copy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import catalog_backout as backout
import catalog_pair
from catalog_checks import difference, measurements
from market_window import manual_cut
from matched import Parent, stage_files

WRITER = "98f9194b37b39ff03e4f0c1b3f5ff947a33b88b1"
TREE = "af2564a0a02f340a769e88317710b90a8d0aa227"
SOURCES = {WRITER: TREE, "HEAD": backout.ORDERED_TREE, backout.CONTROL: backout.TREE}
BUILDS = ((WRITER, (0,)), ("HEAD", (1, 2)), ("HEAD", (3,)), (backout.CONTROL, (4,)), (WRITER, (5,)))
MODES = ("tools-parent", "tools-import", "v4", "tools-import", "tools-import", "v3")
ROLES = {"Blacksmith": 33, "IronWorker": 6, "Miner": 16, "Weaponsmith": 32}


def observe(lab, meta):
    source = meta["args"]["source"]
    lab.require(meta["dataTree"] == SOURCES[source] and not meta["edits"], "Unpinned tool source")
    if source != WRITER:
        pin = backout.ORDERED if source == "HEAD" else backout.CURRENT
        lab.require(backout.pins(lab) == backout.PINS[pin], "Tool reader changes")
    # Match by exact class on both sides. The old writer has no ShopCatalog at all.
    predicate = "!(" + " || ".join("shop.GetType() == typeof(" + role + ")" for role in ROLES) + ")"
    for name, count in (("VendorCensus", 1), ("CatalogPair", 2)):
        f = lab.safe(lab.stage / lab.SCRIPT / ("LW" + name + ".cs"))
        content = f.read_bytes()
        test = b"!ShopCatalog.Applies(shop)"
        lab.require(content.count(test) == count, "Tool census scope")
        content = content.replace(test, predicate.encode("ascii"))
        if name == "VendorCensus":
            content = backout.census(lab, content)
        lab.atomic(f, content)
        meta["probes"][name] = lab.sha(f)


def fingerprint(files):
    # Do not export any paths or individual file digests from the saved world.
    rows = sorted((key.as_posix(), digest) for key, digest in files.items())
    return sha256("".join(k + "\t" + d + "\n" for k, d in rows).encode()).hexdigest()


def inputs(record):
    return (record["coreInputs"], record["dependencies"], record["buildTool"], record["config"],
            record["registryProof"]["inputs"], record["register"], record["configuration"], record["probes"])


def compare(lab, args, meta, used):
    outer = lab.stage
    lab.require(__debug__ and outer.parent == lab.scratch and outer.name.startswith("run-") and
                args.catalog_order == "tools" and args.source == "HEAD", "Tool comparison bounds")
    head = lab.git("rev-parse", "HEAD")
    for key, tree in SOURCES.items():
        lab.require(lab.git("rev-parse", key + ":Data") == tree, "Unmatched tool build")
    meta.update(head=head, toolBuilds=[], toolDriver=lab.sha(Path(__file__)))
    origin = candidate = None
    repeat = {}
    for source, indices in BUILDS:
        fields = copy(args)
        fields.source = source
        record = dict(args=vars(fields), indices=list(indices), boots=meta["boots"], success=False)
        meta["toolBuilds"].append(record)
        lab.available(lab.port)
        lab.space()
        lab.headroom()
        lab.require(not any(outer.iterdir()) and lab.git("rev-parse", "HEAD") == head, "Tool stage drift")
        with TemporaryDirectory(dir=outer, prefix="s-") as folder:
            lab.stage = lab.safe(Path(folder))
            try:
                lab.require(lab.stage.parent == outer, "Tool stage path")
                env = lab.prepare(record, fields, predecessor=origin)
                size = lab.usage([lab.stage])
                record["stageMiB"] = round(size/lab.MiB, 1)
                lab.require(used + size + 600*lab.MiB < 4*lab.GiB, "Insufficient save room")
                lab.require(record["head"] == head and inputs(record) == repeat.setdefault(source, inputs(record)),
                            "Different tool build inputs")
                if origin:
                    record["opening"] = fingerprint(stage_files(lab))
                for i in indices:
                    lab.require(len(meta["boots"]) == i, "Tool comparison order")
                    if i:
                        expected = meta["child"] if i == 2 else origin.pair
                        before = stage_files(lab)
                        lab.require(lab.verify_pair() == expected and
                                    (i == 2 or before == origin.hashes), "Tool opening drift")
                    write = i < 2
                    lab.require(write == backout.SCHEDULE[i][2] and len(MODES) == len(backout.SCHEDULE),
                                "Census schedule drift")
                    lab.launch(record, fields, env, i, write)
                    event = meta["boots"][-1]
                    if i:
                        event["openingFiles"] = fingerprint(before)
                    event["closingFiles"] = fingerprint(stage_files(lab))
                    lab.require(manual_cut(event) and not event.get("forced"), "Unexpected tool save")
                    cut, versions = catalog_pair.sample(event, MODES[i], ROLES)
                    lab.require(versions == {(1, 3, 4, 3, 3, 3)[i]: sum(ROLES.values())}, "Tool reader mismatch")
                    print("Tool census", i, measurements(cut), flush=True)
                    if i == 0:
                        origin = Parent(lab, event["pair"])
                        meta.update(parent=origin.pair, parentFiles=fingerprint(origin.hashes),
                                    bytesHeld=sum(map(len, origin.blocks.values())))
                    elif i == 1:
                        candidate = cut
                        meta.update(child=event["pair"], previousPair=lab.verify_pair(previous=True))
                        lab.require(meta["previousPair"] == origin.pair and meta["child"]["sequence"] == 2,
                                    "Unexpected tool publication")
                    else:
                        lab.require(lab.verify_pair() == expected and stage_files(lab) == before, "Tool read wrote files")
                        if i == 2:
                            lab.require(lab.verify_pair(previous=True) == origin.pair, "Lost original generation")
                        if i in (2, 3):
                            lab.require(not difference(candidate, cut), "Tool catalog changed")
                record["closing"] = fingerprint(stage_files(lab))
                record["endMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
                lab.require(used + lab.usage([lab.stage]) < 4*lab.GiB, "Tool reserve exceeded")
                lab.available(lab.port)
                record["success"] = True
            except Exception:
                lab.diagnostics()
                raise
            finally:
                record.pop("boots")
                lab.stage = outer
    lab.require(len(meta["boots"]) == len(MODES) and not any(outer.iterdir()), "Tool comparison incomplete")
