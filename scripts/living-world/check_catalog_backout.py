"""Rebuild both directions of the v3 Armorer upgrade from nonprivate receipts."""
import sys

from catalog_backout import CURRENT, PRIOR, PREVIOUS, TREE, reconcile
from catalog_backout import CONTROL, ORDERED_TREE, ORDERED, PINS
from catalog_pair import sample, existing
from catalog_checks import roles, difference, measurements
from check_armor_buyer import armor, shield, SHIELD
from check_machine import published
from check_scale import read
from market_window import manual_cut
from vendor_census import changes
from vendor_review import independent, recount


def snapshots(data):
    a, job, boots = data["args"], data["backout"], data["boots"]
    assert data["success"] and data["dataTree"] in (TREE, ORDERED_TREE) and not data["edits"]
    corrected = data["dataTree"] == ORDERED_TREE
    assert a["probe"] == "CatalogPair" and a["catalog_order"] == "backout" and a["slots"] and a["cold"]
    assert (a["world"], a["arch"], a["cpu"], a["people"], a["seconds"]) == ("frozen", "x86", "dual", 0, 8)
    assert not a["overlay"] and not a["reuse_register"] and not a["keep_register"] and not a["other_reader"]
    assert data["input"] == dict(fixture="776c6ca5baccce38fb50d85c4c3543b164efb67a339be3223695d7b31e47d87e",
                                 included=19, originalAccounts=0)
    assert data["head"] == data["source"] and job["previous"] == PREVIOUS
    assert data["armorerCatalog"] == (ORDERED if corrected else CURRENT)
    readers = [PRIOR, ORDERED, ORDERED, ORDERED, CURRENT, PRIOR] if corrected else [
        PRIOR, CURRENT, CURRENT, CURRENT, PRIOR]
    assert job["readers"] == readers
    assert [b["index"] for b in boots] == list(range(len(readers)))
    assert [b["save"] for b in boots] == [True, True] + [False] * (len(readers)-2)
    if corrected:
        assert job["staged"] == [PINS[k] for k in readers]
        base = job["control"]
        assert base["source"] == CONTROL and base["restored"] == job["parent"]
        proofs = [data, job, base]
        assert len({p["register"] for p in proofs}) == len({p["registryProof"]["inputs"] for p in proofs}) == 3
        assert all(p["registryProof"]["files"] == 6766 for p in proofs)
    # Session.End calls Core.Kill(false). Verify the native cuts independently of the process code.
    assert all(b["forceCompile"] and b["exe"] == data["exe"] and b["exit"] == 0xffffffff for b in boots)
    assert all(not b.get("forced") and manual_cut(b) for b in boots)
    assert all("pair" not in b and not b["strategies"] for b in boots[2:])
    assert all(published(b) for b in boots[:2])
    assert job["parent"] == job["restored"] == job["previousPair"] == boots[0]["pair"]
    assert job["child"] == boots[1]["pair"] and job["child"]["sequence"] == 2
    assert job["parent"]["sequence"] == 1 and job["files"] == job["matchedFiles"] == 43
    assert job["parent"]["files"] == job["child"]["files"] == 21
    assert job["child"]["manifest"] != job["parent"]["manifest"]
    assert data["registryProof"]["files"] == job["registryProof"]["files"]
    assert data["registryProof"]["inputs"] == job["restoredInputs"] != job["registryProof"]["inputs"]
    assert data["register"] != job["register"] and job["bytesHeld"] > 0
    modes = ["parent3", "import", "v4", "import"] + (["import"] if corrected else []) + ["v3"]
    stages = [sample(b, mode, roles(data)) for b, mode in zip(boots, modes)]
    assert [t for _, t in stages] == [{1:107}, {3:20, 4:87}, {4:107}] + [{3:20, 4:87}] * (len(modes)-3)
    return [cut for cut, _ in stages]


def recover(parent, baseline, actual):
    """Independently insert only the proven parent shield rows into a copy of the seeded imports."""
    from copy import deepcopy
    expected = deepcopy(baseline)
    assert not difference(existing(parent), existing(baseline))
    gained = {}
    for uid, before in armor(parent)["shops"].items():
        destination = expected["shops"][uid]
        def choices(shop, product):
            return [(k, r) for k, r in shop.asks.items() if r[2] == "Server.Items." + product]
        mandatory, = choices(before, "MetalShield")
        assert choices(destination, "MetalShield") == [mandatory] and not before.absent
        rows = choices(before, "WoodenKiteShield")
        assert len(rows) <= 1
        if not rows:
            assert not choices(destination, "WoodenKiteShield")
            continue
        (key, row), = rows
        assert row[:-2] == (3, "Server.Mobiles.GenericBuyInfo", SHIELD, 0x1B78, 0, 70, 0, 0, 0)
        assert list(before.asks).index(key) + 1 == list(before.asks).index(mandatory[0])
        if key in destination.asks:
            assert destination.asks[key] == row
            continue
        assert destination.absent.pop(key) == row[-2:]
        entries = list(destination.asks.items())
        entries.insert(entries.index(mandatory), (key, row))
        destination.asks = dict(entries)
        destination.sale += 1
        destination.carried -= 1
        name, size, sales, count = destination.catalogs[3]
        destination.catalogs[3] = name, size + 1, sales, count
        gained[uid] = row[-2]
    delta = difference(expected, actual)
    assert not delta, delta
    return gained


def verify(data):
    cuts = snapshots(data)
    logs = data["boots"]
    job = data["backout"]
    records = [recount(b) for b in logs]
    assert records[1] == records[2] == records[3]
    assert all(not difference(cuts[1], cuts[i]) for i in (2, 3))
    # Rejoin every retained amount and limit even when a line is no longer on sale.
    comparisons = [(1, "migration"), (-1, "legacy")]
    if data["dataTree"] == ORDERED_TREE:
        comparisons.append((4, "control"))
    for i, key in comparisons:
        actual = reconcile(cuts[0], cuts[i], legacy=i == -1)
        assert actual == (job[key]["migration"] if key == "control" else job[key])
        counts = independent(dict(boots=[logs[0], logs[i]]), changes(cuts[0], cuts[i]))
        assert (counts["new"], counts["left"]) == (actual["unbacked"], actual["withdrawn"])
        assert not counts["changed"] and not counts["lost"]
        print(key, dict(counts))
    # Start with the restored view and remove only its previously absent keys.
    for serial, original in records[0][2].items():
        assert records[1][2][serial] == original
        assert {k: v for k, v in records[-1][2][serial].items() if k in original} == original
    armorers = [armor(c) for c in cuts]
    bids = [shield(log["vendors"], cut) for log, cut in zip(logs, armorers)]
    print("Armorers", [measurements(c) for c in armorers])
    print("shield membership", [(len(s), 65609 in s) for s in bids])
    assert bids[1] == bids[2] == bids[3]
    supply = [{uid for uid, s in group["shops"].items()
               if any(r[2] == SHIELD and r[-2] > 0 for r in s.asks.values())} for group in armorers]
    print("shield retail", [len(s) for s in supply])
    assert supply[1] == supply[2] == supply[3] and supply[1] <= supply[0]
    assert all(r[-2] > 0 for s in armorers[0]["shops"].values() for r in s.asks.values())
    assert not any(s.absent for s in armorers[0]["shops"].values())
    if data["dataTree"] == ORDERED_TREE:
        added = recover(cuts[0], cuts[4], cuts[1])
        assert supply[0] == supply[1] and supply[4] <= supply[0] and added.keys() == supply[1] - supply[4]
        assert bids[4] == bids[1]
        print("Newly retained", len(added), sum(added.values()), "units", "buyers left", len(bids[0]-bids[1]),
              "entered", len(bids[1]-bids[0]))
    if data["args"]["label"] == "lw250":
        assert [len(s) for s in supply] == [10, 1, 1, 1, 10]
        assert [len(s) for s in bids] == [12, 12, 12, 12, 14]
        assert len(bids[0] & bids[1]) == 6
        assert [65609 in s for s in bids] == [False, True, True, True, False]
        assert [len(c["shops"][65609].asks) for c in armorers] == [44,22,22,22,48]
    return cuts


def challenge(data, cuts):
    from copy import deepcopy

    def reject(fn):
        try:
            fn()
        except AssertionError:
            return 1
        raise AssertionError("Invalid recovery proof accepted")

    job = data["backout"]
    wrong = [("restored", job["child"]), ("parent", job["child"]), ("previousPair", job["child"]),
             ("child", job["parent"]), ("matchedFiles", 42), ("readers", [PRIOR]*5),
             ("readers", [PRIOR, CURRENT, PRIOR, CURRENT, PRIOR]), ("restoredInputs", job["registryProof"]["inputs"]),
             ("register", data["register"])]
    refused = sum(reject(lambda: snapshots(dict(data, backout=dict(job, **{k: v})))) for k, v in wrong)
    # A dormant quantity must remain conserved even when it cannot be offered.
    uid = next(k for k, s in armor(cuts[1])["shops"].items() if s.absent)
    changed = deepcopy(cuts[1])
    shop = changed["shops"][uid]
    key, (amount, limit) = shop.absent.popitem()
    refused += reject(lambda: reconcile(cuts[0], changed))
    shop.absent[key] = amount, limit + 1
    refused += reject(lambda: reconcile(cuts[0], changed))
    shop.absent[key] = amount, limit
    shop.ticks += 1
    refused += reject(lambda: reconcile(cuts[0], changed))
    shop.ticks -= 1
    shop.absent["unrecorded"] = 1, 1
    refused += reject(lambda: reconcile(cuts[0], changed))
    assert refused == 13
    if data["dataTree"] == ORDERED_TREE:
        base = job["control"]
        for defect in ({"source": PREVIOUS}, {"restored": job["child"]}, {"register": data["register"]},
                       {"registryProof": job["registryProof"]}):
            bad = dict(job, control=dict(base, **defect))
            refused += reject(lambda: snapshots(dict(data, backout=bad)))
        wrong = deepcopy(job)
        wrong["staged"][5][2] = PINS[ORDERED][2]
        refused += reject(lambda: snapshots(dict(data, backout=wrong)))
        # Membership alone cannot detect a changed bid, price, clock or reordered catalog.
        for field in ("bid", "retail", "clock", "order", "carry"):
            trial = deepcopy(cuts[1])
            s = armor(trial)["shops"][uid]
            if field == "bid":
                s.bids[next(iter(s.bids))] += 1
            elif field == "retail":
                k, v = next(iter(s.asks.items()))
                s.asks[k] = v[:5] + (v[5]+1,) + v[6:]
            elif field == "clock":
                s.ticks += 1
            elif field == "order":
                s.asks = dict(reversed(s.asks.items()))
            else:
                s.absent.popitem()
            refused += reject(lambda: recover(cuts[0], cuts[4], trial))
        assert refused == 23
    print("Rejected", refused)


def interrupted(data):
    # No rollback or full settings credit. Accept only the five closed observations.
    assert not data["success"] and data["stop"] == "Settings missing cut" and data["args"]["label"] == "lw252"
    assert data["source"] == "deddd5eac5c1ebf66fc562e57235c1d7eb57ba32" and data["dataTree"] == ORDERED_TREE
    boots, job = data["boots"], data["backout"]
    assert [b["index"] for b in boots] == list(range(6)) and "legacy" not in job
    assert boots[5]["exit"] == 0xe0434352 and not boots[5]["save"] and not boots[5]["rows"]
    assert "vendors" not in boots[5] and "configuration" not in boots[5]
    readers = [PRIOR, ORDERED, ORDERED, ORDERED, CURRENT, PRIOR]
    assert job["readers"] == readers and job["staged"] == [PINS[k] for k in readers]
    assert job["restored"] == job["parent"] == job["previousPair"] == boots[0]["pair"] == job["control"]["restored"]
    assert job["matchedFiles"] == 43 and job["child"] == boots[1]["pair"]
    assert [b["save"] for b in boots] == [True, True, False, False, False, False]
    assert all(published(b) for b in boots[:2])
    assert all(b["forceCompile"] and b["exit"] == 0xffffffff and manual_cut(b) and
               b["configuration"]["matched"] == 91 and not b.get("forced") for b in boots[:5])
    modes = ("parent3", "import", "v4", "import", "import")
    cuts = [sample(b, mode, roles(data))[0] for b, mode in zip(boots[:5], modes)]
    assert all(not difference(cuts[1], cuts[i]) for i in (2, 3))
    assert reconcile(cuts[0], cuts[1]) == job["migration"]
    assert reconcile(cuts[0], cuts[4]) == job["control"]["migration"]
    gained = recover(cuts[0], cuts[4], cuts[1])
    assert gained
    methods = [shield(b["vendors"], armor(x)) for b, x in zip(boots, cuts)]
    assert methods[1] == methods[2] == methods[3] == methods[4]
    print("INCOMPLETE, no rollback read", len(gained), sum(gained.values()), "shield rows/units")
    print("lost and gained buyers", len(methods[0]-methods[1]), len(methods[1]-methods[0]))
    print([measurements(armor(cuts[i])) for i in (0, 4, 1)])


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) > 1
    for path in sys.argv[1:]:
        data = read(path)
        if not data["success"]:
            interrupted(data)
            sys.exit(1)
        challenge(data, verify(data))
