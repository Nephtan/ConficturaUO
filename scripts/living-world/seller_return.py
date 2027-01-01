"""Two synthetic Player visits to one ordinary vendor, with a cold ledger and memory check."""
from hashlib import sha256
import gzip
import json
from pathlib import Path
import secrets
import sys

import candidate_image
import check_backup_package as pairs
import matched
import peer_visit as peer
import voice_visit as voice

LABEL = "lw457"
TREE = candidate_image.RECOVERY.tree
REGISTRY = "e147aec96230c07bc047733821a43d5ad84fbb9bb206e5e5437ce82f64421eda"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "seller_return.py",
          "SellerReturn.cs.txt", "peer_visit.py", "viewer.py", "matched.py", "check_backup_package.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the isolated synthetic seller visit")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.RECOVERY.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Seller candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"SellerReturn.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    meta["voiceHooks"] = {}

    def hook(path, *pairs):
        dest = lab.safe(lab.stage/lab.SCRIPT/path)
        prior = lab.sha(dest)
        data = dest.read_bytes()
        for old, extra in pairs:
            assert data.count(old) == 1, path
            data = data.replace(old, extra)
        lab.atomic(dest, data)
        meta["voiceHooks"][path] = [prior, lab.sha(dest)]

    hook("Custom/Shardfolk/LocalTalk.cs",
         (b"turn.Answer = topic;", b"LW.Voices.Reply(visitor, actor, topic.ToString(), personal, reply); turn.Answer = topic;"))
    hook("Mobiles/Base/PlayerVendor.cs",
         (b"HoldGold -= amountGiven;", b"HoldGold -= amountGiven; LW.Voices.Cash(this, to, amount, amountGiven);"),
         (b'SayTo(to, "I\'m sorry, but I\'m only holding',
          b'LW.Voices.Cash(this, to, amount, 0); SayTo(to, "I\'m sorry, but I\'m only holding'))


class Hearing(voice.Hearing):
    def actions(self, players):
        if self.signaled("ask") and "asked" not in self.evidence:
            guest, = [p for p in players if p.seat == 1]
            self.evidence["asked"] = peer.qpc()
            guest.s.sendall(peer.speak("Nola, do you remember me?"))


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
                    "Seller client or witness incomplete")
    else:
        lab.require(not event.get("client") and not event.get("hearing"), "Unexpected visitor during read")
    lab.require(event["rows"][-1]["clients"] == 0 and event["rows"][-1]["saves"] == int(idx < 2)
                and event["save"] == (idx < 2) and not any(r["saves"] for r in event["rows"] if r["clients"]),
                "Unsettled seller visit")
    event["sellerImage"] = image(lab)
    current = lab.verify_pair()
    prior = lab.verify_pair(True) if idx else {}
    assert current["sequence"] == min(idx + 1, 2) and (not idx or prior == meta["boots"][0]["pair"])
    pairs.verify(event["sellerImage"], current["manifest"], prior.get("manifest"))
    print("Seller cut", idx, len(event["sellerImage"]), flush=True)


def summary(meta):
    import check_machine
    assert __debug__ and meta["args"]["label"] == LABEL and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.RECOVERY.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["SellerReturn.cs.txt"]
    assert set(meta["voiceHooks"]) == {"Custom/Shardfolk/LocalTalk.cs", "Mobiles/Base/PlayerVendor.cs"}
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

    def ledger(i, key):
        return {kind: [r[3:] for r in many(i, kind, key)] for kind in ("bill", "lot", "met")}

    owner, second, third, shopper, stall, outlet, parcel, hz, _ = one(0, "cast")
    assert len({owner, second, third, shopper, stall, outlet}) == 6
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        assert one(i,"cast") == one(0,"cast") and not many(i,"fail")
        assert [r[2:] for r in many(i,"site")] == [r[2:] for r in many(0,"site")]
        assert b["rows"][-1]["clients"] == 0 and b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 3 and (not r["saves"] or not r["clients"]) for r in b["rows"])
        assert len(b["sellerImage"]) == (43 if not i else 66)
        assert one(i,"cut","end")[:5] == (["7","7","Player","False","True"] if i < 2 else
                                          ["0","0","Player","False","True"])
        if i < 2:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
            assert len(b["hearing"]["players"]) == 2 and "failure" not in b["hearing"]
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == 1
            assert sorted((r[2], r[3]) for r in many(i,"in")) == [(str(j),"Player") for j in range(3)]
            assert sorted(r[2:] for r in many(i,"out")) == [[str(j),"Player","Player"] for j in range(3)]
            assert one(i,"cut","ready")[:5] == ["7","0","Player","True","False"]
            assert one(i,"cut","end") == one(i,"cut","saved")
            assert one(i,"funds","end") == one(i,"funds","saved")
            assert ledger(i,"end") == ledger(i,"saved")
        else:
            assert "pair" not in b and "publication" not in b and not any(r["clients"] for r in b["rows"])
            assert b["sellerImage"] == back["sellerImage"] and not b.get("client") and not b.get("hearing")
            assert one(2,"cut","opening") == one(2,"cut","end")
            assert one(2,"funds","opening") == one(2,"funds","end")
            assert ledger(2,"opening") == ledger(2,"end")
        if i:
            assert one(i-1,"cut","saved")[5:] == one(i,"cut","opening")[5:]
            assert one(i-1,"funds","saved") == one(i,"funds","opening")
            assert ledger(i-1,"saved") == ledger(i,"opening")
        for cut in many(i,"cut"):
            kind = cut[2]
            money = one(i,"funds",kind)
            assert money[6] == owner and money[7:10] == one(0,"funds","opening")[7:10]
            assert money[10:] == ["1000","0"]
            assert len(many(i,"bill",kind)) == int(money[4]) and len(many(i,"lot",kind)) == int(money[5])
            assert cut[8:10] == [parcel,"10"] and cut[-1] == "True"
    g1, = pairs.verify(first["sellerImage"], first["pair"]["manifest"])
    _, previous = pairs.verify(back["sellerImage"], back["pair"]["manifest"], first["pair"]["manifest"])
    assert previous == g1
    prefix = pairs.STATE+g1+"/"
    assert sum(k.startswith(prefix) for k in first["sellerImage"]) == 22
    assert all(back["sellerImage"][k] == h for k,h in first["sellerImage"].items() if k.startswith(prefix))

    # The price prompt, the resident's purchase, and taking proceeds are distinct events.
    opening = one(0, "funds", "opening")
    cash, initial, bank, pack = map(int, opening[:4])
    assert (cash, bank, pack) == (1000, 7, 0)
    assert one(0, "cut", "opening")[7:11] == ["False","False","True","-1"]
    assert not many(0,"claim") and not many(1,"market") and not many(2,"claim")
    before = one(0, "cut", "before")
    assert before[:6] == ["7","1","Player","False","False",parcel] and one(0,"funds","before") == opening
    priced = [r for r in many(0,"change") if r[2] == "VendorPricePrompt" and r[5] == "True"]
    assert priced and before[7:11] == ["True","False","False","6"]
    terms = one(0,"market")
    assert terms[0] == "False" and terms[4:8] == ["6","True","1","True"] and terms[10:] == ["True","0"]
    assert int(terms[2]) <= int(terms[3]) - 600000000 and int(terms[8]) > 6 and int(terms[9]) >= 6
    assert one(0,"offer") == ["True"]*6 and one(0,"checkout")[0] == "False"
    assert int(priced[0][1]) < int(many(0,"out","0")[0][1]) < int(many(0,"market")[0][1]) <= int(many(0,"checkout")[0][1])
    for i,kind in [(0,"after"),(0,"end"),(1,"ready"),(1,"end"),(2,"end")]:
        assert one(i,"cut",kind)[7:11] == ["False","True","False","-1"]
        bills = ledger(i,kind)["bill"]
        assert len(bills) == 2 and bills[:1] == ledger(0,"opening")["bill"]
        assert bills[-1][1:8] == ["Listing","Settled",stall,parcel,"10","6","0"]
        assert bills == ledger(0,"after")["bill"]
        lot, = ledger(i,kind)["lot"]
        assert lot[:4] == [parcel,"Listing","10","6"] and lot[-1] == "True" and lot == ledger(0,"after")["lot"][0]
        paid = int(i == 2 or (i == 1 and kind == "end")) * 6
        assert list(map(int,one(i,"funds",kind)[:6])) == [cash-6,initial+6-paid,bank+paid,pack,2,1]
    claims = many(1,"claim")
    assert [r[2:] for r in claims] == [["6","6",str(initial),"13","0","True","True","Player"]] + (
        [["6","0",str(initial),"13","0","True","True","Player"]] if initial < 6 and initial > 0 else [])
    prompts = [r for r in many(1,"change") if r[2] == "CollectGoldPrompt"]
    assert len(prompts) == len(claims)
    for a,b in zip(prompts, claims):
        assert int(a[1]) < int(b[1]) < int(many(1,"out","0")[0][1])

    # Same question, one returning character and one first encounter. No other seat receives it.
    unseen = sha256(b"I don't recall us speaking before.").hexdigest()
    known = sha256(b"We've spoken before. It's good to see you again.").hexdigest()
    assert one(0,"memory") == ["0","True","False",unseen.upper()]
    assert [r[2:] for r in many(1,"memory")] == [
        ["1","True","False",unseen.upper()],["0","True","True",known.upper()]]
    for i in (0,1):
        held = ledger(i,"end")["met"]
        assert [r[:2] for r in held] == [["0","1"],["1",str(i)],["2","0"]]
        assert int(held[0][2]) > 0 and (int(held[1][2]) > 0) == bool(i)
        receive = [r for r in boots[i]["hearing"]["heard"] if r[-1] in (unseen,known)]
        assert len(receive) == i and all(r[1:3] == [1,3] and r[-1] == unseen and
                                         boots[i]["hearing"]["asked"] <= r[0] for r in receive)
    return dict(listings=1, gold=6, tax=0, heldBefore=initial, paid=6, bankAfter=13, claims=len(claims),
                ageAdjusted=terms[1] != terms[2], buyerEstimate=int(terms[8]), memory=[1,2], witnessPackets=[0,1])


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    data = json.loads(gzip.decompress(RECEIPT.read_bytes()))
    assert data["success"] and summary(data) == data["seller"]
    print(data["seller"])
