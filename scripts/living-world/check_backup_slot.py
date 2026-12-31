"""Read-only preflight for one closed, flat M4-64 automatic backup.

Supply the independently retained current and (G2 onward) previous manifest
SHA-256 pins. Compare the separate Info inventory with the intended settings.
With --receipt-sha256, use Backups/Paired/<label> and independently pin the
corresponding Backups/PairedPins receipt, including all Info files.
--offline uses only synthetic files and the published lw381 hash inventories.
"""
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET

from check_backup_package import NATIVE, STATE, generations, inventory, profiles, receipt, require, verify


# lw381, public Info at 22ee7591, and outputs from Logs.cs and LogTreasureChests.cs.
BASE = {"Info/settings.xml", "Info/colors.set", "Info/News.txt"}
INFO = BASE | {"Info/"+p for p in """
Rules.txt server.txt News-Archive-2023-2025.txt adventures.txt quests.txt battles.txt
deaths.txt murderers.txt journies.txt online.txt treasurechests.txt Custom/Spawns.map
Custom/Atlantis.cfg Custom/IslesOfDread.cfg Custom/Lodor.cfg Custom/SavagedEmpire.cfg
Custom/SerpentIsland.cfg Custom/Sosaria.cfg Custom/Underworld.cfg
""".split()} | {f"Info/Articles/{i}.txt" for i in range(11)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def catalogue(files, world, head, previous):
    """AutoSave.Inventory. All nonempty directories follow from the files.
    CaptureInfo also creates both subdirectories when their sources are empty.
    """
    require(isinstance(world, str) and re.fullmatch("[0-9a-f]{32}", world)
            and world != "0"*32, "receipt world")
    dirs = {"", "Info/Articles", "Info/Custom"}
    rows = []
    for path, digest in files.items():
        parent = path
        while "/" in parent:
            parent = parent.rsplit("/", 1)[0]
            dirs.add(parent)
        rows.append(digest.upper()+" \\"+path.replace("/", "\\"))
    rows.extend("D "+("\\"+p.replace("/", "\\") if p else "") for p in dirs)
    # StringComparer.Ordinal compares UTF-16 code units, including surrogate pairs.
    rows.sort(key=lambda s: s.encode("utf-16-be"))
    return ("\n".join([world, head, previous, *rows])+"\n").encode("utf-8")


def paired(files, manifest, previous=None, *, world=None, receipt_sha256=None):
    """Check a flat hash map. For receipts pass the world from the verified profile.
    Use slot() for XML, empty directories, links and the actual receipt on disk.
    """
    info = {p: h for p, h in files.items() if p.startswith("Info/")}
    require(BASE <= info.keys(), "missing Info files")
    if receipt_sha256 is None:
        require(info.keys() <= INFO, "unexpected Info layout")
    else:
        for path, digest in info.items():
            parent, name = path.rsplit("/", 1)
            reserved = os.path.isreserved(name) if hasattr(os.path, "isreserved") else PureWindowsPath(name).is_reserved()
            require(parent in ("Info", "Info/Articles", "Info/Custom") and not reserved
                    and path.lower() not in ("info/articles", "info/custom")
                    and re.fullmatch(r'[^<>:"/\\|?*\x00-\x1f]+', name) and not name.endswith((" ", "."))
                    and re.fullmatch("[a-f0-9]{64}", digest), "invalid Info entry")
        require(len(set(map(PureWindowsPath, info))) == len(info), "ambiguous Info name")
    image = {p: h for p, h in files.items() if p not in info}
    root = STATE + generations(image)[0] + "/"
    for path in NATIVE:
        flat = path.removeprefix("Saves/")
        require(flat in image and path not in image and root+path not in image, "missing or duplicate native")
        image[path] = image[root+path] = image.pop(flat)
    keys = verify(image, manifest, previous)
    if receipt_sha256 is not None:
        head = keys[0]+" "+manifest.upper()
        prior = keys[1]+" "+previous.upper() if previous is not None else "-"
        require(sha(catalogue(files, world, head, prior)) == receipt_sha256.lower(), "receipt mismatch")
    return keys, info


def pinned_world(folder, files, receipt_sha256):
    """Derive the receipt path only from the checked slot and its profile."""
    folder = folder.absolute()
    backups = folder.parent.parent
    pins = backups/"PairedPins"
    match = re.fullmatch(r"(?:Most Recent|(?:Second|Third|Fourth|Fifth|Sixth) Backup) "
                         r"\(([1-9]\d?)-([1-9]\d?)-(\d{4}) (0|[1-9]\d?)-(\d\d)-(\d\d)\)", folder.name, re.ASCII)
    require(match and folder.parent.name == "Paired" and backups.name == "Backups", "unpublished slot")
    # Windows can resolve a canonical spelling to a differently named directory.
    # Match the label actually enumerated by AutoSave.Slots before trusting the receipt.
    require(any(entry.name == folder.name for entry in folder.parent.iterdir()), "stored slot label")
    day, month, year, hour, minute, second = map(int, match.groups())
    datetime(year, month, day, hour, minute, second)
    key = generations(files)[0]
    name = STATE+key+"/profiles.xml"
    with (folder/name).open("rb") as stream:
        raw = stream.read(67108865)
    require(len(raw) <= 67108864 and sha(raw) == files.get(name) and b"<!DOCTYPE" not in raw
            and b"\0" not in raw, "invalid profile")
    world = ET.fromstring(raw.decode("utf-8-sig")).findtext("WorldKey")
    require(world and re.fullmatch("[0-9a-f]{32}", world), "invalid world")
    path = pins/(world+"-"+key+".txt")
    for item in (backups, folder.parent, pins, path):
        st = item.lstat()
        require(not stat.S_ISLNK(st.st_mode) and not
                (getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT), "linked receipt")
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
            any(p.name == path.name for p in pins.iterdir()), "receipt file")
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == receipt_sha256.lower(), "receipt pin")
    require({p.name for p in (folder/"Info").iterdir() if p.is_dir()} == {"Articles", "Custom"},
            "missing Info directory")
    return world


def slot(folder, manifest, previous=None, receipt_sha256=None):
    files = inventory(folder, flat=True)
    world = pinned_world(folder, files, receipt_sha256) if receipt_sha256 is not None else None
    keys, info = paired(files, manifest, previous, world=world, receipt_sha256=receipt_sha256)
    profiles(folder, files, keys)
    digest = sha(json.dumps(info, sort_keys=True, separators=(",", ":")).encode())
    status = " Pinned receipt matched." if receipt_sha256 is not None else ""
    return f"Matched {len(keys)} generation(s).{status} Separate Info inventory: {len(info)} files, SHA-256 {digest}"


def refused(check, *args, **kwargs):
    try:
        check(*args, **kwargs)
    except ValueError:
        return
    raise RuntimeError("accepted broken slot")


def receipt_cases(write, files, head, prev=None):
    # Build the witness separately from the checker, walking actual directories.
    world = "a"*32
    label = "Sixth Backup" if prev else "Most Recent"
    folder = write("Backups/Paired/"+label+" (1-7-2026 0-01-02)", files)
    pins = folder.parent.parent/"PairedPins"
    pins.mkdir(exist_ok=True)
    pointer = files[STATE+"HEAD"].decode()
    prior = files.get(STATE+"PREVIOUS", b"-").decode()
    pin = pins/(world+"-"+pointer.split()[0]+".txt")
    rows = ["D "]
    for p in folder.rglob("*"):
        token = "D" if p.is_dir() else sha(p.read_bytes()).upper()
        rows.append(token+" \\"+str(PureWindowsPath(p.relative_to(folder))))
    rows.sort(key=lambda s: s.encode("utf-16-be"))
    raw = ("\n".join([world, pointer, prior, *rows])+"\n").encode()
    pin.write_bytes(raw)
    slot(folder, head, prev, sha(raw).upper())
    refused(slot, folder, head, prev, "0"*64)
    import stage_recovery as recovery
    output = folder.parent.parent.parent/("readback" if prev else "first")
    refused(recovery.unpack, folder, output, head, prev, "0"*64)
    refused(recovery.unpack, folder, output, head, None if prev else head, sha(raw))
    require(not output.exists() and not output.with_name(output.name+".writing").exists(), "partial copy")
    count, n, size = recovery.unpack(folder, output, head, prev, sha(raw))
    refused(recovery.unpack, folder, output, head, prev, sha(raw))
    actual = {p.relative_to(output).as_posix():p.read_bytes() for p in output.rglob("*") if p.is_file()}
    expected = {p:v for p,v in files.items() if p.startswith((STATE,"Info/"))}
    for path in NATIVE:
        expected[path] = expected[STATE+pointer.split()[0]+"/"+path] = files[path[6:]]
    require(actual == expected and count == (66 if prev else 43) and count+n == len(actual)
            and size == sum(map(len,actual.values())) and (output/"Info/Articles").is_dir()
            and (output/"Info/Custom").is_dir() and all((folder/p).read_bytes()==v for p,v in files.items()),
            "recovery copy mismatch")
    spelling = label + " (1-7-2026 0-01-03)"
    wrong = write("Backups/Paired/" + spelling.lower(), files)
    refused(slot, wrong, head, prev, sha(raw))
    # Case-sensitive filesystems already reject the canonical alias as missing.
    refused(slot, wrong.with_name(spelling), head, prev, sha(raw))
    if prev is None:
        (folder/"Info/Articles").rmdir()
        refused(slot, folder, head, prev, sha(raw))
        return

    refused(slot, folder, head, prev)  # Custom names need an independent receipt.
    refused(slot, folder, prev, head, sha(raw))
    pin.write_bytes(raw[:-1])
    refused(slot, folder, head, prev, sha(raw))
    # Same digest for both article files. Their names sort differently by code point.
    codepoints = ("\n".join([world, pointer, prior, *sorted(rows)])+"\n").encode()
    for bad in (codepoints, raw.replace(b"\n", b"\r\n"), raw[:-1], raw.replace(b"\nD \n", b"\n"),
                raw.replace(prior.encode(), b"-", 1), b"b"+raw[1:], raw+b"D \n"):
        pin.write_bytes(bad)
        refused(slot, folder, head, prev, sha(bad))
    pin.write_bytes(raw)
    (folder/"Info/News.txt").write_bytes(b"changed")
    refused(slot, folder, head, prev, sha(raw))
    hashes = {p: sha(v) for p, v in files.items()}
    for path in ("Info/Other/new", "Info/Custom/nested/new", "Info/../escape", "Info/new:stream",
                 "Info/NEWS.txt", "foreign"):
        extra = hashes | {path: sha(b"extra")}
        refused(paired, extra, head, prev, world=world, receipt_sha256=sha(catalogue(extra, world, pointer, prior)))
    missing = {p: h for p, h in hashes.items() if p != "Info/News.txt"}
    refused(paired, missing, head, prev, world=world, receipt_sha256=sha(catalogue(missing, world, pointer, prior)))


def offline():
    data = receipt()
    pins = [b["pair"]["manifest"] for b in data["boots"][:2]]
    second, first = (r["files"] for r in data["rotations"][2])
    for i, native in enumerate((first, second)):
        saved = data["saveImages"][i]
        args = pins[:i+1][::-1]
        keys = verify(saved, *args)
        state = {p: h for p, h in saved.items() if p.startswith(STATE)
                 and not p.startswith(STATE+keys[0]+"/Saves/")}
        require(paired(native | state, *args)[0] == keys, "recombination failed")
        refused(paired, native, *args)
        refused(paired, (first if i else second) | state, *args)

    def fixture(n, *, prior=False, world="a", sequence=None):
        key = f"{n:016d}-{n:032x}"
        root = STATE+key+"/"
        xml = (f"<ResidentState><Version>0</Version><Sequence>{sequence or n}</Sequence>"
               f"<WorldKey>{world*32}</WorldKey><Generation>{n:032x}</Generation></ResidentState>")
        body = {p: f"{n}-{p}".encode() for p in NATIVE} | {"profiles.xml": xml.encode()}
        text = "".join(f"{sha(v).upper()}  {p}\r\n" for p, v in body.items()).encode()
        pin = sha(text)
        files = {STATE+("PREVIOUS" if prior else "HEAD"): (key+" "+pin.upper()).encode(),
                 root+"manifest.sha256": text, root+"profiles.xml": body["profiles.xml"]}
        files.update({(root+p if prior else p[6:]): body[p] for p in NATIVE})
        return files, pin

    info = {p: b"fixture" for p in BASE}
    current, head = fixture(3)
    prior, prev = fixture(2, prior=True)
    good = info | current | prior
    hashes = {p: sha(v) for p, v in good.items()}
    top, old = generations(good)
    for path in good:
        refused(paired, {p: h for p, h in hashes.items() if p != path}, head, prev)
    for path in (STATE+"pending", STATE+top+"/"+NATIVE[0], "Info/foreign", "Info/Articles/11.txt",
                 "Info/Articles/x/y", "extra"):
        refused(paired, hashes | {path: hashes[NATIVE[0][6:]]}, head, prev)
    refused(paired, hashes, prev, head)
    refused(paired, hashes, head)
    refused(paired, hashes | {STATE+"PREVIOUS": hashes[STATE+"HEAD"]}, head, prev)
    refused(paired, hashes | {STATE+top+"/profiles.xml": hashes[STATE+old+"/profiles.xml"]}, head, prev)

    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as temp:
        base = Path(temp)

        def write(name, files):
            folder = base/name
            (folder/"Info/Custom").mkdir(parents=True)
            (folder/"Info/Articles").mkdir()
            for path, raw in files.items():
                (folder/path).parent.mkdir(parents=True, exist_ok=True)
                (folder/path).write_bytes(raw)
            return folder

        one, pin = fixture(1)
        slot(write("one", {p: b"fixture" for p in INFO} | one), pin)
        receipt_cases(write, info | one, pin)
        receipt_cases(write, good | {"Info/local.cfg": b"fixture", "Info/Custom/extra.map": b"fixture",
                                    "Info/Articles/\U00010000.txt": b"same", "Info/Articles/\ue000.txt": b"same"},
                      head, prev)
        folder = write("three", good)
        slot(folder, head, prev)
        require(inventory(folder, flat=True) == hashes, "slot changed")
        (base/"alias").hardlink_to(folder/"Info/settings.xml")
        refused(slot, folder, head, prev)
        foreign, pin = fixture(2, prior=True, world="b")
        refused(slot, write("foreign", info | current | foreign), head, pin)
        wrong, pin = fixture(3, sequence=2)
        refused(slot, write("identity", info | wrong | prior), pin, prev)
    print("Matched synthetic G1/G3, pinned receipts and recombined lw381 G1/G2 hashes. Expanded G1 and G3 inspection copies. Broken slots and label aliases refused. No startup.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--offline"]:
        offline()
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--previous-manifest")
    parser.add_argument("--receipt-sha256", help="independent SHA-256 of the published PairedPins file")
    args = parser.parse_args()
    try:
        print(slot(args.folder, args.manifest, args.previous_manifest, args.receipt_sha256))
    except (ValueError, OSError, RuntimeError, ET.ParseError):
        parser.exit(1, "Refused automatic slot. Check layout, pins and profile identity.\n")
