"""One sealed synthetic fixture, from before Builder grants were retired. No account imports."""
from pathlib import Path
import json
import re
from xml.etree import ElementTree as XML

pin = "1c5b27195ad476158709ad44fcdbe229cb9ae28627842eefa6879ccbfe0c6a07"
old = "a934aa70379aab08670af08a4b8db0339dfb888f5187934dab262c36b91a9c7a"
accounts = "Saves/Accounts/accounts.xml"


def prepare(lab):
    folder = lab.research / "Recovery/Worlds/oldhomes"
    manifest = folder / "manifest.json"
    require, safe, sha = lab.require, lab.safe, lab.sha
    require(manifest.resolve() == manifest and sha(manifest) == pin, "Wrong synthetic Builder fixture")
    evidence = json.loads(manifest.read_text(encoding="utf-8-sig"))
    original = evidence["entries"]
    key = evidence["pair"]["generation"]
    require(evidence["source"] == evidence["origin"] == "eu0" and len(original) == 44 and
            re.fullmatch(r"0000000000000001-[a-f0-9]{32}", key) and
            not (lab.stage / "Saves").exists() and not (lab.stage / "ShardfolkState").exists(),
            "Wrong Builder seed")
    prefix = "ShardfolkState/" + key + "/"

    def get(name):
        require(name not in (accounts, prefix + accounts) and not name.startswith("_lab/"), "Refuse old login")
        src = folder / "data" / name
        require(src.resolve() == src and sha(src) == original[name], "Synthetic fixture drift")
        return src

    def put(name, data):
        dst = safe(lab.stage / name)
        require(not dst.exists(), "New disposable path only")
        dst.parent.mkdir(exist_ok=True, parents=True)
        lab.atomic(dst, data)
        return sha(dst)

    # Rebuild the disposable pair with a fresh empty account store. Check every included native
    # payload against BOTH retained copies. Keep the unmodified resident sidecar and generation.
    oldrows = get(prefix + "manifest.sha256").read_text("utf-8-sig").splitlines()
    require(len(oldrows) == 21 and oldrows[-1].endswith("  profiles.xml"), "Old file set")
    kept, seen, fresh = {}, set(), []
    for row in oldrows:
        digest, rel = row.split("  ")
        require(rel not in seen and digest.lower() == original[prefix + rel], "Repeated or changed entry")
        seen.add(rel)
        if rel == accounts:
            content = b'<?xml version="1.0" encoding="utf-8"?><accounts count="0"/>'
        else:
            require(rel == "profiles.xml" or re.fullmatch(
                r"Saves/(Attachments|ChatBeta8|Guilds|Items|Mobiles)/[A-Za-z0-9.]+", rel), "Unsupported synthetic file")
            content = get(prefix + rel).read_bytes()
            if rel != "profiles.xml":
                require(get(rel).read_bytes() == content, "Legacy native files disagree")
        actual = put(prefix + rel, content)
        if rel != accounts:
            require(actual == digest.lower(), "Synthetic copy differs")
            kept[rel] = actual
        if rel != "profiles.xml":
            require(put(rel, content) == actual, "Different native image")
        fresh.append(actual.upper() + "  " + rel)
    require(accounts in seen and len(kept) == 20 and sha(manifest) == pin, "Missing old assets")
    pointer = put(prefix + "manifest.sha256", ("\r\n".join(fresh) + "\r\n").encode())
    put("ShardfolkState/HEAD", (key + " " + pointer.upper()).encode())
    return dict(fixture=pin, driver=sha(Path(__file__)), originalAccounts=0, retained=kept,
                originalProfile=kept["profiles.xml"], opened=lab.verify_pair())


def extract(profile):
    root = XML.parse(profile).getroot()
    assert root.findtext("Paused") == "true" and root.findtext("Version") == "0"
    assert len(root.find("People")) == 4
    data = []
    for i, p in enumerate(root.find("People")):
        assert p.findtext("Request") == "legacy" + str(i) and p.findtext("Job") == "Builder"
        assert not p.findtext("Trade") and (p.findtext("Retired") == "true") == (i == 3)
        assert p.findtext("DeedMissing") == "false"
        receipts = []
        for n, t in enumerate(p.find("Transactions"), 1):
            assert t.findtext("Id") == p.findtext("Id") + "/" + str(n)
            assert [t.findtext(k) for k in ("Counterparty", "State", "Quantity", "Tax")] == ["0", "Settled", "1", "0"]
            receipts.append([t.findtext(k) for k in ("Kind", "Item", "Gold", "CreatedUtc")])
        data.append(dict(identity=[root.findtext("WorldKey")] + [p.findtext(q) for q in
                         ("Id", "Incarnation", "Serial", "House", "PaidDeed", "PlotX", "PlotY", "PlotZ")],
                         gear=[t.text for t in p.find("Gear")], receipts=receipts))
    return data


def observe(lab, folder, boot):
    rows = lab.safe(folder / "legacy.tsv").read_text("utf-8-sig").splitlines()
    lab.require(33 <= len(rows) <= 165 and all(re.fullmatch(
        r"(?:started|pulse|end|saved)\t(?:person|gear|receipt)(?:\t[a-zA-Z0-9_]+)+", l) for l in rows),
        "Invalid legacy observations")
    boot["legacy"] = rows
    parent = lab.stage / "ShardfolkState"
    key = lab.safe(parent / "HEAD").read_text("utf-8-sig").split()[0]
    lab.require(re.fullmatch(r"[0-9]{16}-[a-f0-9]{32}", key), "Uncertain child")
    actual = extract(lab.safe(parent / key / "profiles.xml"))
    boot["legacyGeneration"] = int(key[:16])
    source = lab.research / "Recovery/Worlds/oldhomes"
    lab.require(lab.sha(source / "manifest.json") == pin, "Legacy source drift")
    evidence = json.loads((source / "manifest.json").read_text("utf-8-sig"))
    rel = "ShardfolkState/" + evidence["pair"]["generation"] + "/profiles.xml"
    before = source / "data" / rel
    lab.require(before.resolve() == before and lab.sha(before) == evidence["entries"][rel] and
                actual == extract(before), "Legacy contracts or identity changed")
    boot["retainedProfiles"] = len(actual)
