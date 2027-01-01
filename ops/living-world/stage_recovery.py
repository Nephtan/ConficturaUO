"""Make a new, private inspection copy of one stopped, pinned automatic backup.

Use the original Backups/Paired/<label> and PairedPins layout. Supply SHA-256
pins from an independent publication record. No launch, promotion or overwrite.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import sys

if __name__ == "__main__" and sys.flags.isolated:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_backup_package as pair
import check_backup_slot as slot


def ordinary(path, directory=False):
    info = path.lstat()
    pair.require(path.absolute() == path.resolve(strict=True) and
                 not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT) and
                 (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)
                  and info.st_nlink == 1), "expected a private ordinary path")
    return info


def digest(path):
    ordinary(path)
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def unpack(folder, target, head, prior, receipt):
    """Publish only a complete new directory. An interrupted copy stays separate."""
    need = pair.require
    folder = folder.absolute()
    target = target.absolute()
    ordinary(target.parent, True)
    need(target.name and not os.path.isreserved(target.name) and
         not target.is_relative_to(folder.parent.parent), "choose another recovery destination")
    temp = target.with_name(target.name + ".writing")
    need(not os.path.lexists(target) and not os.path.lexists(temp), "occupied recovery path")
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
    sizes = {name: ordinary(folder/name).st_size for name in files}
    total = sum(sizes[name] for name in (*source.values(), *info))
    need(shutil.disk_usage(target.parent).free > total, "insufficient space for recovery")

    def copy_one(name, dest):
        out = temp/dest
        need(out.is_relative_to(temp) and ".." not in out.parts, "unexpected copy path")
        out.parent.mkdir(parents=True, exist_ok=True)
        ordinary(out.parent, True)
        before = ordinary(folder/name)
        with (folder/name).open("rb") as read, out.open("xb") as write:
            shutil.copyfileobj(read, write, length=1024 * 1024)
            write.flush()
            os.fsync(write.fileno())
        need(before.st_size == sizes[name] == ordinary(out).st_size and
             digest(out) == files[name], "input changed")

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
            ordinary(path, True)
            dirs.add(name)
        else:
            ordinary(path)
            actual[name] = digest(path)
    parents = {str(p.as_posix()) for name in actual for p in Path(name).parents if p != Path(".")}
    need(actual == expected | info and dirs == parents | {"Info/Articles", "Info/Custom"},
         "changed copy")
    slot.slot(folder, head, prior, receipt)
    # Windows rename refuses an existing destination. Do not swap any active roots.
    temp.rename(target)
    return len(expected), len(info), total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--previous-manifest")
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        if sys.platform != "win32" or sys.version_info < (3, 13):
            raise ValueError("expected Windows Python 3.13+")
        native, settings, size = unpack(args.folder, args.destination, args.manifest,
                                        args.previous_manifest, args.receipt_sha256)
    except Exception:
        parser.exit(1, "Recovery refused. Preserve the input and any partial copy for inspection.\n")
    print("Verified inspection copy with", native, "paired files,", settings, "settings files,", size, "bytes.")
