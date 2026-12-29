"""Check retained Socialite evidence and the narrow code paths still shared with it."""
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

import lab

FOLDER = lab.research / "Evidence/06"
SCRIPTS = "Data/Scripts/"
ROLES = "Custom/Shardfolk/"
ALIASES = {
    "alms-walk-ex3": ("AlmsWalk", "3dd2dae8b8b3932cb8bd97c6664f9c913b95caf26b5a204510554c71bafabdac"),
    "alms-access-8087a53bdf07": ("AlmsDoors", "cda894ed6251f1791f27ffbb2f24bbbf379797fdee3e08577019ba1e25d8ea6f"),
    "alms-crowd-8087a53bdf07": ("AlmsCrowd", "47f364d4ddcfb3d782a01e4a966cc12119571c96742bd3640c293fcc81cf7917"),
    "social-shop-ex4": ("SocialShop", "e0a9dbe261dbf86886e806ef6847f6d34d7a837211d5282a0624041a570763f2"),
    "music-88efb4fb140b": ("MusicCases", "07af960cf99a521e84049b1442831b0d878b7a88f5e004b3bb724cb833b798f0"),
    "minne-retry-ex8": ("MinneControl", "6f8f185196c984ab4b947ad7e6b59144be452a55f0f8fa24498902fdfbdb567d"),
    "song-trials-ey3": ("SongTrials", "1cf353bed0fb7ef3e8dcd094623ddaedde887aa32e7b84176b28e9718866e053"),
}
PINS = {
    "8087a53bdf07": "0f28b863a1c33f1936b042ea4086cdf269a0e06944ee92a3cf0aae88eb097632",
    "88efb4fb140b": "e69d1f6c422eb60a3b6a522c93aec80d48b82f3c8c0a7a1ad7ea9253c99f058f",
    "c9520d51ad93": "c5eb10336d5c11f6cba06cc7a2e913fff5463bf82967a01f6526fbed851a1a55",
}


def checked(stem, digest):
    path = FOLDER / (stem + ".json")
    assert lab.sha(path) == digest, stem
    return json.loads(path.read_text("utf-8-sig"))


def receipts():
    records = {}
    for stem, (fixture, digest) in ALIASES.items():
        d = checked(stem, digest)
        assert d["candidate"][:12] in PINS
        name = "Lab/" + fixture + ".cs"
        expected = d["probe"] if "probe" in d else d["files"][name]
        assert lab.sha(lab.research / name) == expected, name
        for key, value in d.get("frames", {}).items():
            assert lab.sha(FOLDER / key) == value, key
        records[fixture] = d
    return records


def text_pair(tag, name):
    key = SCRIPTS + (name if "/" in name else ROLES + name) + ".cs"
    data = checked("checkpoint-" + tag, PINS[tag])
    with ZipFile(lab.research / "Recovery/Source" / tag / "delta.zip") as archive:
        old = archive.read("TestShard/" + key)
    assert sha256(old).hexdigest() == data["delta"][key]
    return old.decode("utf-8-sig"), (lab.root / key).read_text("utf-8-sig")


def methods(text, names):
    rows = []
    for name in names:
        pattern = r"^        (?:internal|private|public) [^\n]*? \b" + name + r"\([^\n]*\n        \{.*?^        \}"
        row, = re.findall(pattern, text, re.M | re.S)
        rows.append(row)
    return rows


def shared_code():
    inns, music, player = PINS
    for tag, name in [(inns, "System/Skills/Begging"), (player, "Magic/Bard/SongSpells"),
                      (music, "Magic/Bard/SongSpells"), (music, "Magic/Bard/Spells/KnightsMinneSong"),
                      (music, "Recital"), (music, "ResidentMusic"), (music, "TradeTerms")]:
        before, today = text_pair(tag, name)
        assert before == today, name
    for name, group in [("Acquaintance", "Expired Prune MakeRoom Store Find"),
                        ("TownTrade", "Regular"), ("MerchantWork", "Observe Ask Wants Budget Occasional")]:
        before, today = text_pair(inns, name)
        assert methods(before, group.split()) == methods(today, group.split()), name
    old, now = text_pair(inns, "Neighborhood")
    a, b = "private static bool MayAsk", "private static string Place"
    assert old[old.index(a):old.index(b)] == now[now.index(a):now.index(b)]
    cfg = (lab.root / "Data/Shardfolk/Commerce.cfg").read_text("utf-8-sig").splitlines()
    assert "Enabled|1" in cfg and not any(line.strip().startswith("Minne|") for line in cfg)
    print("Matched scoped source. Paid requests remain disabled. No current resale or visit claim.")


def gifts(data):
    start, cold = data["AlmsWalk"]["boots"]
    assert start["actors"] == cold["actors"] and len(start["actors"]) == 4
    assert [x[1] for x in start["results"]] == ["Received", "Received", "Attempted", "Interrupted"]
    assert len(cold["results"]) == 4
    donor = 157
    for n, (row, saved, later) in enumerate(zip(start["results"], start["actors"], cold["results"])):
        gift = 10 if n < 2 else 0
        assert row[:6] == later[:6] and row[0] == saved[0] == str(n) and row[1:6] == saved[9:14]
        assert row[3] == "7" and int(row[5]) - int(row[4]) == 3600 * 10**7
        assert int(row[7]) - int(row[6]) == gift and int(row[8]) == donor
        donor -= gift
        assert int(row[9]) == donor and int(row[11]) - int(row[10]) == -4 * gift
        assert later[6:10] == [row[7], row[7], "137", "137"]
    blocked = "player offline-clone player-bar regular rented city city-rented archer fighter monster wizard familiar controlled summoned closed resident"
    assert data["AlmsDoors"]["lines"][2:] == ["alms protected " + x + " 125" for x in blocked.split()] + [
        "alms interrupted after owner change"]
    assert data["AlmsCrowd"]["lines"] == ["crowd " + x + " held True expired True renewed True"
                                         for x in ("Asked", "Attempted", "Interrupted", "Received")]
    print("ex3: 20g paid, two nonpayments, four cold deadlines, 16 protected cases, owner change and crowd controls.")


def resale(d):
    assert [(x[1], x[2], x[3], x[4]) for x in d["quotes"]] == [
        ("10", "10", "False", "False"), ("6", "10", "True", "True"), ("7", "10", "True", "False")]
    for offer, row in zip(d["offers"], d["quotes"]):
        assert [offer["serial"], offer["price"]] == row[:2]
        assert int(offer["mature"]) - offer["entered"] >= 60 * 10**7
    grant, buy, sale, deposit = d["bills"]
    assert [x[:8] for x in d["bills"]] == [x[:8] for x in d["receipts"]]
    assert [x[1:4] for x in d["bills"]] == [["Grant", "1", "3591"], ["Listing", "10", "6"],
                                           ["Sale", "10", "10"], ["Deposit", "10", "10"]]
    assert buy[6] == sale[6] == d["quotes"][1][0] and buy[5] == "4" and sale[5] == "6"
    assert all(x[7] == "Settled" for x in d["bills"]) and len({x[0] for x in d["bills"]}) == 4
    assert d["transfers"] == [["4", "0"], ["10", "0"], ["4", "6"]]
    assert sum(map(int, d["final"][-2:])) == int(grant[3]) + int(sale[3]) - int(buy[3]) == 3595
    print("ex4: three mature offers, 6g acquisition, 10g resale and internal 10g deposit. Historical only.")


def bard(data):
    rows = data["MusicCases"]["lines"]
    assert [int(x.split()[4]) for x in rows[2:5]] == [24, 32, 21]
    assert rows[5:] == ["Sheet report I bought what I needed for Knight's Minne.",
                        "Real stock total 77, learned 360, 1 lute, 1 book, 183 remaining uses"]
    player = data["MinneControl"]
    assert sorted((int(a[2]), int(a[3])) for a, b in player["cases"]) == [
        (song, trial) for song in (351,352,353,355,358,360,361,362,363,365,366) for trial in (0,1)]
    for a, b in player["cases"]:
        assert a[5:] == ["False", "None"] and a[1] == b[1] and b[2:] == ["None", "False", "False", "True"]
    assert player["readings"][0][8] == "200" and player["readings"][-1][8] == "198"
    assert len(player["times"]) == 2 and min(player["times"]) >= 200
    old = data["SongTrials"]
    assert [case[-1][4] for case in old["orders"]] == [
        "funds", "consent", "limit", "region", "interrupt", "instrument", "book", "fizzle", "payment", "last"]
    assert [int(case[-1][17]) - int(case[0][17]) for case in old["orders"]] == [0]*9 + [32]
    grant, sale = old["receipts"]
    assert sale[1:4] == ["Sale", "1", "32"] and sale[7] == "Settled"
    print("ex8: 22 interrupted cases and two player casts. MusicCases: 77g kit. ey3: fee override only.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    records = receipts()
    gifts(records)
    resale(records["SocialShop"])
    bard(records)
    shared_code()
