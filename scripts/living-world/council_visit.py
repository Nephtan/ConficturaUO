"""One synthetic town, two terms of office and a resident's bill after removal."""
import copy
import gzip
import hashlib
import json
from pathlib import Path
import secrets
import sys

import candidate_image
import check_backup_package as pairs
import matched
import peer_visit as peer
import voice_visit as voice

LABEL = "lw464"
TREE = candidate_image.ROSTER.tree
REGISTRY = "a70fffa1f5045d570958215059c29d6a40b1083ce9de71b2dfcf13725a25d587"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "council_visit.py",
          "CouncilVisit.cs.txt", "peer_visit.py", "viewer.py", "matched.py", "check_backup_package.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the isolated synthetic council visit")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Council candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"CouncilVisit.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}
    # Add an observer to the five existing callbacks. No new entry or response is dispatched.
    for name in MENUS:
        path = "Custom/Government System/Gumps/" + name + "Gump.cs"
        dest = lab.safe(lab.stage/lab.SCRIPT/path)
        before = lab.sha(dest)
        data = dest.read_bytes()
        header = b"public override void OnResponse(NetState state, RelayInfo info)"
        assert data.count(header) == 1, name
        first = data.index(b"{", data.index(header)) + 1
        last = data.rindex(b"\n        }")
        assert first < last and data[last:].strip().split() == [b"}"]*3, name
        data = (data[:first] + b" try {" + data[first:last] +
                b'\n            } finally { LW.Voices.Response("' + name.encode("ascii") +
                b'", state, info); }' + data[last:])
        lab.atomic(dest, data)
        meta["voiceHooks"][path] = [before,lab.sha(dest)]


MENUS = ("AssistMayor","RemoveMember","VotingStone","CityMarket","ConfirmLeaveCity")
Hearing = voice.Hearing


def image(lab):
    return {p.as_posix(): digest for p, digest in matched.stage_files(lab).items()}


def collect(lab, event, folder):
    voice.collect(lab, event, folder)


def seal(lab, meta, event):
    idx = event["index"]
    if idx < 2:
        viewer = event["client"]
        p = event["hearing"]
        lab.require(viewer["established"] and viewer["exit"] == 0 and not viewer.get("watchdog")
                    and len(p["players"]) == 2 and "failure" not in p and p["joined"] < p["depart"] < p["ended"],
                    "Council client or witness incomplete")
    else:
        lab.require(not event.get("client") and not event.get("hearing"), "Unexpected visitor during read")
    lab.require(event["rows"][-1]["clients"] == 0 and event["rows"][-1]["saves"] == int(idx < 2)
                and event["save"] == (idx < 2) and not any(r["saves"] for r in event["rows"] if r["clients"]),
                "Unsettled council visit")
    event["councilImage"] = image(lab)
    current = lab.verify_pair()
    prior = lab.verify_pair(True) if idx else {}
    assert current["sequence"] == min(idx + 1, 2) and (not idx or prior == meta["boots"][0]["pair"])
    pairs.verify(event["councilImage"], current["manifest"], prior.get("manifest"))
    print("Council cut", idx, len(event["councilImage"]), flush=True)


def summary(meta):
    label = LABEL
    import check_machine
    assert __debug__ and meta["args"]["label"] == label and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.ROSTER.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["CouncilVisit.cs.txt"]
    assert set(meta["voiceHooks"]) == {"Custom/Government System/Gumps/" + n + "Gump.cs" for n in MENUS}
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

    mayor, winner, deputy, resident, keeper, town, poll, vault, hz = one(0, "cast")
    assert len(set(one(0, "cast")[:8])) == 8
    assert int(hz) > 0
    unvoted = [winner,mayor,"0","0","0","0"]
    voted = [winner,mayor,"1","0","1","1"]
    membership = [mayor,deputy,"3","7",town,town,town,"0","False","False"]
    newterm = [winner,deputy]+membership[2:]
    remaining = [winner,deputy,"2","6","0",town,town,"0","False","False"]
    opening = ["True","37","1","37",town,resident,"True","False","150000","957","43"]
    paid = ["False","0","0","0","0","0","False","False","150037","957","6"]
    terms = one(0,"terms","opening")[:4]
    assert terms[0] == terms[2] == keeper and terms[3] == town
    wallets = one(0,"packs","opening")
    assert wallets[0] == resident and wallets[3:6] == ["7"]*3 and len(set(wallets[1:3]+wallets[6:9])) == 5
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        assert one(i,"cast") == one(0,"cast") and not many(i,"fail")
        assert [r[2:] for r in many(i,"site")] == [r[2:] for r in many(0,"site")]
        assert b["rows"][-1]["clients"] == 0 and b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 3 and (not r["saves"] or not r["clients"]) for r in b["rows"])
        assert len(b["councilImage"]) == (43 if not i else 66)
        pairs.verify(b["councilImage"], boots[min(i,1)]["pair"]["manifest"], first["pair"]["manifest"] if i else None)
        assert not b.get("forced") and b["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
        assert all(r[3:] == wallets for r in many(i,"packs"))
        assert all(r[3:7] == terms for r in many(i,"terms"))
        assert all(r[3] == "0" and r[5:] == ["7","0"] for r in many(i,"menu"))
        if i < 2:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
            assert len(b["hearing"]["players"]) == 2 and "failure" not in b["hearing"]
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == 1
            assert sorted((r[2], r[3]) for r in many(i,"in")) == [(str(j),"Player") for j in range(3)]
            assert sorted(r[2:] for r in many(i,"out")) == [[str(j),"Player","Player"] for j in range(3)]
            assert str(b["hearing"]["hz"]) == hz
            for name in ("town","votes","bill","packs","terms"):
                cut = one(i,name,"end")
                assert cut == one(i,name,"saved")
                opened = one(i+1,name,"opening")
                if name == "terms":
                    # CanSetTerms requires the mayor on the keeper's map.
                    # Mobile.Deserialize internalizes players until login.
                    assert cut[6:] == (["False","True"] if i else ["True","False"])
                    assert opened == cut[:6] + ["False","False"]
                else:
                    assert opened == cut
        else:
            assert not b.get("client") and not b.get("hearing") and not many(i,"in") and not many(i,"menu")
            assert b["councilImage"] == back["councilImage"] and "pair" not in b and "publication" not in b
            for name in ("town","votes","bill","packs","terms"):
                assert one(i,name,"opening") == one(i,name,"end")
    actions = [[(r[2],r[4]) for r in many(i,"menu") if r[4] != "0"] for i in (0,1)]
    assert actions[0] == [("AssistMayor","102"), ("RemoveMember","103"), ("VotingStone","1"),
                          ("VotingStone","2"), ("CityMarket","3")]
    assert actions[1] == [("CityMarket","2"),("ConfirmLeaveCity","1"),("ConfirmLeaveCity","2")]
    assert one(0,"town","opening")[:9] == [mayor,"0","4","15",town,town,town,town,"False"]
    assert one(0,"town","AssistMayor")[:9] == [mayor,deputy,"4","15",town,town,town,town,"False"]
    assert one(0,"town","RemoveMember") == one(0,"town","end") == membership
    assert one(0,"votes","opening") == unvoted
    assert [r[3:] for r in many(0,"votes","VotingStone")] == [voted,voted]
    assert one(0,"votes","end") == one(1,"votes","ballot") == voted
    assert one(1,"town","ballot") == membership and one(1,"town","elected") == newterm
    assert one(1,"votes","elected") == one(2,"votes","end") == ["0"]*6
    assert one(0,"terms","ready")[4:] == ["250","0","True","False"]
    assert one(0,"terms","end")[4:6] == ["250","2"]
    assert one(1,"terms","ballot")[4:] == ["250","2","True","False"]
    assert one(1,"terms","elected")[4:] == ["250","2","False","True"]
    assert one(1,"terms","CityMarket") == one(1,"terms","elected")
    assert one(2,"terms","end")[4:6] == ["250","2"]
    assert [r[3:] for r in many(1,"town","ConfirmLeaveCity")] == [newterm,remaining]
    assert one(2,"town","end") == remaining
    assert not many(0,"bank") and not many(2,"bank")
    assert [r[2:] for r in many(1,"bank")] == [[str(i)]+["True"]*5 for i in (1,2)]
    assert all(r[3:] == opening + ["1"] for r in many(0,"bill"))
    payment = many(1, "bill")
    split = next(i for i, r in enumerate(payment) if r[2] == "after1")
    assert [r[2] for r in payment[split-1:split+1]] == ["before1", "after1"]
    assert all(r[3:] == opening + ["1"] for r in payment[:split])
    assert all(r[3:] == paid + ["1"] for r in payment[split:] + many(2,"bill"))
    assert all(r[7:9] == ["250","2"] for i in (1,2) for r in many(i,"terms"))
    assert all(r[9:] == ["False","False"] for r in many(2,"terms"))
    assert one(1,"bill","before1") == one(0,"bill","end")
    assert one(1,"bill","after1")[:11] == paid
    assert one(1,"bill","after1") == one(1,"bill","before2") == one(1,"bill","after2") == one(2,"bill","end")
    return dict(menus=len(MENUS), termChange=True, ballots=1, expelled=True, billed=37, paid=37,
                visits=2, left=6, treasury=150037, coldFiles=66)


def altered(data):
    # Change one field at a time in memory. Never rewrite the retained evidence.
    mutations = (
        (1, "terms", "opening", 9, "True"), (2, "terms", "end", 8, "1"),
        (1, "bank", "2", 7, "False"), (0, "votes", "VotingStone", 6, "1"),
        (1, "town", "elected", 3, "1"), (1, "bill", "before1", 6, "36"),
        (1, "bill", "after2", 11, "150074"), (2, "bill", "end", 13, "0"),
        (0, "town", "RemoveMember", 6, "15"))
    for i, key, tag, field, value in mutations:
        changed = copy.deepcopy(data)
        lines = changed["boots"][i]["voices"]
        j = next(n for n, line in enumerate(lines) if line.split("\t")[0:3:2] == [key, tag])
        row = lines[j].split("\t")
        assert row[field] != value
        row[field] = value
        lines[j] = "\t".join(row)
        try:
            summary(changed)
        except AssertionError:
            continue
        raise AssertionError((i, key, tag, field))
    return len(mutations)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    raw = gzip.decompress(RECEIPT.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "0580d5331bfc674abd9ff5f9a9840cac5326562a6e8b74a604abd5393ac220b6"
    data = json.loads(raw)
    assert data["head"] == "e75f1b3aa786d49c7d56bce9c35714784c4c9a08"
    assert not data["success"] and data["failure"] == "AssertionError" and "council" not in data
    import check_machine
    assert not check_machine.check(data)
    print("Original assertion failed. Reconciled observation", summary(data))
    print("Rejected mutations", altered(data))
