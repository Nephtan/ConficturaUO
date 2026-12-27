"""Independently compare the whole v3 tool ledger with both imports, cold read and file backout."""
from collections import Counter
from copy import deepcopy
import re
import sys

import check_machine
import check_settings
from catalog_backout import CONTROL, ORDERED_TREE, TREE, PINS, CURRENT, ORDERED
from catalog_checks import measurements, difference
from catalog_pair import sample
from catalog_tools import WRITER, TREE as ORIGINAL, inputs
from check_scale import read
from market_window import manual_cut
from vendor_census import changes
from vendor_review import independent, recount, visible


def views(data):
    def digest(value):
        return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)

    args, builds, events = data["args"], data["toolBuilds"], data["boots"]
    assert data["success"] and args["slots"] and args["cold"] and args["source"] == "HEAD"
    assert (args["catalog_order"], args["probe"], args["people"], args["world"]) == ("tools", "CatalogPair", 0, "frozen")
    assert (args["arch"], args["cpu"], args["seconds"], args["periods"]) == ("x86", "dual", 8, 1)
    assert not any(args[key] for key in ("overlay", "profile", "keep_register", "reuse_register", "other_reader"))
    assert len(builds) == 5 and [b["index"] for b in events] == list(range(6))
    assert [b["save"] for b in events] == [True, True, False, False, False, False]
    assert all(b["forceCompile"] and not b.get("forced") and b["exit"] == 0xffffffff and manual_cut(b) for b in events)
    assert all(check_machine.published(b) for b in events[:2])
    assert all("pair" not in b and not b["strategies"] for b in events[2:])
    parent, child = events[0]["pair"], events[1]["pair"]
    assert data["parent"] == data["previousPair"] == parent and child == data["child"]
    assert [parent["sequence"], child["sequence"]] == [1, 2] and parent["files"] == child["files"] == 21
    assert parent["manifest"] != child["manifest"] and data["bytesHeld"] > 0
    first, second = data["parentFiles"], events[1]["closingFiles"]
    assert digest(first) and digest(second) and first != second
    assert [b.get("openingFiles") for b in events] == [None, first, second, first, first, first]
    assert [b["closingFiles"] for b in events] == [first, second, second, first, first, first]
    assert inputs(builds[0]) == inputs(builds[4]) and inputs(builds[1]) == inputs(builds[2])
    assert len({v["registryProof"]["inputs"] for v in builds}) == len({v["register"] for v in builds}) == 3
    assert builds[0]["coreInputs"] != builds[1]["coreInputs"] == builds[3]["coreInputs"]
    for j, record in enumerate(builds):
        indices = [[0], [1, 2], [3], [4], [5]][j]
        source = [WRITER, "HEAD", "HEAD", CONTROL, WRITER][j]
        assert record["success"] and record["indices"] == indices and record["head"] == data["head"]
        assert record["args"] == dict(args, source=source) and not record["edits"]
        assert record["source"] == (data["head"] if source == "HEAD" else source)
        assert record["dataTree"] == [ORIGINAL, ORDERED_TREE, ORDERED_TREE, TREE, ORIGINAL][j]
        proof = record["registryProof"]
        assert digest(record["register"]) and digest(proof["inputs"])
        assert "prior" not in proof and "original" not in proof and proof["files"] == (6765 if source == WRITER else 6766)
        assert record["closing"] == events[indices[-1]]["closingFiles"]
        assert record["probes"]["CatalogPair"] == "fadd4a2c77cb580cad136eda1dd507e939085f13bd0129cb10af52e1df338dd4"
        assert record["probes"]["VendorCensus"] == "9380b663f2610d61fb4796f66da1a5c0d489cd42ba505045527817d44f2ddefe"
        if source == WRITER:
            assert "armorerCatalog" not in record
            assert record["probes"]["catalogSite"] == "3ccf8661aa2ac0de89721a4a99299a9ce200c0a8cc04a6a63070daaee9da84c8"
            assert record["probes"]["catalogPosition"] == "e3539e0b2423a671ff909ce076f83ae7277cee41482d75bb46cc9af5c6b1cbd3"
        else:
            assert record["armorerCatalog"] == (ORDERED if source == "HEAD" else CURRENT)
            assert record["probes"]["catalogPosition"] == PINS[record["armorerCatalog"]][1]
            assert record["probes"]["catalogSite"] == "54619c2305cccbf0ee4c23b7dc40b2365d4902cdd2eb41bd49a38a65487abc09"
        if j == 0:
            assert record["input"] == dict(fixture="776c6ca5baccce38fb50d85c4c3543b164efb67a339be3223695d7b31e47d87e",
                                           included=19, originalAccounts=0)
        else:
            assert "input" not in record and record["opening"] == first
            assert record["restored"] == parent and record["matchedFiles"] == 43
        yield dict(record, boots=[events[i] for i in indices])


# All lines are argument-free GenericBuyInfo in this exact population. Check the
# native stock keys afresh using BinaryWriter's length-prefix and little-endian fields.
def check_keys(group):
    from base64 import b64encode
    from hashlib import sha256
    from struct import pack
    for shop in group["shops"].values():
        counts = Counter()
        for k, row in shop.asks.items():
            book, kind, product, art, hue, _, _, slots, args, amount, maximum = row
            assert kind == "Server.Mobiles.GenericBuyInfo" and not slots and not args
            payload = bytearray()
            for name in (shop.catalogs[book][0], kind, product):
                raw = name.encode()
                assert len(raw) < 128
                payload += bytes([len(raw)]) + raw
            payload += pack("<iiii", art, hue, slots, args)
            expected = b64encode(sha256(payload).digest()).decode()
            ordinal = counts[expected]
            assert k == expected + ("." + str(ordinal) if ordinal else "")
            counts[expected] += 1


TARGETS = {"SBAxeWeapon": ("Pickaxe", 22, 0xE86, "WarAxe"),
           "SBMiner": ("Pickaxe", 25, 0xE86, "Shovel"),
           "SBBlacksmith": ("Tongs", 13, 0xFBB, "SmithHammer"),
           "SBMetalShields": ("WoodenKiteShield", 70, 0x1B78, "MetalShield")}


def recover(original, seeded, candidate):
    expected = deepcopy(seeded)
    added = {}
    sites = Counter()
    assert original["shops"].keys() == seeded["shops"].keys()
    for uid, before in original["shops"].items():
        target = expected["shops"][uid]
        assert not before.absent and target.asks.keys() <= before.asks.keys()
        for n, (book, _, _, _) in enumerate(before.catalogs):
            family = book.removeprefix("Server.Mobiles.")
            if family not in TARGETS:
                continue
            sites[family] += 1
            assert target.catalogs[n][0] == book
            product, price, art, anchor = TARGETS[family]

            def rows(s, name):
                return [(key, row) for key, row in s.asks.items() if row[0] == n and row[2] == "Server.Items." + name]

            mandatory, = rows(before, anchor)
            assert rows(target, anchor) == [mandatory]
            choices = rows(before, product)
            if not choices:
                assert not rows(target, product)
                continue
            (key, row), = choices
            assert row[:-2] == (n, "Server.Mobiles.GenericBuyInfo", "Server.Items." + product, art, 0, price, 0, 0, 0)
            keys = list(before.asks)
            between = keys[keys.index(key)+1:keys.index(mandatory[0])]
            assert keys.index(key) < keys.index(mandatory[0])
            assert not between or (family == "SBAxeWeapon" and len(between) == 1 and
                                   before.asks[between[0]][2] == "Server.Items.LargeBattleAxe")
            if key in target.asks:
                assert rows(target, product) == choices
                continue
            assert not rows(target, product) and target.absent.pop(key) == row[-2:]
            entries = list(target.asks.items())
            next_key = next(k for k in between + [mandatory[0]] if k in target.asks)
            entries.insert(list(target.asks).index(next_key), (key, row))
            target.asks = dict(entries)
            target.sale += 1
            target.carried -= 1
            name, size, sales, count = target.catalogs[n]
            target.catalogs[n] = name, size+1, sales, count
            added[uid, family] = row[-2]
    assert sites == {"SBAxeWeapon": 71, "SBBlacksmith": 33, "SBMiner": 16, "SBMetalShields": 39}
    diff = difference(expected, candidate)
    assert not diff, diff
    return added


def outlet(group, names):
    return {uid for uid, shop in group["shops"].items() if any(r[2] in names for r in visible(shop))}


def bid(group, name):
    return {uid for uid, shop in group["shops"].items() if any(t == name for _, t in shop.bids)}


def verify(data):
    for build in views(data):
        assert check_machine.check(build)
        check_settings.check(build)
    logs = data["boots"]
    group = {"Blacksmith": 33, "Miner": 16, "IronWorker": 6, "Weaponsmith": 32}
    stages = [sample(b, form, group) for b, form in zip(logs, (
        "tools-parent", "tools-import", "v4", "tools-import", "tools-import", "v3"))]
    assert [counts for _, counts in stages] == [{v: 87} for v in (1, 3, 4, 3, 3, 3)]
    cuts = [cut for cut, _ in stages]
    for cut in cuts:
        check_keys(cut)
    raw = [recount(b) for b in logs]
    assert raw[1] == raw[2] == raw[3] and all(not difference(cuts[1], cuts[i]) for i in (2, 3))
    assert raw[1][3] == raw[4][3]
    for i, name in ((1, "ordered"), (4, "seeded"), (5, "restored")):
        delta = changes(cuts[0], cuts[i])
        count = independent(dict(boots=[logs[0], logs[i]]), delta)
        assert not count["lost"] and not count["changed"] and not delta["differentMap"]
        if i != 5:
            assert raw[0][2] == raw[i][2] and not count["new"]
        print(name, measurements(cuts[i]), dict(count), "shops with bid changes", delta["differentPurchasing"])
    added = recover(cuts[0], cuts[4], cuts[1])
    reverse = {(uid, k): quantity for uid, shop in cuts[4]["shops"].items() for k, quantity in shop.absent.items()
               if k not in cuts[1]["shops"][uid].absent}
    restored = {}
    for (uid, k), quantity in reverse.items():
        shop = cuts[1]["shops"][uid]
        row = shop.asks[k]
        assert row[-2:] == quantity and cuts[0]["shops"][uid].asks[k] == row
        restored[uid, shop.catalogs[row[0]][0].removeprefix("Server.Mobiles.")] = quantity[0]
    assert len(reverse) == len(added) and restored == added
    print("original", measurements(cuts[0]))
    print("recovered shelf count, units", len(added), sum(added.values()))
    for family in TARGETS:
        batch = [units for (_, book), units in added.items() if book == family]
        print(family, len(batch), sum(batch))
    for product in ("IronIngot", "WoodenKiteShield", "Pickaxe"):
        before, after = [bid(c, "Server.Items." + product) for c in cuts[:2]]
        print(product, "bid shops before, after, lost, gained", len(before), len(after), len(before-after), len(after-before))
    for goods in (("Pickaxe",), ("Shovel", "Pickaxe"), ("Tongs",), ("WoodenKiteShield",)):
        names = {"Server.Items." + n for n in goods}
        a, b, c, d = [outlet(cuts[i], names) for i in (0, 4, 1, 5)]
        assert a == c and b <= a
        print(goods, "positive parent/seeded/ordered/rollback", len(a), len(b), len(c), len(d))
    if data["args"]["label"] == "lw256":
        assert data["head"] == "43b63cdf354323e6b432ecf91d122edb1ff06ae2"
        assert len(added) == 40 and len({uid for uid, book in added}) == 30 and sum(added.values()) == 347
        assert added[65633, "SBAxeWeapon"] == 10 and (65610, "SBAxeWeapon") not in added
        for i in range(5):
            assert not any(r[2] == "Server.Items.Pickaxe" for r in cuts[i]["shops"][65610].asks.values())
    return cuts, added


def challenge(data, cuts, added):
    # Mutate one fact at a time. An inactive key is still a debt in the comparison.
    refused = 0
    for parent, field in [(data,k) for k in ("parentFiles","previousPair","child","parent","success")] + [
                (data["toolBuilds"][i], k) for i in range(5) for k in ("register","dataTree","source","indices")
            ] + [(b, k) for b in data["boots"] for k in ("save","closingFiles","forceCompile")]:
        original = parent[field]
        try:
            parent[field] = None
            list(views(data))
        except AssertionError:
            refused += 1
        else:
            raise AssertionError(field)
        finally:
            parent[field] = original
    assert refused == 43
    for family in sorted({book for _, book in added}):
        uid = next(k for k, book in added if book == family)
        shop = cuts[1]["shops"][uid]
        entry, = [k for k, r in shop.asks.items() if shop.catalogs[r[0]][0] == "Server.Mobiles."+family and
                   r[2] == "Server.Items."+TARGETS[family][0]]
        for field in ("price", "stock", "order", "bid", "clock", "omission"):
            other = deepcopy(shop)
            trial = {"shops": {**cuts[1]["shops"], uid: other}}
            if field == "price":
                row = other.asks[entry]
                other.asks[entry] = row[:5] + (row[5]+1,) + row[6:]
            elif field == "stock":
                row = other.asks[entry]
                other.asks[entry] = row[:-2] + (row[-2]-1, row[-1])
            elif field == "order":
                other.asks[entry] = other.asks.pop(entry)
            elif field == "bid":
                other.bids[next(iter(other.bids))] += 1
            elif field == "clock":
                other.ticks += 1
            else:
                other.absent[entry] = other.asks.pop(entry)[-2:]
            try:
                recover(cuts[0], cuts[4], trial)
            except AssertionError:
                refused += 1
            else:
                raise AssertionError((family, field))
    print("Rejected", refused, "changes")


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 2
    data = read(sys.argv[1])
    challenge(data, *verify(data))
