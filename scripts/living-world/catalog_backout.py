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

CONTROL = "b04b1a1d5de74c555b9f7759c789483190cacc3e"
ORDERED_TREE = "1cb16a5062c18e140eb8b50713b30c10c0c6489b"
ORDERED = "98d02b6ee421d011d344f8a0ef55766f83c70a70aa155cf20bc633c5a63f1171"
SHORTAGES = "Data/Scripts/Mobiles/Base/ShopShortages.cs"
SALES = "Data/Scripts/Mobiles/Base/StoreSalesList.cs"
FILES = (SHOP, SHORTAGES, SALES)
LEGACY_PAIR = ("355d7ebf8e4cb46f367428de642797edc8d39dd09f8867884bbf94dbeee46596",
               "6537e29a53971657225139ccbabe02bd4a3eecccb3755f3959bab438e464bf10")
PINS = {PRIOR: [PRIOR, *LEGACY_PAIR], CURRENT: [CURRENT, *LEGACY_PAIR],
        ORDERED: [ORDERED, "fcaa5664001ced58b604df14ffb0b128eec093c386e9822c3dfc4608420abfb3",
                  "8232a655710703b3dcf4fdb38dad328d6b857037c628de83c255a5bbc1005969"]}
SCHEDULE = (("parent3", PRIOR, True), ("import", ORDERED, True), ("v4", ORDERED, False),
            ("import", ORDERED, False), ("import", CURRENT, False), ("v3", PRIOR, False))


def census(lab, raw):
    # Only this comparison has a sixth boot. Keep ordinary five-boot forks untouched.
    tests = " || ".join("index == " + str(i) for i, (_, _, write) in enumerate(SCHEDULE) if write)
    for old, new in ((b"bool writing = index == 0 || index == 1 || index == 3;",
                      ("bool writing = " + tests + ";").encode()),
                     (b"const int last = 4;", ("const int last = %d;" % (len(SCHEDULE)-1)).encode())):
        lab.require(raw.count(old) == 1, "Census schedule")
        raw = raw.replace(old, new)
    return raw


def archive(lab, source, pin):
    data = subprocess.check_output(["git", "archive", "--format=zip", source, *FILES], cwd=lab.root, timeout=30)
    with ZipFile(BytesIO(data)) as z:
        raw = {key: z.read(key) for key in FILES}
    raw[SHORTAGES] = pair.positions(lab, raw[SHORTAGES])
    lab.require([sha256(raw[key]).hexdigest() for key in FILES] == PINS[pin], "Changed catalog archive")
    return raw


def pins(lab):
    return [lab.sha(lab.safe(lab.stage / key)) for key in FILES]


def select(lab, source, pin):
    lab.available(lab.port)
    for key, content in archive(lab, source, pin).items():
        lab.atomic(lab.safe(lab.stage / key), content)
    lab.require(pins(lab) == PINS[pin], "Unmatched catalog source")


def install(lab, meta):
    lab.require(__debug__, "Catalog checks require assertions")
    head = meta["source"]
    lab.require(lab.git("rev-parse", "HEAD") == head and meta["dataTree"] == ORDERED_TREE and
                meta["armorerCatalog"] == ORDERED and pins(lab) == PINS[ORDERED] and
                lab.git("rev-parse", CONTROL + ":Data") == TREE and not meta["edits"], "Unexpected reader")
    for base in (PREVIOUS, CONTROL):
        lab.require(lab.git("merge-base", base, head) == base and
                    lab.git("diff", "--name-only", base, head, "--", "Data", lab.register, lab.inventory,
                            "Info/settings.xml", "Info/colors.set", "Spawns", "*.dll").splitlines() == list(FILES),
                    "Different build inputs")
    # Count the same roles independently of the older code's narrower Applies.
    for name, count in (("VendorCensus", 1), ("CatalogPair", 2)):
        f = lab.safe(lab.stage / lab.SCRIPT / ("LW" + name + ".cs"))
        raw = f.read_bytes()
        site = b"!ShopCatalog.Applies(shop)"
        lab.require(raw.count(site) == count, "Census scope")
        raw = raw.replace(site, b"(!ShopCatalog.Applies(shop) && shop.GetType() != typeof(Armorer))")
        if name == "VendorCensus":
            raw = census(lab, raw)
        lab.atomic(f, raw)
        meta["probes"][name] = lab.sha(f)
    select(lab, PREVIOUS, PRIOR)
    meta["probes"]["catalogPosition"] = PINS[PRIOR][1]
    meta["backout"] = dict(driver=lab.sha(Path(__file__)), previous=PREVIOUS, readers=[PRIOR],
                           staged=[pins(lab)], control={"source": CONTROL})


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
    csv = lab.safe(lab.stage / CSV)
    registry = csv.read_bytes()
    lab.require(pins(lab) == PINS[PRIOR] and sha256(registry).hexdigest() == meta["register"],
                "Unmatched previous build")
    report.update(parent=parent.pair, files=len(parent.hashes), bytesHeld=sum(map(len, parent.blocks.values())))

    control = report["control"]

    def launch(mode, start, write=False, digest=ORDERED):
        lab.require(SCHEDULE[len(meta["boots"])] == (mode, digest, write), "Unregistered catalog opening")
        lab.require(lab.verify_pair() == start and (digest == ORDERED or
                    (not write and start == parent.pair and stage_files(lab) == parent.hashes)), "Wrong generation")
        proof = {PRIOR: meta, ORDERED: report, CURRENT: control}[digest]
        active = pins(lab)
        lab.require(active == PINS[digest] and lab.sha(csv) == proof["register"],
                    "Mismatched catalog or compatibility proof")
        report["readers"].append(digest)
        report["staged"].append(active)
        lab.launch(meta, args, env, len(meta["boots"]), write)
        b = meta["boots"][-1]
        lab.require(lab.verify_pair() == (b["pair"] if write else start), "Changed closing generation")
        return pair.sample(b, mode, group)[0]

    # Save once with the corrected reader. The other readers can see only the original parent.
    select(lab, meta["source"], ORDERED)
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
    select(lab, CONTROL, CURRENT)
    register.install(lab, args, control, env)
    lab.require(len({p["registryProof"]["inputs"] for p in (meta, report, control)}) == 3 and
                control["registryProof"]["files"] == meta["registryProof"]["files"], "Control proof unchanged")
    control["restored"] = lab.verify_pair()
    baseline = launch("import", parent.pair, digest=CURRENT)
    control["migration"] = reconcile(original, baseline)
    lab.require(stage_files(lab) == parent.hashes, "Control changed files")
    select(lab, PREVIOUS, PRIOR)
    lab.atomic(csv, registry)
    proof = register.proof(lab)
    lab.require(all(meta["registryProof"][k] == v for k, v in proof.items()), "Changed rollback scripts")
    report["restoredInputs"] = proof["inputs"]
    report["restored"] = lab.verify_pair()
    previous = launch("v3", parent.pair, digest=PRIOR)
    report["legacy"] = reconcile(original, previous, legacy=True)
    lab.require(stage_files(lab) == parent.hashes, "Rollback changed files")
    print("Catalog rollback", report["migration"], report["legacy"], flush=True)
