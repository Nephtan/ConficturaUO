"""Britain's native invasion controls, patrol, a shop customer and three civilian residents."""
import struct
import gzip
import hashlib
import json
from pathlib import Path
import secrets
import sys

import candidate_image
import check_backup_package as pairs
import council_visit as paired
import peer_visit as peer
import voice_visit as voice

LABEL = "lw469"
TREE = candidate_image.ROSTER.tree
REGISTRY = "698316730a5067c80759ee46606d37968fa886c5de71a4d49d56fcc1bdbf9356"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "watch_street.py",
          "WatchStreet.cs.txt", "peer_visit.py", "viewer.py", "matched.py", "council_visit.py", "check_backup_package.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the isolated synthetic street comparison")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Street candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"WatchStreet.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}
    for path in HOOKS:
        dest = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(dest)
        data = observe(path, dest.read_bytes())
        lab.atomic(dest, data)
        meta["voiceHooks"][path] = [before,lab.sha(dest)]


HOOKS = ("Custom/Gumps/SettlementInvasionPanel.cs", "Mobiles/Base/BaseCreature.cs")


def observe(path, data):
    if path == HOOKS[0]:
        start = b"switch (info.ButtonID)"
        assert data.count(start) == 1
        # Retain the native authority checks and button dispatch. Record the actual result.
        at = data.index(start)
        end = data.rindex(b"\n        }")
        assert at < end and data[end:].strip().split() == [b"}"] * 3
        return (data[:at] + b"InvasionWave before = InvasionWave.Find(site.Key);\n            "
                + data[at:end] + b"\n            LW.Voices.Panel(from, m_Id, info.ButtonID, "
                b"before == null ? 0 : before.Serial.Value);" + data[end:])
    at = b"List<DamageStore> list = GetLootingRights(this.DamageEntries, this.HitsMax);"
    assert path == HOOKS[1] and data.count(at) == 1
    return data.replace(at, at+b"\n                    LW.Voices.RightsRead(this, list);")


class Hearing(voice.Hearing):
    requested = 0

    def actions(self, players):
        if self.requested >= 2 or not self.signaled("quote"+str(self.requested+1)):
            return
        cast = (self.folder/"voices.tsv").read_text("utf-8-sig").splitlines()[0].split("\t")
        self.smith = int(cast[5])
        customer, = (p for p in players if p.seat == 1)
        self.requested += 1
        self.evidence.setdefault("shop", []).append(["ask", peer.qpc(), self.requested, self.smith])
        customer.s.sendall(struct.pack(">BHHI", 0xbf, 9, 0x13, self.smith))

    def receive(self, player, packet, stamp):
        if packet[0] in (0xAE,0x1C):
            off, encoding = (48, "utf-16be") if packet[0] == 0xAE else (44, "ascii")
            for key, phrase in (("start", "An invasion has begun at the City of Britain on Sosaria!"),
                                ("end", "The invasion of the City of Britain on Sosaria has ended.")):
                if packet[off:] == (phrase+"\0").encode(encoding):
                    self.evidence.setdefault("warning", []).append([stamp, player.seat, key])
        if player.seat != 1 or not self.requested:
            return
        record = self.evidence["shop"]
        if packet[0] == 0xBF and packet[3:7] == b"\0\x14\0\1" and len(packet) >= 12 and (
                int.from_bytes(packet[7:11], "big") == self.smith) and record[-1][0] == "ask":
            at, selected = 12, []
            for _ in range(packet[11]):
                slot, number, flags = struct.unpack_from(">HHH", packet, at)
                if number == 6103 and not flags & 1:
                    selected.append(slot)
                at += 8 if flags & 0x20 else 6
            peer.check(at == len(packet), "shop menu")
            record.append(["menu", stamp, self.requested, len(selected)])
            if len(selected)==1:
                player.s.sendall(struct.pack(">BHHIH", 0xbf, 11, 0x15, self.smith, selected[0]))
        if packet[0] == 0x74 and len(packet) >= 8:
            record.append(["list",stamp,self.requested,int.from_bytes(packet[3:7],"big"),packet[7]])


image = paired.image
collect = paired.collect


def seal(lab, meta, event):
    paired.seal(lab, meta, event)
    event["streetImage"] = event.pop("councilImage")



def summary(meta):
    label = LABEL
    import check_machine
    assert __debug__ and meta["args"]["label"] == label and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.ROSTER.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["WatchStreet.cs.txt"]
    assert set(meta["voiceHooks"]) == set(HOOKS)
    assert all(a != b for a,b in meta["voiceHooks"].values())
    assert meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"]
    if meta['success']:
        assert check_machine.check(meta)
    first, back, cold = boots = meta["boots"]
    rows = [[line.split("\t") for line in b["voices"]] for b in boots]

    def many(i, name, key=None):
        return [r for r in rows[i] if r[0] == name and (key is None or r[2] == key)]

    def one(i, name, key=None):
        item, = many(i, name, key)
        return item[2:] if key is None else item[3:]
    cast = one(0,"cast")
    assert len(set(cast[:6])) == 6 and cast[6:8] == ["14","69"] and int(cast[8]) > 0
    scenes = []
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        assert one(i,"cast") == cast and not many(i,"fail")
        assert b["rows"][-1]["clients"] == 0 and b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 3 and (not r["saves"] or not r["clients"]) for r in b["rows"])
        assert len(b["streetImage"]) == (43 if not i else 66)
        pairs.verify(b["streetImage"], boots[min(i,1)]["pair"]["manifest"], first["pair"]["manifest"] if i else None)
        assert not b.get("forced") and b["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
        if i < 2:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
            assert len(b["hearing"]["players"]) == 2 and "failure" not in b["hearing"]
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == 3
            ranks = ["Administrator","Player","Player"]
            assert sorted((r[2],r[3]) for r in many(i,"in")) == [(str(j),x) for j,x in enumerate(ranks)]
            assert sorted(r[2:] for r in many(i,"out")) == [[str(j),x,x] for j,x in enumerate(ranks)]
            assert str(b["hearing"]["hz"]) == cast[8]
        else:
            assert not b.get("client") and not b.get("hearing") and not many(i,"in") and not many(i,"menu")
            assert b["streetImage"] == back["streetImage"] and "pair" not in b and "publication" not in b
        snapshot = []
        for order,row in enumerate(many(i,"scene"),1):
            cut,kind,wave,active,people = row[2:7]
            assert int(cut) == order
            force = one(i,"force",cut)
            assert force[-1] == "0"
            totals = one(i,"totals",cut)
            pc = sorted(v[3:] for v in many(i,"viewer",cut))
            assert [r[:2] for r in pc] == [[str(j),cast[j]] for j in range(3)]
            person = sorted(v[3:] for v in many(i,"person",cut))
            assets = sorted(v[3:] for v in many(i,"assets",cut))
            assert len(person) == int(people) == len(assets)
            assert all(v[7:9]==["False","False"] for v in person)
            assert {r[0] for r in person}=={r[0] for r in assets}
            one(i,"smith",cut)
            snapshot.append(dict(kind=kind,wave=wave,active=active,force=force,counts=totals,people=person,
                                 orphan=row[-1],viewers=pc,assets=assets))
        assert snapshot[0]["kind"]=="opening"
        scenes.append(snapshot)

    menus = [many(i,"menu") for i in (0,1)]
    assert [[row[3] for row in items] for items in menus] == [["1","2","1"],["2"]]
    assert all(r[2]=="14" and r[4:6]==["0","Administrator"] and r[8:]==["7","0"] for items in menus for r in items)
    opening,active = (r[7] for r in (menus[0][0],menus[0][2]))
    assert opening != "0" and active != "0"
    assert [r[6:8] for r in menus[0]+menus[1]] == [["0",opening],[opening,"0"],["0",active],[active,"0"]]
    before,after = [r for r in scenes[0] if r["kind"]=="began"]
    assert [r["active"] for r in (before,after)] == [opening,active]
    assert not before["people"] and len(after["people"]) == 3
    assert all(int(r["force"][0])==int(cast[7]) and int(r["force"][2])>0 for r in (before,after))
    assert before["force"][1]!=after["force"][1]
    for i in (0,1):
        ended, = (r for r in scenes[i] if r["kind"]=="ended")
        assert ended["active"]=="0" and ended["force"][::2]==["0"]*4 and ended["orphan"]=="0"
        end,saved = scenes[i][-2:]
        resumed = scenes[i+1][0]
        assert end["kind"]=="end" and saved["kind"]=="saved"
        for r in (end,saved,resumed):
            assert r["active"] == ("0" if i else active)
            assert r["force"][:4] == saved["force"][:4]
            assert len(r["people"])==3
            assert r["people"] == saved["people"]
            assert r["assets"] == saved["assets"]
    assert int(scenes[1][0]["force"][0]) > 0
    assert all(x["active"]=="0" and x["force"][::2]==["0"]*4 and x["orphan"]=="0" for x in scenes[2])
    allcuts = [row for block in scenes for row in block]
    # Fame, karma and kills belong to the three players. Check direct balances separately from rights.
    opening_facts = [p[3:6] for p in allcuts[0]["viewers"]]
    stable = all([p[3:6] for p in row["viewers"]] == opening_facts for row in allcuts)
    last = next(x for x in reversed(scenes[0]) if x["kind"] == "saved")
    stages = [next(x for x in block if x["kind"]==name) for block,name in
              ((scenes[0],"ended"), (scenes[0],"saved"), (scenes[1],"ended"))]
    # Preserve zero exposures and genuine declines as results, separately from the panel and custody checks.
    return dict(fameKarmaKillsHeld=stable, rights=sum(int(x["counts"][-1]) for x in stages),
                creatureDeathLists=sum(int(x["counts"][-3]) for x in stages),
                patrol=[int(x["counts"][0]) for x in stages],
                criminal=[int(x["counts"][1]) for x in stages],
                civilianReactions=int(last["counts"][4]), population=[len(before["people"]),len(after["people"])],
                restored=int(scenes[1][0]["force"][0]), panels=sum(map(len,menus)),
                signals=[len(b["hearing"].get("warning",[])) for b in (first,back)],
                catalogues=sum(r[0]=="list" for r in first["hearing"].get("shop", [])),
                lines=[len(b["voices"]) for b in boots])
