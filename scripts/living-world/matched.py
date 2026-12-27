"""Run independent arms sequentially from one verified synthetic-slot generation, inside the same lease."""
import hashlib
from pathlib import Path
import tempfile

from check_scale import people, preserve, row


def stage_files(lab):
    result = {}
    for name in ("Saves", "ShardfolkState"):
        folder = lab.safe(lab.stage / name)
        lab.require(folder.is_dir() and folder.parent == lab.stage, "Missing paired root")
        for path in folder.rglob("*"):
            lab.safe(path)
            lab.require(not path.is_symlink() and not path.is_junction(), "Unexpected pair link")
            if path.is_file():
                result[path.relative_to(lab.stage)] = lab.sha(path)
    return result


class Parent:
    def __init__(self, lab, generation, expected=1):
        lab.headroom()
        lab.require(lab.verify_pair() == generation and generation["sequence"] == expected and
                    1 <= expected <= 4, "Sibling parent")
        self.pair = generation
        self.hashes = stage_files(lab)
        # After the first cut retain PREV and its full generation as well as HEAD.
        lab.require(len(self.hashes) == (43 if expected == 1 else 66), "Unexpected parent file set")
        self.blocks = {}
        for relative, digest in self.hashes.items():
            if digest not in self.blocks:
                self.blocks[digest] = lab.safe(lab.stage / relative).read_bytes()
                lab.require(hashlib.sha256(self.blocks[digest]).hexdigest() == digest, "Snapshot changed")
        lab.require(stage_files(lab) == self.hashes, "Parent changed during capture")
        lab.headroom()

    def restore(self, lab, current):
        lab.available(lab.port)
        lab.space()
        lab.headroom()
        lab.require(lab.verify_pair() == current, "Unverified closing generation")
        stage_files(lab)
        lab.require(lab.stage.parent == lab.scratch and lab.stage.name.startswith("run-"), "Stage ownership")
        # Only this temporary run's own two directories. No path from a receipt or caller.
        with tempfile.TemporaryDirectory(dir=lab.stage, prefix="closed-") as home:
            closed = lab.safe(Path(home))
            for name in ("Saves", "ShardfolkState"):
                path = lab.safe(lab.stage / name)
                lab.require(path.parent == lab.stage and closed.parent == lab.stage, "Invalid stage path")
                path.rename(lab.safe(closed / name))
        self.copy_into_empty(lab)

    def copy_into_empty(self, lab):
        lab.require(not any(lab.safe(lab.stage / root).exists() for root in ("Saves", "ShardfolkState")),
                    "Occupied sibling destination")
        for relative, digest in self.hashes.items():
            path = lab.safe(lab.stage / relative)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(self.blocks[digest])
        lab.require(stage_files(lab) == self.hashes and lab.verify_pair() == self.pair,
                    "Sibling restore failed")


def roster(lab, event, opening):
    lines = [r.split("\t") for r in event["scale"]]
    number = 0 if opening else int(next(r[-1] for r in lines if r[:2] == ["pulse", "end"]))
    records = [row(people, x) for x in lines if x[0] == "actor" and int(x[1]) == number]
    keys = preserve + ["facet", "x", "y", "z", "alive", "gear", "lots"]
    result = {r["id"]: tuple(r[k] for k in keys) for r in records}
    lab.require(len(result) == len(records), "Duplicate actors")
    return result


def compare(lab, args, meta, env):
    first = meta["boots"][0]
    start = Parent(lab, first["pair"])
    ref = roster(lab, first, False)
    lab.require(len(ref) == args.people, "Missing parent actors")
    match = meta["comparison"] = dict(driver=lab.sha(Path(__file__)), parent=start.pair, arms=[],
                                      files=len(start.hashes), bytesHeld=sum(map(len, start.blocks.values())))
    initial = None
    from turns import orders
    for i, name in enumerate(orders[args.compare]):
        if args.turns:
            env["LW_TURNS"] = str(int(name != "off"))
            env["LW_SHARE"] = str(int(name != "fixed"))
        if i:
            start.restore(lab, current)
        current = start.pair
        last = ref
        arm = dict(name=name, start=current, indices=[])
        match["arms"].append(arm)
        for period in range(args.periods + 1):
            lab.require(lab.verify_pair() == current, "Comparison source drift")
            index = len(meta["boots"])
            arm["indices"].append(index)
            write = period < args.periods
            lab.launch(meta, args, env, index, write)
            event = meta["boots"][-1]
            opened = roster(lab, event, True)
            lab.require(opened == last, "Roster or holdings changed at restart")
            if period == 0:
                # Opening differences in health, timing, readiness and memories remain visible in the raw rows.
                if initial is None:
                    initial = opened
                lab.require(initial == opened, "Sibling start drift")
            last = roster(lab, event, False)
            lab.require(last.keys() == ref.keys(), "Changed residents")
            if write:
                lab.require(event["pair"]["sequence"] == current["sequence"] + 1, "Unpaired child")
                current = event["pair"]
            lab.require(lab.verify_pair() == current, "Comparison closing drift")
        arm["end"] = current
