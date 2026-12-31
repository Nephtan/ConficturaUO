"""Expand one independently pinned local test slot into a new private inspection copy.

No launch, promotion, source modification or use of the continuing installation.
"""
import argparse
import re
import sys

import check_backup_package as pair
import check_backup_slot as slot
import lab
import world_store as store


def unpack(folder, target, head, prior, receipt):
    """The caller owns an offline, private directory. Publish only a complete copy."""
    need = pair.require
    target = target.absolute()
    store.checked(target.parent, True)
    temp = target.with_name(target.name+".writing")
    need(not target.exists() and not temp.exists(), "occupied recovery path")
    need(all(re.fullmatch("[0-9a-fA-F]{64}", p or "") for p in (head, receipt))
         and (prior is None or re.fullmatch("[0-9a-fA-F]{64}", prior)), "expected independent pins")

    files = pair.inventory(folder, flat=True)
    world = slot.pinned_world(folder, files, receipt)
    keys, info = slot.paired(files, head, prior, world=world, receipt_sha256=receipt)
    pair.profiles(folder, files, keys)
    # Rebuild the current generation's snapshot from its own flat files.
    # The previous generation in a later slot is already self-contained.
    source = {name:name for name in files if name.startswith(pair.STATE)}
    for path in pair.NATIVE:
        source[path] = source[pair.STATE+keys[0]+"/"+path] = path.removeprefix("Saves/")
    expected = {dest:files[name] for dest,name in source.items()}
    pair.verify(expected, head, prior)
    sizes = {name:store.stamp(folder/name)[2] for name in files}
    total = sum(sizes[name] for name in (*source.values(), *info))
    need(total+sum(sizes.values()) < 2*lab.GiB, "recovery reserve")

    def copy_one(name, dest):
        store.valid_name(dest)
        out = temp/dest
        out.parent.mkdir(parents=True, exist_ok=True)
        data = store.observe(folder/name)
        need(len(data) == sizes[name] and store.sha(data) == files[name], "input changed")
        store.fresh(out, data)

    temp.mkdir()
    for dest, name in source.items():
        copy_one(name, dest)
    # inventory() intentionally rejects everything except Saves and ShardfolkState.
    need(pair.package(temp, head, prior) == keys[0] and pair.inventory(temp) == expected, "bad pair")
    for area in ("Info", "Info/Articles", "Info/Custom"):
        (temp/area).mkdir()
    for name in info:
        copy_one(name, name)
    actual = {}
    dirs = set()
    for path in temp.rglob("*"):
        name = path.relative_to(temp).as_posix()
        if path.is_dir():
            store.checked(path, True)
            dirs.add(name)
        else:
            store.checked(path)
            actual[name] = lab.sha(path)
    need(actual == expected | info and dirs == store.parents(actual) | {"Info/Articles", "Info/Custom"},
         "changed copy")
    slot.slot(folder, head, prior, receipt)
    # Windows rename refuses an existing destination. Do not swap any active roots.
    temp.rename(target)
    return len(expected), len(info), total


def prepare(args):
    lab.preflight()
    with store.exclusive(), lab.exclusive():
        base = store.ROOT/"RecoveryInput"
        backups = base/"Backups"
        for area in (base, backups, backups/"Paired", backups/"PairedPins"):
            store.checked(area, True)
        folder, = (backups/"Paired").iterdir()
        pin, = (backups/"PairedPins").iterdir()
        store.checked(pin)
        store.checked(folder, True)
        return unpack(folder, store.ROOT/"RecoveryCandidate",
                      args.manifest, args.previous_manifest, args.receipt_sha256)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--previous-manifest")
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        if not __debug__ or sys.platform != "win32":
            raise ValueError("expected normal Windows interpreter")
        native, settings, size = prepare(args)
    except Exception:
        parser.exit(1, "Recovery refused. Preserve the input and any partial copy for inspection.\n")
    print("Verified inspection copy:", native, "paired files,", settings, "settings files,", size, "bytes.")
