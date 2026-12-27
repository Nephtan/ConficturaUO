"""One real v3 Armorer snapshot, upgrade and backout on a zero-resident frozen copy."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from zipfile import ZipFile

import catalog_pair as pair
from catalog_checks import roles, difference
from matched import Parent, stage_files
import register

PREVIOUS = "ae1225bda5f1910256825806bedd2115cc3515a0"
TREE = "e1622e93fc106027a74a32ac0d6e93def7981ce3"
SHOP = "Data/Scripts/Mobiles/Base/ShopCatalog.cs"
PRIOR = "e9269f8df6df93cb428abc755ec7c68b5b5aa3a32d854be09cf1defba1d8ccb2"
CURRENT = "e6057ffcfae3a65e9ee9f62278fbb3ccc7d815ef95489ce81d742fdda653713a"
CSV = "docs/turn-based-combat/compatibility-register.csv"


def prior_bytes(lab, meta):
    head = meta["source"]
    lab.require(lab.git("rev-parse", "HEAD") == head and meta["dataTree"] == TREE and
                lab.git("merge-base", PREVIOUS, head) == PREVIOUS and not meta["edits"] and
                lab.git("diff", "--name-only", PREVIOUS, head, "--", "Data", lab.register, lab.inventory,
                        "Info/settings.xml", "Info/colors.set", "Spawns", "*.dll") == SHOP, "Different build inputs")
    data = subprocess.check_output(["git", "archive", "--format=zip", PREVIOUS, SHOP], cwd=lab.root, timeout=30)
    with ZipFile(BytesIO(data)) as z:
        old = z.read(SHOP)
    lab.require(sha256(old).hexdigest() == PRIOR and meta["armorerCatalog"] == CURRENT, "Catalog pin")
    return old


def install(lab, meta):
    lab.require(__debug__, "Catalog checks require assertions")
    old = prior_bytes(lab, meta)
    target = lab.safe(lab.stage / SHOP)
    lab.require(lab.sha(target) == CURRENT, "Unexpected reader")
    # Count the same roles independently of the older code's narrower Applies.
    for name, count in (("VendorCensus", 1), ("CatalogPair", 2)):
        f = lab.safe(lab.stage / lab.SCRIPT / ("LW" + name + ".cs"))
        raw = f.read_bytes()
        site = b"!ShopCatalog.Applies(shop)"
        lab.require(raw.count(site) == count, "Census scope")
        raw = raw.replace(site, b"(!ShopCatalog.Applies(shop) && shop.GetType() != typeof(Armorer))")
        if name == "VendorCensus":
            site = b"bool writing = index == 0 || index == 1 || index == 3;"
            lab.require(raw.count(site) == 1, "Census schedule")
            raw = raw.replace(site, b"bool writing = index == 0 || index == 1;")
        lab.atomic(f, raw)
        meta["probes"][name] = lab.sha(f)
    lab.atomic(target, old)
    lab.require(lab.sha(target) == PRIOR, "Prior writer not selected")
    meta["backout"] = dict(driver=lab.sha(Path(__file__)), previous=PREVIOUS, readers=[PRIOR])


def ledger(shop):
    return shop.absent | {key: row[-2:] for key, row in shop.asks.items()}


def reconcile(old, imported, legacy=False):
    """Unrecorded membership can change. A carried debt cannot disappear."""
    assert not difference(pair.existing(old), pair.existing(imported))
    assert old["shops"].keys() == imported["shops"].keys()
    dormant = extra = 0
    for serial, before in old["shops"].items():
        after = imported["shops"][serial]
        assert (after.name, after.ticks, after.clock) == (before.name, before.ticks, before.clock)
        prior, actual = ledger(before), ledger(after)
        assert all(actual.get(k) == value for k, value in prior.items())
        if not legacy:
            assert prior == actual
        dormant += len(before.asks.keys() - after.asks.keys())
        extra += len(actual.keys() - prior.keys())
    return dict(withdrawn=dormant, unbacked=extra)


def compare(lab, args, meta, env):
    first, = meta["boots"]
    group = roles(meta)
    original, versions = pair.sample(first, "parent3", group)
    lab.require(versions == {1: 107}, "Unexpected frozen addresses")
    parent = Parent(lab, first["pair"])
    report = meta["backout"]
    target = lab.safe(lab.stage / SHOP)
    csv = lab.safe(lab.stage / CSV)
    old, registry = target.read_bytes(), csv.read_bytes()
    lab.require(sha256(old).hexdigest() == PRIOR and sha256(registry).hexdigest() == meta["register"],
                "Unmatched previous build")
    report.update(parent=parent.pair, files=len(parent.hashes), bytesHeld=sum(map(len, parent.blocks.values())))

    def launch(mode, start, write=False):
        last = mode == "v3"
        lab.require(lab.verify_pair() == start and (not last or start == parent.pair), "Wrong generation")
        digest = lab.sha(target)
        proof = meta if last else report
        lab.require(digest == (PRIOR if last else CURRENT) and lab.sha(csv) == proof["register"],
                    "Mismatched catalog or compatibility proof")
        report["readers"].append(digest)
        lab.launch(meta, args, env, len(meta["boots"]), write)
        b = meta["boots"][-1]
        lab.require(lab.verify_pair() == (b["pair"] if write else start), "Changed closing generation")
        return pair.sample(b, mode, group)[0]

    # Only this one file differs between staged script sets. Build a fresh register for the new one.
    lab.available(lab.port)
    new = (lab.root / SHOP).read_bytes()
    lab.require(sha256(new).hexdigest() == CURRENT and lab.verify_pair() == parent.pair, "Candidate changed")
    lab.atomic(target, new)
    register.install(lab, args, report, env)
    lab.require(report["registryProof"]["inputs"] != meta["registryProof"]["inputs"] and
                report["registryProof"]["files"] == meta["registryProof"]["files"], "Catalog proof unchanged")
    upgraded = launch("import", parent.pair, True)
    report["migration"] = reconcile(original, upgraded)
    child = report["child"] = meta["boots"][1]["pair"]
    report["previousPair"] = lab.verify_pair(previous=True)
    lab.require(child["sequence"] == 2 and report["previousPair"] == parent.pair, "Wrong predecessor")
    cold = launch("v4", child)
    lab.require(not difference(upgraded, cold), "Cold purchase or stock changed")
    parent.restore(lab, child)
    again = launch("import", parent.pair)
    lab.require(not difference(upgraded, again), "Rerolled import")
    # A readable v4 predecessor pointer alone is insufficient. Require the complete original pair.
    lab.available(lab.port)
    lab.require(stage_files(lab) == parent.hashes and lab.verify_pair() == parent.pair, "Restored files differ")
    report["matchedFiles"] = len(parent.hashes)
    lab.atomic(target, old)
    lab.atomic(csv, registry)
    proof = register.proof(lab)
    lab.require(all(meta["registryProof"][k] == v for k, v in proof.items()), "Changed rollback scripts")
    report["restoredInputs"] = proof["inputs"]
    report["restored"] = lab.verify_pair()
    previous = launch("v3", parent.pair)
    report["legacy"] = reconcile(original, previous, legacy=True)
    lab.require(stage_files(lab) == parent.hashes, "Rollback changed files")
    print("Catalog rollback", report["migration"], report["legacy"], flush=True)
