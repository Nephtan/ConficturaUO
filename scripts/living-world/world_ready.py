"""Inspect the last stopped private world, including a staged program transition. Never launch it."""
from types import SimpleNamespace
import json
import register
import world_patch as patch
import sys

import candidate_image as image
import lab
import world_session as live
import world_store as store
import world_working as work
from world_store import need


def installed(host, cut, other):
    """Caller holds both the protected world's lock and the sole lab slot."""
    need(cut is not None and cut["number"] >= 35 and work.directory_present(work.SHARD)
         and store.present(work.ENTRY) and work.target(cut) == image.ROSTER.tree, "expected-installation")
    prior = host.stage
    try:
        host.stage = work.SHARD
        host.native_control = False
        raw = store.observe(work.ENTRY)
        if cut["number"] == 35 and store.sha(raw) == patch.BEFORE_ROSTER:
            # Inspect the exact stopped predecessor without authorizing that build to run.
            old = json.loads(raw)
            meta = old["meta"]
            need(store.describe(cut)["checkpoint"] == patch.G35 and old["world"] == cut["world"]
                 and old["program"] == work.inventory(work.SHARD)
                 and old["program"]["pin"] == patch.AFTER_RECOVERY and meta["dataTree"] == image.RECOVERY.tree
                 and meta["registryProof"]["inputs"] == register.proof(host)["inputs"] == live.onward.RECOVERY_REGISTRY
                 and not work.directory_present(work.SHARD/"_lw")
                 and not work.directory_present(work.SHARD/"_lw35"), "G35-installation")
            work.same(work.SHARD,cut)
            meta["installation"] = store.sha(raw)
            build = image.RECOVERY
        else:
            meta = {}
            work.prepare(host, SimpleNamespace(seconds=180), meta, cut, live.closed())
            need(json.loads(raw)["program"]["pin"] == patch.AFTER_ROSTER, "installed-roster")
            build = image.ROSTER
        record, exe, config = image.inputs(build)
        need(meta["candidate"] == record["zip"] and meta["dependencies"] == record["dependencies"]
             and store.observe(work.SHARD/image.PROGRAM) == exe and store.observe(work.SHARD/image.CONFIG) == config
             and all(host.sha(host.safe(work.SHARD/key)) == value for key, value in record["dependencies"].items()),
             "installed-candidate")
        capacity = live.reserve(host, other)
        bills = live.bills(cut, live.ledger(cut))
        need(bills["totals"].get("Grant") == 400, "opening-grants")
        need(cut == store.current() and host.verify_pair()["sequence"] == cut["number"]
             and host.verify_pair(True)["sequence"] == cut["number"] - 1, "active-chain")
        return dict(store.describe(cut), origin=cut["origin"], installation=meta["installation"],
                    grants=bills["totals"]["Grant"], ledger=bills["pin"], source=meta["dataTree"],
                    exe=meta["exe"], package=record["zip"], register=meta["registryProof"]["inputs"],
                    capacity=capacity)
    finally:
        host.stage = prior


def inspect():
    lab.preflight()
    with store.exclusive(), lab.exclusive(full=True) as other:
        result = installed(lab, store.current(full=True), other)
    lab.available(lab.port)
    return result


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["--check"]:
        raise SystemExit("Use --check only after the server has stopped.")
    print(store.encode(inspect()).decode("ascii"))
