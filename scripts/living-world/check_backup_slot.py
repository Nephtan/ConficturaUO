"""Read-only preflight for one closed, flat M4-64 automatic backup.

Supply the independently retained current and (G2 onward) previous manifest
SHA-256 pins. Compare the separate Info inventory with the intended settings.
--offline uses only synthetic files and the published lw381 hash inventories.
"""
import argparse
import hashlib
import json
from pathlib import Path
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


def paired(files, manifest, previous=None):
    """Project hashes only. Never overwrite a second copy, even an identical one."""
    info = {p: h for p, h in files.items() if p.startswith("Info/")}
    require(BASE <= info.keys() <= INFO, "unexpected Info layout")
    image = {p: h for p, h in files.items() if p not in info}
    root = STATE + generations(image)[0] + "/"
    for path in NATIVE:
        flat = path.removeprefix("Saves/")
        require(flat in image and path not in image and root+path not in image, "missing or duplicate native")
        image[path] = image[root+path] = image.pop(flat)
    return verify(image, manifest, previous), info


def slot(folder, manifest, previous=None):
    files = inventory(folder, flat=True)
    keys, info = paired(files, manifest, previous)
    profiles(folder, files, keys)
    digest = sha(json.dumps(info, sort_keys=True, separators=(",", ":")).encode())
    return f"Matched {len(keys)} generation(s). Separate Info inventory: {len(info)} files, SHA-256 {digest}"


def refused(check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise RuntimeError("accepted broken slot")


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
        folder = write("three", good)
        slot(folder, head, prev)
        require(inventory(folder, flat=True) == hashes, "slot changed")
        (base/"alias").hardlink_to(folder/"Info/settings.xml")
        refused(slot, folder, head, prev)
        foreign, pin = fixture(2, prior=True, world="b")
        refused(slot, write("foreign", info | current | foreign), head, pin)
        wrong, pin = fixture(3, sequence=2)
        refused(slot, write("identity", info | wrong | prior), pin, prev)
    print("Matched synthetic G1/G3 and recombined lw381 G1/G2 hashes. Broken slots refused. No startup.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--offline"]:
        offline()
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--previous-manifest")
    args = parser.parse_args()
    try:
        print(slot(args.folder, args.manifest, args.previous_manifest))
    except (ValueError, OSError, RuntimeError, ET.ParseError):
        parser.exit(1, "Refused automatic slot. Check layout, pins and profile identity.\n")
