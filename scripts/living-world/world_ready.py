"""Validate the installed recovery candidate and its latest stopped world without opening the game."""
from types import SimpleNamespace
import sys

import candidate_image as image
import lab
import world_session as live
import world_store as store
import world_working as work
from world_store import need


def installed(host, cut, other):
    """Caller holds both the protected world's lock and the sole lab slot."""
    need(cut is not None and cut["number"] >= 34 and work.directory_present(work.SHARD)
         and store.present(work.ENTRY) and work.target(cut) == image.RECOVERY.tree, "expected-installation")
    prior = host.stage
    try:
        host.stage = work.SHARD
        meta = {}
        work.prepare(host, SimpleNamespace(seconds=180), meta, cut, live.closed())
        record, exe, config = image.inputs(image.RECOVERY)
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
