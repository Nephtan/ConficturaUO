"""Fork from one v4 parent. The control downgrades only the newly tested role."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re

from matched import Parent
import vendor_census
from catalog_checks import pilot, difference, measurements, roles
from vendor_review import independent


def positions(lab, data):
    body = data.replace(b"\r\n", b"\n")
    anchor = b"                int missing = reader.ReadEncodedInt();\n                if (lists == null"
    lab.require(body.count(anchor) == 1, "Catalog comparison site")
    return body.replace(anchor, anchor.replace(b"\n", b"\n                LW.CatalogPair.Position(index, missing);\n"))


def install(lab, meta, env):
    backout = meta["args"]["catalog_order"] == "backout"
    tools = meta["args"]["catalog_order"] == "tools"
    if tools:
        import catalog_tools
    writer = tools and meta["source"] == catalog_tools.WRITER
    lab.require(writer or "armorerCatalog" in meta, "Missing Armorer reader")
    env["LW_CATALOG_FORMAT"] = "parent"
    lab.install(meta, "VendorCensus")
    witness = lab.safe(lab.stage / lab.SCRIPT / "LWVendorCensus.cs")
    lab.atomic(witness, b"#define CATALOG_PAIR\n"+witness.read_bytes())
    meta["probes"]["VendorCensus"] = lab.sha(witness)
    path = lab.safe(lab.stage / lab.SCRIPT / "Mobiles/Base/BaseVendor.cs")
    body = path.read_bytes().replace(b"\r\n", b"\n")

    def replace(site, changed):
        nonlocal body
        lab.require(body.count(site) == 1, "Catalog comparison site")
        body = body.replace(site, changed)

    if writer:
        original = b"writer.Write((int)3); // version\n            ShopShortages.Write(writer, SBInfos, m_AbsentStock, m_LastRestock);"
        replace(original, original+b'\n            LW.CatalogPair.Note(this, "write", 3);')
        select = b"int version = reader.ReadInt();\n            LoadSBInfo();"
        replace(select, select+b'\n            LW.CatalogPair.Note(this, "read", version);')
        read = b"m_AbsentStock = ShopShortages.Read(reader, version, SBInfos, ref m_LastRestock);"
    else:
        select = b"bool restore = reader != null && ShopCatalog.Applies(this);"
        replace(select, b'LW.CatalogPair.Note(this, reader == null ? "build" : "read", version);\n            '+
                (select if backout or tools else select[:-1]+b" && !(version == 3 && LW.CatalogPair.Legacy(this));"))
        select = b"bool catalog = ShopCatalog.Applies(this);"
        if not backout and not tools:
            replace(select, select[:-1]+b" && !LW.CatalogPair.Legacy(this);")
        wrote = b"ShopCatalog.Write(writer, SBInfos);"
        replace(wrote, wrote+b'\n            LW.CatalogPair.Note(this, "write", catalog ? 4 : 3);')
        read = b"BuildSBInfo(reader, version);"
    # Bind each legacy address to the actual reader, without seeking in a save.
    replace(b"            "+read, b"""            BaseVendor previous = LW.CatalogPair.Importing;
            LW.CatalogPair.Importing = this;
            try
            {
                """+read+b"""
            }
            finally
            {
                LW.CatalogPair.Importing = previous;
            }""")
    for signature, kind in ((b"internal void RefreshShop(Mobile from)", b"refresh"),
                            (b"public virtual void Restock()", b"restock"),
                            (b"public virtual bool OnBuyItems(Mobile buyer, List<BuyItemResponse> list)", b"buy"),
                            (b"public virtual bool OnSellItems(Mobile seller, List<SellItemResponse> list)", b"sell")):
        site = signature+b"\n        {"
        replace(site, site+b'\n            LW.CatalogPair.Note(this, "'+kind+b'", 0);')
    lab.atomic(path, body)
    meta["probes"]["catalogSite"] = lab.sha(path)
    path = lab.safe(lab.stage / lab.SCRIPT / "Mobiles/Base/ShopShortages.cs")
    lab.atomic(path, positions(lab, path.read_bytes()))
    meta["probes"]["catalogPosition"] = lab.sha(path)
    if backout:
        import catalog_backout
        catalog_backout.install(lab, meta)
    elif tools:
        catalog_tools.observe(lab, meta)


def collect(lab, event, folder):
    vendor_census.collect(event, lab.safe(folder / "vendors.tsv"), "end" if event["save"] else "started")
    lines = lab.safe(folder / "catalog-events.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(lines) <= 2000 and all(re.fullmatch(
        r"(?:read|write|build|see|refresh|restock|buy|sell)\t[0-9]+\t[0-4]|position\t[0-9]+\t[0-9]+\t[0-9]+", row)
        for row in lines),
        "Malformed catalog events")
    event["catalogEvents"] = lines


def sample(boot, mode, expected_roles):
    raw = boot["vendors"]
    assert sha256(("\n".join(raw)+"\n").encode()).hexdigest() == boot["catalogHash"]
    assert boot["rows"] and all(not any(r[key] for key in ("clients", "carry", "bodies", "residents"))
                                for r in boot["rows"])
    write = boot["save"]
    result = vendor_census.parse(raw, boot["index"], "end" if write else "started")
    group = pilot(result, expected_roles)
    assert len(group["shops"]) == len(result["shops"])
    stages = {uid: [] for uid in group["shops"]}
    limited = "Armorer" in expected_roles
    positions = {}
    for line in boot["catalogEvents"]:
        if line.startswith("position\t"):
            uid, address, missing = map(int, line.split("\t")[1:])
            assert (limited and mode in ("parent", "parent3") or mode == "tools-parent") and stages[uid] == [("read", 1)]
            assert address > 0 and missing > 0 and (uid, address) not in positions
            positions[uid, address] = missing
            continue
        kind, uid, version = line.split("\t")
        stages[int(uid)].append((kind, int(version)))
    versions = Counter()
    for uid, trace in stages.items():
        version = trace[0][1]
        versions[version] += 1
        shop = group["shops"][uid]
        armor = limited and shop.name == "Server.Mobiles.Armorer"
        old = (mode == "v3" and (not limited or armor)) or (mode == "parent3" and armor)
        if mode in ("parent", "parent3", "tools-parent"):
            old = old or mode == "tools-parent"
            assert write and version in (0, 1, 2, 3)
            if (limited or mode == "tools-parent") and version == 1:
                index = Counter()
                for row in shop.asks.values():
                    book = row[0]
                    key = uid, 1 + book + index[book]*shop.lists
                    index[book] += 1
                    assert row[-1] - row[-2] == positions.pop(key, 0), ("legacy deficit", key)
        elif mode == "tools-import":
            assert version == 3
        elif mode == "import":
            assert version == (3 if armor else 4)
        else:
            assert version == (3 if not write and old else 4)
        expected = [("read", version), ("see", 0)]
        if write:
            expected.append(("write", 3 if old else 4))
        assert trace == expected, (uid, trace)
    assert not positions, ("unplaced legacy stock", positions)
    return group, versions


def order(data):
    name = data["args"]["catalog_order"]
    assert name in ("forward", "reverse")
    return ("v3", "v4") if name == "forward" else ("v4", "v3")


def compare(lab, args, meta, env):
    if args.catalog_order == "backout":
        import catalog_backout
        return catalog_backout.compare(lab, args, meta, env)
    first = meta["boots"][0]
    prior, imports = sample(first, "parent", roles(meta))
    origin = Parent(lab, first["pair"])
    current = origin.pair
    manifest = meta["catalogPair"] = dict(driver=lab.sha(Path(__file__)), parent=current, arms=[],
                                         files=len(origin.hashes), bytesHeld=sum(map(len, origin.blocks.values())))
    print("Pilot parent", measurements(prior), "legacy versions", dict(imports), flush=True)
    for i, name in enumerate(order(meta)):
        if i:
            origin.restore(lab, current)
        current = origin.pair
        arm = dict(name=name, start=current, indices=[])
        manifest["arms"].append(arm)
        env["LW_CATALOG_FORMAT"] = name
        for write in (True, False):
            lab.require(lab.verify_pair() == current, "Catalog generation changed")
            idx = len(meta["boots"])
            arm["indices"].append(idx)
            lab.launch(meta, args, env, idx, write)
            event = meta["boots"][-1]
            group, versions = sample(event, name, roles(meta))
            if write:
                lab.require(not difference(prior, group), "Catalog prewrite mismatch")
                before = group
                current = event["pair"]
                lab.require(current["sequence"] == origin.pair["sequence"] + 1, "Catalog generation jump")
            else:
                errors = difference(before, group)
                print(name, "cold differences", dict(errors), flush=True)
                lab.require(name != "v4" or not errors, "Catalog persistence failed")
                lab.require(not difference(existing(before), existing(group)), "Existing pilot drift")
            lab.require(lab.verify_pair() == current, "Catalog closing generation drift")
        arm["end"] = current


def existing(cut):
    return {"shops": {uid: s for uid, s in cut["shops"].items() if s.name != "Server.Mobiles.Armorer"}}


def views(data):
    assert data["success"] and data["args"]["probe"] == "CatalogPair" and len(data["boots"]) == 5
    first, *others = data["boots"]
    fork = data["catalogPair"]
    assert fork["parent"] == first["pair"] and fork["parent"]["sequence"] == 1
    assert len(fork["arms"]) == 2 and fork["files"] == 43 and fork["bytesHeld"] > 0
    for i, name in enumerate(order(data)):
        arm = fork["arms"][i]
        events = [first] + others[i*2:i*2+2]
        assert arm["name"] == name and arm["start"] == first["pair"] and arm["end"] == events[1]["pair"]
        assert arm["end"]["sequence"] == 2 and [b["save"] for b in events] == [True, True, False]
        assert arm["indices"] == [1+2*i, 2+2*i] and [b["index"] for b in events] == [0] + arm["indices"]
        branch = {k: v for k, v in data.items() if k != "catalogPair"}
        branch["boots"] = events
        yield name, branch


def check(data):
    a = data["args"]
    assert not data["edits"] and a["slots"] and a["world"] == "frozen" and a["seconds"] == 8
    assert a["arch"] == "x86" and a["cpu"] == "dual" and a["cold"] and not a["people"]
    base = data["boots"][0]
    parent, origins = sample(base, "parent", roles(data))
    print(a["label"], "imports", dict(origins), measurements(parent))
    for name, branch in views(data):
        _, before, cold = branch["boots"]
        left, _ = sample(before, name, roles(data))
        right, _ = sample(cold, name, roles(data))
        assert not difference(parent, left)
        changes = vendor_census.changes(left, right)
        raw = independent(dict(boots=[before, cold]), changes)
        mismatch = difference(left, right)
        if "armorerCatalog" in data:
            assert not difference(existing(left), existing(right))
        print(name, "ordered mismatches", dict(mismatch), "raw", dict(raw), "retail and bid shifts",
              changes["differentActiveRetail"], changes["differentPurchasing"])
        if name == "v4":
            assert not mismatch
    return parent, origins


if __name__ == "__main__":
    import sys
    from check_scale import read
    assert __debug__
    starts = []
    for arg in sys.argv[1:]:
        data = read(arg)
        parent, versions = check(data)
        if starts:
            previous, prior = starts[0]
            assert versions == prior
            skew = difference(previous, parent)
            # Earlier records have no clock. No claim of matched elapsed time across independent imports.
            print("first-import differences", dict(skew))
            assert not difference(previous, parent, True)
            if set(versions) == {3}:
                assert not skew
        starts.append((parent, versions))
