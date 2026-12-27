"""Rebuild both directions of the v3 Armorer upgrade from nonprivate receipts."""
import sys

from catalog_backout import CURRENT, PRIOR, PREVIOUS, TREE, reconcile
from catalog_pair import sample
from catalog_checks import roles, difference, measurements
from check_armor_buyer import armor, shield, SHIELD
from check_machine import published
from check_scale import read
from market_window import manual_cut
from vendor_census import changes
from vendor_review import independent, recount


def snapshots(data):
    a, job, boots = data["args"], data["backout"], data["boots"]
    assert data["success"] and data["dataTree"] == TREE and not data["edits"]
    assert a["probe"] == "CatalogPair" and a["catalog_order"] == "backout" and a["slots"] and a["cold"]
    assert (a["world"], a["arch"], a["cpu"], a["people"], a["seconds"]) == ("frozen", "x86", "dual", 0, 8)
    assert not a["overlay"] and not a["reuse_register"] and not a["keep_register"] and not a["other_reader"]
    assert data["input"] == dict(fixture="776c6ca5baccce38fb50d85c4c3543b164efb67a339be3223695d7b31e47d87e",
                                 included=19, originalAccounts=0)
    assert data["head"] == data["source"] and job["previous"] == PREVIOUS and data["armorerCatalog"] == CURRENT
    assert job["readers"] == [PRIOR, CURRENT, CURRENT, CURRENT, PRIOR]
    assert [b["index"] for b in boots] == list(range(5))
    assert [b["save"] for b in boots] == [True, True, False, False, False]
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
    modes = ("parent3", "import", "v4", "import", "v3")
    stages = [sample(b, mode, roles(data)) for b, mode in zip(boots, modes)]
    assert [t for _, t in stages] == [{1:107}, {3:20, 4:87}, {4:107}, {3:20, 4:87}, {3:20, 4:87}]
    return [cut for cut, _ in stages]


def verify(data):
    cuts = snapshots(data)
    logs = data["boots"]
    job = data["backout"]
    records = [recount(b) for b in logs]
    assert records[1] == records[2] == records[3]
    assert all(not difference(cuts[1], cuts[i]) for i in (2, 3))
    # Rejoin every retained amount and limit even when a line is no longer on sale.
    for i, key in ((1, "migration"), (4, "legacy")):
        actual = reconcile(cuts[0], cuts[i], legacy=i == 4)
        assert actual == job[key]
        counts = independent(dict(boots=[logs[0], logs[i]]), changes(cuts[0], cuts[i]))
        assert (counts["new"], counts["left"]) == (actual["unbacked"], actual["withdrawn"])
        assert not counts["changed"] and not counts["lost"]
        print(key, dict(counts))
    # Start with the restored view and remove only its previously absent keys.
    for serial, original in records[0][2].items():
        assert records[1][2][serial] == original
        assert {k: v for k, v in records[4][2][serial].items() if k in original} == original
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
    print("Rejected", refused)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) > 1
    for path in sys.argv[1:]:
        data = read(path)
        challenge(data, verify(data))
