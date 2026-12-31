"""One v2 to v3 synthetic property transfer, then an independent G2 recovery from its automatic slot."""
from pathlib import Path
import copy
import gzip
import hashlib
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET

import check_backup_package as package
import check_backup_slot as strict
import estate_bridge
import matched
import visit_rotation as backups

OLD = "6d1726e2deddf6fc3f2b31283f5567bd71931bc3"
V2 = "3d22546a572a3dc5f799407f4ff2f118db0ff6bb"
V3 = "16a2d5410d6e25c064a76ec34bb958d994ca1662"
OPTIONS = ["--world", "empty", "--cpu", "six", "--probe", "KitBridge", "--seconds", "8", "--cold"]


def lock(lab, args):
    lab.require(__debug__ and sys.argv[1:] == [args.label, *OPTIONS] and
                lab.git("rev-parse", OLD+":Data") == V2 and lab.git("rev-parse", "HEAD:Data") == V3 and
                not (lab.root/"docs/living-world/evidence"/(args.label+".json.gz")).exists(), "Kit bridge bounds")


def install(lab, meta):
    old = meta["source"] == OLD
    lab.require(not lab.native_control and meta["dataTree"] == (V2 if old else V3) and not meta["edits"],
                "Unexpected bridge source")
    probe = lab.safe(lab.stage / lab.SCRIPT / "LWKitBridge.cs")
    session = lab.safe(lab.stage / lab.SCRIPT / "LWSession.cs")
    if old:
        lab.atomic(probe, b"#define V2_WRITER\n" + probe.read_bytes())
    code = session.read_bytes()
    site = b"            World.Save(false, false);"
    lab.require(code.count(site) == 1, "Expected one session write")
    lab.atomic(session, code.replace(site, b"            KitBridge.Publish();"))
    meta["probes"].update(KitBridge=lab.sha(probe), Session=lab.sha(session))
    meta["bridgeDrivers"] = {f: lab.sha(lab.here/f) for f in ("kit_bridge.py", "matched.py", "estate_bridge.py",
                             "visit_rotation.py", "check_backup_package.py", "check_backup_slot.py")}


def collect(lab, event, folder):
    path = lab.safe(folder/"upgrade.tsv")
    if path.is_file() and 0 < path.stat().st_size < 128*1024:
        raw = path.read_text("utf-8-sig")
        lines = raw.splitlines()
        if raw.endswith("\n") and all(re.fullmatch(
                r"(?:owner|actor|item|copy|funding|published|failed)(?:\t[-A-Za-z0-9_]{1,64}){1,24}", row) for row in lines):
            event["upgrade"] = lines


def recover(lab, meta):
    # A real rotation at G3 must contain the complete G2 cut and G1 predecessor.
    slot = meta["rotations"][2][0]
    lab.require(slot["generation"] == 2 and slot["slot"].startswith("Most Recent ("), "Wrong G2 slot")
    source = lab.safe(lab.stage/"Backups/Paired"/slot["slot"])
    prior = lab.safe(lab.stage/"set-aside")
    fresh = lab.safe(lab.stage/"restoring")
    prior.mkdir()
    fresh.mkdir()
    strict.slot(source, *backups.pins(meta, 2), slot["receipt"])
    lab.require(package.inventory(source, flat=True) == slot["files"], "Slot changed before restore")
    key = package.generations(slot["files"])[0]

    def copy_one(rel, dest):
        raw = lab.safe(source/rel)
        out = lab.safe(fresh/dest)
        out.parent.mkdir(parents=True, exist_ok=True)
        with raw.open("rb") as f, out.open("xb") as g:
            shutil.copyfileobj(f, g)
        lab.require(lab.sha(out) == slot["files"][rel], "Restored file changed")

    for rel in slot["files"]:
        if rel.startswith("Info/"):
            continue
        if rel.startswith(package.STATE):
            copy_one(rel, rel)
        else:
            copy_one(rel, "Saves/"+rel)
            copy_one(rel, package.STATE+key+"/Saves/"+rel)
    package.package(fresh, *backups.pins(meta, 2))
    files = package.inventory(fresh)
    lab.require(files == meta["saveImages"][1], "Restored native pair changed")
    for rel in ("Info", "Info/Articles", "Info/Custom"):
        lab.require(lab.safe(source/rel).is_dir(), "Missing settings directory")
        lab.safe(fresh/rel).mkdir()
    for rel in slot["files"]:
        if rel.startswith("Info/"):
            copy_one(rel, rel)
    for name in ("Saves", "ShardfolkState", "Info"):
        lab.safe(lab.stage/name).rename(lab.safe(prior/name))
        lab.safe(fresh/name).rename(lab.safe(lab.stage/name))
    meta["expanded"] = files
    meta["restoredInfo"] = backups.info(lab)
    lab.require(meta["restoredInfo"] == meta["infoImages"][1] and not list(fresh.iterdir()) and
                all(lab.safe(lab.stage/d).is_dir() for d in ("Info/Articles", "Info/Custom")),
                "Restored configuration mismatch")


def snapshot(rows, n, amount):
    people = [r for r in rows if r[0] == "actor"]
    player, = [r for r in rows if r[0] == "owner"]
    double, = [r for r in rows if r[0] == "copy"]
    expected = {"prior-kit": ["Tinkering", "1000", "0"]}
    if n == 2:
        expected["new-kit"] = ["Blacksmith", "987", "13"]
    need = package.require
    need(len(people) == n and len(player) == 24 and len(double) == 4 and
         {r[5] for r in people} == set(expected) and
         player[12:16] == ["500", "Locked", "200", "Down"] and player[21] == str(amount)
         and player[23] == "11", "character or old skill locks")
    ids = {player[2], *(r[2] for r in people)}
    need(len(ids) == 1+n and double[2] not in ids, "identity collision")
    items = [r for r in rows if r[0] == "item"]
    assets = {r[3]: r for r in items}
    need(len(assets) == len(items) == int(double[3]) and all(len(r) == 15 for r in items), "item serials")
    for line in items:
        serial, parent = line[2], line[4]
        need(serial in ids or serial == double[2] != "0", "unknown root")
        if serial == double[2]:
            need(line[10] == "False" and line[5] != "BankBox", "double custody")
        seen = set()
        while parent != serial:
            need(parent not in seen and parent in assets and assets[parent][2] == serial, "broken parent")
            seen.add(parent)
            parent = assets[parent][4]
    for i, kind in ((16, "Longsword"), (17, "Tongs"), (18, "Backpack"), (19, "BankBox")):
        row = assets[player[i]]
        need(row[2] == player[2] and row[4] == (player[18] if i == 17 else player[2]) and
             row[5] == kind and row[-1] == "0", "player property")
    for i in (20, 22):
        gold = assets[player[i]]
        bag = assets[gold[4]]
        outer = assets[bag[4]]
        need(gold[5] == "Gold" and gold[8] == player[i+1] and bag[5] == outer[5] == "Bag" and
             outer[4] == player[18 if i == 20 else 19], "nested purse")
    for p in people:
        need(len(p) == 21 and p[6] == "Crafter" and [p[7], *p[18:20]] == expected[p[5]] and
             p[16:18] == ["1", "1000"] and sum(int(r[8]) for r in items if r[2] == p[2] and r[5] == "Gold")
             == int(p[18]), "grant or cash")
        if p[5] == "new-kit":
            tool = assets[p[-1]]
            need(tool[2] == p[2] and tool[5] == "Tongs" and int(tool[11]) > 0 and tool[-1] == "13", "issued tongs")
    need([r[5] for r in items if r[-1] != "0"] == (["Tongs"] if n == 2 else []), "extra kit")
    # A normal startup double can appear at the first cold load. Compare it separately.
    return sorted(tuple([r[0], *r[2:]]) for r in rows if r[0] != "copy" and r[2] != double[2])


def verify(data):
    need = package.require
    cuts = {}
    for i, boot in enumerate(data["boots"]):
        need(boot["index"] == i and boot["locked"] == 1 and boot["save"] == (i < 3) and
             boot["forceCompile"] and boot["audited"] and boot["rows"] and all(r["clients"] == 0 and r["accounts"] == 1 and
             r["bodies"] == r["residents"] == (1 if not i else 2) for r in boot["rows"]), "visitor or roster")
        raw = [line.split("\t") for line in boot["upgrade"]]
        grants = [r[3:] for r in raw if r[0] == "funding"]
        need(all(r[2] == "True" for r in raw if r[0] == "funding") and grants == [
            [["True", "0", "1000", "1"]], [["False", "1000", "1000", "1"], ["False", "987", "987", "1"]],
            [], []][i], "wrong funding")
        saved = [r for r in raw if r[0] == "published"]
        need(len(saved) == (1 if i < 3 else 0), "publication count")
        if saved:
            need(boot["pair"]["sequence"] == i+1 and saved[0][1:] ==
                 [str(i), package.generations(data["saveImages"][i])[0]], "wrong publication")
        samples = [r for r in raw if r[0] not in ("funding", "published")]
        labels = (["input"] if i else []) + ["opened", "end"] + (["saved"] if i < 3 else [])
        need(all(r[0] in ("owner", "copy", "actor", "item") for r in samples) and
             list(dict.fromkeys(r[1] for r in samples)) == labels, "sample order")
        for label in labels:
            n = 1 if not i or (i == 1 and label == "input") else 2
            amount = 118 if i == 2 and label != "input" else 119
            state = snapshot([r for r in samples if r[1] == label], n, amount)
            cuts[i, label] = state
            if label == "input":
                need(state == cuts[(1 if i == 3 else i-1), "saved"], "changed cold custody")
            if i == 3 and label == "opened":
                need(state == cuts[i, "input"], "changed restored property")
            if label in ("end", "saved"):
                need(state == cuts[i, "opened"], "changed within boot")
        if i == 1:
            need(set(cuts[i, "input"]) < set(cuts[i, "opened"]), "legacy issue changed property")
        if i == 2:
            delta = set(cuts[i, "opened"]) ^ set(cuts[i, "input"])
            need(len(delta) == 4 and {r[0] for r in delta} == {"item", "owner"} and
                 len({tuple("gold" if k == (20 if r[0] == "owner" else 7) else v
                            for k, v in enumerate(r)) for r in delta}) == 2, "G3 discriminator")
    return cuts


def series(lab, args, meta, used):
    import check_machine
    owner = lab.stage
    old = copy.copy(args)
    old.source = OLD
    writer = meta["legacy"] = dict(args=vars(old), boots=[])
    meta.update(saveImages=[], rotations=[], infoImages=[])

    def record(info, options, env, i):
        lab.continuation_room(used)
        lab.launch(info, options, env, i, i < 3)
        lab.available(lab.port)
        if info is writer:
            meta["boots"].extend(writer.pop("boots"))
        boot = meta["boots"][i]
        cut = backups.image(lab)
        if i < 3:
            keys = package.verify(cut, *backups.pins(meta, i+1))
            package.profiles(lab.stage, cut, keys)
            lab.require(check_machine.published(boot), "Writer not settled")
            if i:
                boot["previous"] = lab.verify_pair(True)
                lab.require(boot["previous"] == meta["boots"][i-1]["pair"], "Wrong predecessor")
            else:
                path = lab.safe(lab.stage/package.STATE/keys[0]/"profiles.xml")
                meta["rotationWorld"] = ET.parse(path).findtext("WorldKey")
            meta["saveImages"].append(cut)
        else:
            meta["coldFiles"] = cut
            meta["coldInfo"] = backups.info(lab)
            lab.require(lab.verify_pair() == meta["boots"][1]["pair"] and
                        lab.verify_pair(True) == meta["boots"][0]["pair"] and cut == meta["expanded"] and
                        meta["coldInfo"] == meta["restoredInfo"], "Cold recovery changed backup contents")
        meta["rotations"].append(backups.rotation(lab, meta, min(i, 2)))
        verify(meta)
        print("Checked kit generation", i+1 if i < 3 else "restored G2", flush=True)

    # Retain just the sterile G1 image in memory. Release the first build before staging its successor.
    with estate_bridge.workspace(lab, owner, used):
        env = lab.prepare(writer, old)
        writer["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
        record(writer, old, env, 0)
        image = matched.Parent(lab, meta["boots"][0]["pair"])
        current = backups.info(lab)
        lab.require(current.keys() == strict.BASE, "Unexpected first Info")
        news = lab.safe(lab.stage/"Info/News.txt").read_bytes()
        meta["infoImages"].append(current)
    env = lab.prepare(meta, args)
    meta["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
    image.copy_into_empty(lab)
    del image
    with lab.safe(lab.stage/"Info/News.txt").open("xb") as f:
        f.write(news)
    lab.require(backups.info(lab) == current, "Different settings on upgrade")
    for i in (1, 2, 3):
        lab.require(lab.verify_pair() == meta["boots"][i-1]["pair"] and
                    backups.image(lab) == meta["saveImages"][i-1] and
                    backups.rotation(lab, meta, i-1) == meta["rotations"][i-1], "Opening files changed")
        if i == 2:
            meta["infoImages"].append(backups.info(lab))
        if i == 3:
            recover(lab, meta)
            lab.require(lab.verify_pair() == meta["boots"][1]["pair"] and
                        lab.verify_pair(True) == meta["boots"][0]["pair"] and
                        backups.image(lab) == meta["expanded"], "Restore did not select G2 and G1")
        record(meta, args, env, i)
    closed(meta)
    meta["bridgeClosed"] = True


def closed(data):
    import check_machine
    need = package.require
    need(data["dataTree"] == V3 and data["legacy"]["dataTree"] == V2 and data["legacy"]["source"] == OLD
         and len(data["boots"]) == 4 and len(data["saveImages"]) == 3 and len(data["rotations"]) == 4,
         "wrong bridge")
    for i, files in enumerate(data["saveImages"]):
        keys = package.verify(files, *backups.pins(data, i+1))
        need(len(keys) == min(i+1, 2) and int(keys[0][:16]) == i+1 and
             check_machine.published(data["boots"][i]), "generation evidence")
        if i:
            need(data["boots"][i]["previous"] == data["boots"][i-1]["pair"], "predecessor drift")
    for i, slots in enumerate(data["rotations"]):
        count = min(i, 2)
        need(len(slots) == count, "missing automatic cut")
        for j, slot in enumerate(slots):
            files, _, digest = backups.expected(data, count-j)
            need(slot["generation"] == count-j and slot["slot"].startswith(backups.LABELS[j]+" (") and
                 slot["receipt"] == digest and slot["files"] == files, "mismatched backup")
    need(data["coldFiles"] == data["expanded"] == data["saveImages"][1] != data["saveImages"][2] and
         data["coldInfo"] == data["restoredInfo"] == data["infoImages"][1] and
         data["boots"][1]["configuration"] == data["boots"][3]["configuration"], "restored settings or pair")
    return verify(data)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] != "--closed" or not re.fullmatch("lw[0-9]+", sys.argv[2]):
        raise SystemExit("Use --closed lwNUMBER")
    path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(sys.argv[2]+".json.gz")
    raw = gzip.decompress(path.read_bytes())
    data = json.loads(raw)
    package.require(data["args"]["label"] == sys.argv[2] and data["success"] and data["bridgeClosed"],
                    "not a closed bridge")
    cuts = closed(data)
    print(hashlib.sha256(raw).hexdigest(),len(cuts),"cuts",len(data["expanded"]),"files",len(data["coldInfo"]),"Info")
