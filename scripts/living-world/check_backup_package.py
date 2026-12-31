"""Read-only preflight for a closed Saves + ShardfolkState restore directory.

Supply manifest SHA-256 values retained independently at verified publication.
G2 onward also needs the preceding generation for the next history rotation.
This checks byte pairing and profile identity, never loads a world.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import stat
import sys
import xml.etree.ElementTree as ET


# ResidentStore.Files, in publication order. The Windows writer uses CRLF.
NATIVE = tuple("Saves/" + p for p in """
Accounts/accounts.xml Attachments/Attachments.bin Attachments/Attachments.fpi
Attachments/Attachments.ima Guilds/Guilds.bin Guilds/Guilds.idx
Items/Items.bin Items/Items.idx Items/Items.tdb Mobiles/Mobiles.bin
Mobiles/Mobiles.idx Mobiles/Mobiles.tdb ChatBeta8/Channels.bin ChatBeta8/Friends.bin
ChatBeta8/GlobalListens.bin ChatBeta8/GlobalOptions.bin ChatBeta8/Gumps.bin
ChatBeta8/Ignores.bin ChatBeta8/PlayerOptions.bin ChatBeta8/Pms.bin
""".split())
STATE = "ShardfolkState/"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def generations(files):
    keys = sorted({p.split("/")[1] for p in files if p.startswith(STATE) and p.count("/") >= 2},
                  reverse=True)
    require(keys and all(re.fullmatch("[0-9]{16}-[0-9a-f]{32}", k) for k in keys), "generation layout")
    return keys


def verify(files, manifest, previous=None):
    """Also accepts the path-to-SHA256 inventory retained by matched.stage_files."""
    keys = generations(files)
    number = int(keys[0][:16])
    require(number > 0 and len(keys) == (1 if number == 1 else 2)
            and (previous is None) == (number == 1), "missing or extra generation or pin")
    expected = set(NATIVE)
    for i, key in enumerate(keys):
        require(int(key[:16]) == number-i, "nonconsecutive generations")
        root = STATE + key + "/"
        pin = (manifest, previous)[i].upper()
        pointer = STATE + ("PREVIOUS" if i else "HEAD")
        expected.update((pointer, root+"manifest.sha256"))
        rows = []
        for path in (*NATIVE, "profiles.xml"):
            expected.add(root+path)
            digest = files.get(root+path, "")
            require(re.fullmatch("[a-f0-9]{64}", digest), "missing or invalid " + root+path)
            if not i and path != "profiles.xml":
                require(files.get(path) == digest, "native mismatch " + path)
            rows.append(digest.upper()+"  "+path+"\r\n")
        require(hashlib.sha256("".join(rows).encode()).hexdigest() == pin.lower()
                == files.get(root+"manifest.sha256"), "manifest or pin mismatch " + key)
        require(files.get(pointer) == hashlib.sha256((key+" "+pin).encode()).hexdigest(),
                "pointer mismatch " + pointer)
    require(files.keys() == expected, "extra files or unfinished publication")
    return keys


def inventory(folder, *, flat=False):
    require(folder.is_dir() and folder.absolute() == folder.resolve(strict=True), "expected plain directory")
    files = {}
    roots = {"Saves", "ShardfolkState"}
    if flat:
        roots = {"ShardfolkState", "Info"} | {p.split("/")[1] for p in NATIVE}

    def visit(path):
        info = path.lstat()
        require(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                and not stat.S_ISLNK(info.st_mode), "linked package path")
        if stat.S_ISDIR(info.st_mode):
            require(len(path.relative_to(folder).parts) <= 4, "unexpected directory depth")
            children = list(path.iterdir())
            require(children or (flat and path.relative_to(folder).as_posix() in
                                 ("Info/Articles", "Info/Custom")), "empty directory")
            if path == folder:
                require({p.name for p in children} == roots, "expected pair only")
            for child in children:
                visit(child)
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "not a private regular file")
            with path.open("rb") as stream:
                files[path.relative_to(folder).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()

    visit(folder)
    return files


def package(folder, manifest, previous=None):
    files = inventory(folder)
    keys = verify(files, manifest, previous)
    return profiles(folder, files, keys)


def profiles(folder, files, keys):
    worlds = set()
    for key in keys:
        name = STATE + key + "/profiles.xml"
        with (folder/name).open("rb") as stream:
            raw = stream.read(67108865)
        require(len(raw) <= 67108864 and hashlib.sha256(raw).hexdigest() == files[name]
                and b"<!DOCTYPE" not in raw and b"\0" not in raw, "invalid or changed profile")
        root = ET.fromstring(raw.decode("utf-8-sig"))
        require(root.tag == "ResidentState" and all(len(root.findall(k)) == 1
                for k in ("Version", "Sequence", "WorldKey", "Generation")), "profile fields")
        world = root.findtext("WorldKey")
        require(root.findtext("Version") == "0" and root.findtext("Sequence") == str(int(key[:16]))
                and root.findtext("Generation") == key[17:] and re.fullmatch("[0-9a-f]{32}", world)
                and world != "0"*32, "profile identity")
        worlds.add(world)
    require(len(worlds) == 1, "different worlds")
    return keys[0]


def receipt():
    """lw381 retains hashes, not the XML or the save contents."""
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw381.json.gz"
    raw = gzip.decompress(path.read_bytes())
    require(hashlib.sha256(raw).hexdigest() == "bd7109a107cbd03e94794595d149e117e56c9ba172759c0e9dfae3c9a4c94b9c",
            "unexpected receipt")
    return json.loads(raw)


def closed():
    data = receipt()
    pins = [b["pair"]["manifest"] for b in data["boots"][:3]]
    first, second, third, latest, restored = data["saveImages"]
    verify(first, pins[0])
    verify(second, pins[1], pins[0])
    current, prior = verify(third, pins[2], pins[1])
    verify(latest, pins[2], pins[1])
    verify(restored, pins[0])
    backup = data["rotations"][2][1]["files"]
    native = {p: backup[p[6:]] for p in NATIVE}
    verify(first | native, pins[0])
    changed = STATE + current + "/profiles.xml"
    for bad in (native, second, third | native, third | {STATE+"HEAD": second[STATE+"HEAD"]},
                third | {changed: third[STATE+prior+"/profiles.xml"]}, third | {STATE+"pending": "0"*64},
                {k:v for k,v in third.items() if k != changed},
                {k:v for k,v in third.items() if k != STATE+"PREVIOUS" and prior not in k}):
        try:
            verify(bad, pins[2], pins[1])
        except ValueError:
            continue
        raise RuntimeError("accepted mismatched backup")
    print("lw381: five hash images and recombined G1 matched, eight mismatches refused. No XML or startup.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--closed"]:
        closed()
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--previous-manifest")
    args = parser.parse_args()
    try:
        print("Matched backup", package(args.folder, args.manifest, args.previous_manifest))
    except (ValueError, OSError, ET.ParseError) as error:
        parser.exit(1, f"Refused backup: {error}\n")
