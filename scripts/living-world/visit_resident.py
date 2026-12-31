"""Clinical visit. The only player action is the native potion cursor in an isolated ClassicUO."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys

import umbra

ARGS = ["lw395", "--world", "empty", "--probe", "Visit", "--cold", "--seconds", "300",
        "--cpu", "six", "--arch", "x86", "--visit-aid", "resident"]
TREE = "9898e9d9648b92a24c1c49d33b15b4d69b4dae04"
REGISTRY = "35201afa5252136c8cdbca886e70c58a0b03b2feba2c71c2bff014341f53a576"


def lock(lab):
    receipt = lab.root / "docs/living-world/evidence" / (ARGS[0] + ".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and not receipt.exists() and not lab.git("status", "--porcelain"), "Unexpected rescue inputs")


def pin(meta):
    if meta["args"]["label"] != ARGS[0] or meta["registryProof"]["inputs"] != REGISTRY:
        raise RuntimeError("Unmatched resident aid inputs")


def install(lab, meta, edit):
    meta["aidInputs"]["drivers"]["visit_resident.py"] = lab.sha(Path(__file__))
    watch = "            RegenRateHandler mana = Mobile.ManaRegenRateHandler;"
    edit("LWVisit.cs", [(watch, "            VisitResident.Start(Account);\n" + watch)])
    point = """                if (Server.Custom.Confictura.Shardfolk.ResidentRescue.Offer(m, from, 2, marker))
                    ConsumeCharge(potion, from);"""
    edit("Items/Potions/Special/ResurrectPotion.cs", [(point, point.replace(
        "                    ConsumeCharge(potion, from);",
        """                {
                    ConsumeCharge(potion, from);
                    LW.VisitResident.Used(from, m, potion);
                }"""))])


def collect(lab, event, folder):
    rows = lab.safe(folder/"resident-aid.tsv").read_text("utf-8-sig").splitlines()
    lab.require(0 < len(rows) <= 2500 and all(re.fullmatch(
        r"(?:cut|death|before|item|used|service|fault)(?:\t[-a-zA-Z0-9_]+)+", r) for r in rows), "Unexpected rescue record")
    event["rescue"] = rows


def pressure(event):
    import lab
    assert event["index"] in range(3) and not event.get("incomplete")
    rows = event["rows"]
    assert event["closedCounts"] == ["\t".join(str(row[k]) for k in lab.fields) for row in rows]
    assert len(event["guard"]) == len(rows)
    q = []
    for ordinal, (line, row) in enumerate(zip(event["guard"], rows)):
        mark = line.split("\t")
        assert mark[:6] == list(map(str, (event["index"], ordinal, row["kind"], row["ms"],
                                             row["queue"], row["handles"])))
        poll = row["kind"] in ("pulse", "end")
        assert 0 <= int(mark[6]) <= int(poll)
        assert mark[7:] == ["0"] * 4 + [str(row["loops"] if poll else 0), "0", "-"]
        assert row["residents"] == row["bodies"] == row["accounts"] == 1 and not row["carry"]
        assert row["clients"] <= int(row["kind"] == "pulse" and event["index"] == 1)
        if poll:
            q.append([row["ms"], int(mark[6]), 0, 0])
    assert q == event["queues"] and q


def unpack(boots):
    for i, event in enumerate(boots):
        lots = []
        for row in event["rescue"]:
            data = row.split("\t")
            assert data[0] != "fault", data
            if data[0] == "item":
                lots.append(data)
            elif data[0] == "cut":
                assert len(data) == 26 and all(x[1] == data[1] for x in lots)
                yield i, data, sorted(r[2:] for r in lots)
                lots = []
        assert not lots


def prefix(boots):
    from visit_tailor import session
    from check_machine import published
    for i, boot in enumerate(boots):
        session(boot, i, guard=pressure)
        if i < 2:
            assert published(boot)
    cuts = list(unpack(boots))
    ref = cuts[0][1]
    before, = [r.split("\t") for r in boots[0]["rescue"] if r.startswith("before\t")]
    assert before[1:3] == ref[3:5] and before[6] == ref[6] and before[-1] == "37"
    items = {x[0]:x[1:] for x in cuts[0][2]}
    assert set(items) == {"Bag", "Hammer", "Dagger", "Scissors", "Gold", "Board"} and len(cuts[0][2]) == len(items)
    assert items["Bag"][0] == before[3] and items["Bag"][-1] == str(int(ref[4], 0))
    assert items["Hammer"][0] == before[4] and items["Hammer"][-1] == str(int(ref[7], 0))
    assert items["Scissors"][0] == before[5] and items["Scissors"][-1] == "0"
    # Item.cs defines both labels at layer 0x01. Enum.ToString can emit either.
    assert items["Dagger"][-1] == str(int(ref[3], 0)) and items["Dagger"][2] in ("OneHanded", "FirstValid")
    assert items["Board"][1] == "7" and items["Board"][-1] == str(int(before[3], 0))
    assert items["Gold"][1] == "37" and items["Gold"][-1] == str(int(ref[4], 0))
    assert [items[k][0] for k in ("Gold","Board","Dagger")] == before[8:11]
    for j in range(len(boots)):
        observed = [r[1] for i,r,_ in cuts if i == j]
        assert observed[0] == ("prepared" if j == 0 else "loaded") and observed.count(observed[0]) == 1
        assert observed[-1] == ("saved" if j < 2 else "end")
        assert [s for s in observed if s in ("started", "pulse", "end", "saved")] == [
            r["kind"] for r in boots[j]["rows"]]
    for i, c, cargo in cuts:
        assert c[3:8] == ref[3:8] and c[14:17] == ["37", "0", "0"] and cargo == cuts[0][2], (c,cargo)
        alive = c[12] == "True"
        assert (c[9:12] == ["0","0","0"]) == alive and (int(c[13]) > 0) == alive
        assert c[20:22] == (["0","1"] if alive and c[8] == "2" else ["1","0"])
        assert alive or (int(c[10]) - int(c[9]) == (30 if c[8] == "1" else 45)*10**7 and
                         int(c[11]) > 0 and c[23] == "False")
    assert ref[8] == "1" and ref[12] == "False"
    if len(boots) > 1:
        states = {r[1]:r for i,r,_ in cuts if i == 1}
        assert all(k in states for k in ("loaded","login","fallback","waiting","restored","disconnect","saved"))
        entry, automatic, waiting, raised = (states[k] for k in ("login","fallback","waiting","restored"))
        assert states["loaded"][8:22] == ref[8:22] == entry[8:22] and entry[24] == "True"
        route, = [r.split("\t") for r in boots[1]["rescue"] if r.startswith("service\t")]
        assert route[1] in ("return-home","return-healer") and route[2] == ref[3] and route[4] == "True"
        assert int(automatic[2]) >= int(route[3]) >= int(ref[10]) and automatic[8] == "1" and automatic[12] == "True"
        assert waiting[8] == "2" and int(waiting[9]) > int(ref[9]) and automatic[9:12] == ["0"]*3 and waiting[22:25] == ["True","False","True"]
        assert raised[8] == "2" and raised[12] == "True" and raised[17:20] == waiting[17:20]
        used, = [r.split("\t") for r in boots[1]["rescue"] if r.startswith("used\t")]
        assert used[2:5] == [ref[6],ref[3],before[7]] and int(used[5]) > 0
        assert int(waiting[2]) <= int(used[1]) <= int(raised[2])
    if len(boots) == 3:
        g2 = next(r for i,r,_ in cuts if i == 1 and r[1] == "saved")
        loaded, = [r for i,r,_ in cuts if i == 2 and r[1] == "loaded"]
        assert loaded[3:23] == g2[3:23]


def verify(meta):
    pin(meta)
    assert meta["aidInputs"]["tree"] == TREE and meta["testPolicy"] == "M4-95"
    assert len(meta["boots"]) == 3 and meta["viewer"]["access"] == "Player"
    prefix(meta["boots"])
    images = meta["aidImages"]
    assert [len(x) for x in images] == [43,66,66] and images[1] == images[2]


if __name__ == "__main__":
    import lab
    if sys.argv[1:] == ["--preflight"]:
        from check_visit_aid import preflight
        preflight(sys.modules[__name__], 4)
    elif sys.argv[1:] == ["--stopped"]:
        raw = gzip.decompress((lab.root/"docs/living-world/evidence/lw394.json.gz").read_bytes())
        assert hashlib.sha256(raw).hexdigest() == "77baa68eb4476622b4eca72cd588101ba71139615afa082488954a622c95ac6f"
        data = json.loads(raw)
        assert not data["success"] and len(data["boots"]) == 1 and len(data["aidImages"][0]) == 43
        assert data["registryProof"]["inputs"] == REGISTRY
        prefix(data["boots"])
        print("lw394 retains failure after first save. The equipped dagger used layer 1.")
    elif sys.argv[1:] == ["--closed"]:
        proof = lab.root / "docs/living-world/evidence" / (ARGS[0]+".json.gz")
        raw = gzip.decompress(proof.read_bytes())
        assert hashlib.sha256(raw).hexdigest() == "e82e30e11ea2cbcc364ce3cf35882683f732a811396b2a36bf9aa7f66062179b"
        data = json.loads(raw)
        assert data["success"]
        verify(data)
        print("Resident death, cold entry, fallback, second death and rescue", hashlib.sha256(raw).hexdigest())
    else:
        raise SystemExit("--preflight, --stopped or --closed")
