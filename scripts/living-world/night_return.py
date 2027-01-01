"""Invite the returning player's double and interrupt a pending local answer on original login."""
import gzip
import hashlib
from itertools import groupby
import json
from pathlib import Path
import secrets
import select
import struct
import sys

import candidate_image
import check_backup_package as pairs
import matched
import peer_visit as peer
import voice_visit as voice

LABEL = "lw463"
TREE = candidate_image.ROSTER.tree
REGISTRY = "f5fbb00acf5da6d08ebb79bfacd6ef34bf2d9f93565c17c11c88aefb9f616db0"
ARGS = [LABEL] + voice.ARGS[1:] + ["--cold", "--periods", "2"]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "night_return.py",
          "NightReturn.cs.txt", "peer_visit.py", "viewer.py", "matched.py", "check_backup_package.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the isolated synthetic night visit")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and meta["args"]["cold"] and env["LW_WRITER"] == "1"
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Companion candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"NightReturn.cs.txt").read_bytes())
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
         (b"turn.Answer = topic;", b"LW.Voices.Answer(visitor, actor, topic.ToString()); turn.Answer = topic;"),
         (b"Waiting.Add(visitor, answer);",
          b"Waiting.Add(visitor, answer); LW.Voices.BeginReply(visitor, actor, topic.ToString());"),
         (b"Waiting.Remove(Window.Visitor);",
          b"Waiting.Remove(Window.Visitor); LW.Voices.Closed(Window.Actor, answered);"))
    hook("Custom/Shardfolk/CompanionParty.cs",
         (b"if (refusal != null)",
          b"LW.Voices.Decision(m_Owner, m_Body, approve, refusal != null); if (refusal != null)"))


class Hearing(voice.Hearing):
    def run(self):
        phase = "setup"
        players = []
        try:
            peer.tree()
            while not self.signaled("start-voices"):
                self.alive()
                self.cancel.wait(0.05)
            path = self.lab.safe(self.folder/"voices.tsv")
            record = path.read_text("utf-8-sig").splitlines()[0].split("\t")
            peer.check(record[0] == "cast" and len(record) == 11, "cast")
            leader, holder, original, contract, coins, horse, wraps, hz, boot = map(int,record[2:])
            peer.check(boot in (0,1) and hz == self.evidence["hz"] and
                       len({leader,holder,original,contract,coins,horse,wraps}) == 7, "roles")
            phase = "admit"
            players = peer.wave_login(self.lab, self.proc, self.env, boot + 1, (1, 2))
            peer.clear(self.env)
            assistant, rider = players
            sockets = {p.s:p for p in players}
            evidence = self.evidence
            events = evidence["actions"] = []

            def act(name, player, packet):
                events.append([name, player.seat, peer.qpc()])
                player.s.sendall(packet)

            closing = ping = hire = lifted = hire_at = 0
            selected = None
            mounted = departed = deployed = paid = sent = continued = False
            phase = "visit"
            while True:
                self.alive()
                now = peer.qpc()
                if not closing and self.signaled("end-voices"):
                    closing = evidence["depart"] = now
                if selected is not None and self.signaled("return"):
                    rider.on_packet(selected, now)
                    selected = None
                    evidence["released"] = peer.qpc()
                together = all("entered" in p.times for p in players)
                if together and "joined" not in evidence:
                    peer.check(assistant.serial == holder and rider.serial == original, "wrong character")
                    evidence["joined"] = now
                    print("Both protocol players connected", flush=True)
                if not closing and together and not boot and not mounted and self.signaled("mount"):
                    act("mount", rider, struct.pack(">BI",6,horse))
                    mounted = True
                if mounted and not departed and self.signaled("mounted") and not rider.pending:
                    evidence["mountedExit"] = peer.qpc()
                    sockets.pop(rider.s)
                    rider.s.close()
                    departed = True
                if not closing and not deployed and "entered" in assistant.times and self.signaled("hire"):
                    act("deploy", assistant, struct.pack(">BI",6,contract))
                    deployed, hire_at = True, now
                if not boot and not closing and deployed and not lifted and now > hire_at + hz:
                    target = self.lab.safe(self.folder/"deployed")
                    if target.exists() and target.stat().st_size:
                        hire = int(target.read_text("utf-8-sig"))
                        peer.check(0 < hire < 0x40000000 and hire not in (leader,holder,original,horse), "hire")
                        evidence["hire"] = hire
                        act("lift", assistant, struct.pack(">BIH",7,coins,25))
                        lifted = now
                if lifted and not paid and now-lifted > hz//4:
                    act("pay", assistant, struct.pack(">BIhhbBI",8,coins,-1,-1,0,0,hire))
                    paid = True
                if boot and together and not sent and self.signaled("present"):
                    rider.request("speak", now)
                    assistant.request("speak", now)
                    sent = True
                if sent and not continued and all(p.utterances and "speak" not in p.pending for p in players):
                    self.lab.atomic(self.lab.safe(self.folder/"continued"), b"1")
                    continued = True
                if not closing and now >= ping:
                    for p in sockets.values():
                        if "entered" in p.times and not p.pending:
                            p.request("ping", now)
                    ping = now + 5*hz
                if closing and now-closing > hz and not any(p.pending for p in players):
                    break
                readable, _, _ = select.select(list(sockets), [], [], 0.025)
                for s in readable:
                    data = s.recv(65536)
                    stamp = peer.qpc()
                    peer.check(data, "unexpected close")
                    player = sockets[s]
                    for packet in player.reader.read(data):
                        if boot and player is rider and packet[0] == 0xA9:
                            peer.check(selected is None and "listedAgain" not in evidence, "selection")
                            evidence["listedAgain"] = stamp
                            selected = packet
                            continue
                        player.on_packet(packet, stamp)
            evidence["ended"] = peer.qpc()
        except Exception as error:
            self.evidence["failure"] = phase
            self.evidence["category"] = type(error).__name__
            if isinstance(error, peer.InvalidWave):
                self.evidence["condition"] = error.args[0]
        finally:
            for player in players:
                player.s.close()
                self.evidence["players"].append(player.result())
            peer.clear(self.env)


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
                    "Companion client or witness incomplete")
    else:
        lab.require(not event.get("client") and not event.get("hearing"), "Unexpected visitor during read")
    lab.require(event["rows"][-1]["clients"] == 0 and event["rows"][-1]["saves"] == int(idx < 2)
                and event["save"] == (idx < 2) and not any(r["saves"] for r in event["rows"] if r["clients"]),
                "Unsettled companion visit")
    event["nightImage"] = image(lab)
    current = lab.verify_pair()
    prior = lab.verify_pair(True) if idx else {}
    assert current["sequence"] == min(idx + 1, 2) and (not idx or prior == meta["boots"][0]["pair"])
    pairs.verify(event["nightImage"], current["manifest"], prior.get("manifest"))
    print("Companion cut", idx, len(event["nightImage"]), flush=True)


def summary(meta):
    label = LABEL
    import check_machine
    assert __debug__ and meta["args"]["label"] == label and meta["args"]["world"] == "empty"
    assert meta["args"]["arch"] == "x64" and meta["args"]["cold"] and meta["args"]["periods"] == 2
    assert meta["candidate"] == candidate_image.ROSTER.archive and meta["exe"] == candidate_image.SHA
    assert meta["dataTree"] == TREE and meta["registryProof"]["inputs"] == REGISTRY
    assert set(meta["voiceInputs"]) == set(INPUTS) and meta["runner"] == meta["voiceInputs"]["lab.py"]
    assert meta["probes"]["Voices"] == meta["voiceInputs"]["NightReturn.cs.txt"]
    assert set(meta["voiceHooks"]) == {"Custom/Shardfolk/LocalTalk.cs", "Custom/Shardfolk/CompanionParty.cs"}
    assert meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"]
    assert check_machine.check(meta) == meta["success"]
    first, back, cold = boots = meta["boots"]
    rows = [[line.split("\t") for line in b["voices"]] for b in boots]

    def many(i, name, key=None):
        return [r for r in rows[i] if r[0] == name and (key is None or r[2] == key)]

    def one(i, name, key=None):
        item, = many(i, name, key)
        return item[2:] if key is None else item[3:]


    leader, holder, original, token, payment, ride, supply, hz, _ = one(0, "cast")
    assert len({leader,holder,original,token,payment,ride,supply}) == 7
    assert all(int(x) > 0 for x in (leader,holder,original,token,payment,ride,supply))
    for i,b in enumerate(boots):
        assert b["index"] == i and b["save"] == (i < 2)
        pairs.verify(b["nightImage"], boots[min(i,1)]["pair"]["manifest"],
                     boots[0]["pair"]["manifest"] if i else None)
        assert one(i,"cast") == one(0,"cast")[:-1]+[str(i)] and not many(i,"fail")
        assert [r[2:] for r in many(i,"site")] == [r[2:] for r in many(0,"site")]
        assert b["rows"][-1]["clients"] == 0 and b["rows"][-1]["saves"] == int(i < 2)
        assert all(r["accounts"] == 3 and not (r["saves"] and r["clients"]) for r in b["rows"])
        assert len(b["nightImage"]) == (43 if not i else 66)
        if i < 2:
            assert b["client"]["established"] and b["client"]["exit"] == 0 and not b["client"].get("watchdog")
            p = b["hearing"]
            assert len(p["players"]) == 2 and "failure" not in p and str(p["hz"]) == hz
            assert b["pair"]["sequence"] == i+1 and b["publication"]["people"] == 0
            assert sorted((r[2], r[3]) for r in many(i,"in")) == [(str(j),"Player") for j in range(3)]
            assert sorted(r[2:] for r in many(i,"out")) == [[str(j),"Player","Player"] for j in range(3)]
            assert sorted(r[2] for r in many(i,"logout")) == ["0","1","2"]
            assert one(i,"group","end")[:3] == ["7","7","7"]
            for kind in ("funds","rider","contract","group"):
                assert one(i,kind,"end") == one(i,kind,"saved")
        else:
            assert "pair" not in b and "publication" not in b and not any(r["clients"] for r in b["rows"])
            assert b["nightImage"] == back["nightImage"] and not b.get("client") and not b.get("hearing")
        if i:
            assert one(i-1,"funds","saved") == one(i,"funds","opening")
        assert not b.get("forced") and b["shutdownMarks"] == dict(exiting=1,shutdown=1,done=True)
        if i < 2:
            assert b["strategies"] == ["parallel"] and check_machine.published(b)
        # A startup horse can enter automatic stabling until the owner logs in.
        riders = many(i,"rider")
        mounted = [ride,original,original,"True","False"]
        unmounted = ["0","0",original,"True","False"]
        stable = ["0","0","0","False","True"]
        phases = [state for state, group in groupby(r[3:8] for r in riders)]
        if i == 0:
            assert phases == [unmounted,stable,unmounted,mounted]
            first_login = int(many(i,"in","2")[0][1])
            assert all(int(r[1]) < first_login for r in riders if r[3:8] == stable)
            assert one(i,"rider","ready")[:5] == unmounted
            assert one(i,"rider","mounted")[:5] == mounted
        else:
            assert phases == [mounted]
        for r in riders:
            assert r[8:11] == [supply,"3",original] and r[13:] == ["400","True"]
        for r in many(i,"contract"):
            assert r[3] == holder
        for r in many(i,"funds"):
            assert r[3:4] == one(0,"funds","opening")[:1] and r[7] == one(0,"funds","opening")[4]
            assert r[9:] == one(0,"funds","opening")[6:] and r[-2:] == ["600","0"]

    a = first["hearing"]
    assert sorted(x[0] for x in a["actions"]) == sorted(["mount","deploy","lift","pay"])
    assert a["joined"] <= a["mountedExit"] < a["depart"]
    assert one(0,"logout","2") == ["True","False","True","True","True"]
    assert one(1,"logout","2") == ["False","True","True","True","False"]
    assert one(1,"excluded") == ["True","True","False"]
    away = one(0,"double","away")
    identity,pack,stock,n,mount = away[:5]
    assert len({pack,stock,token,supply,payment}) == 5 and len({identity,mount,ride,original,leader,holder}) == 6
    assert n == "3" and "0" not in away[:5] and away[5:10] == ["True","0","True","600","400"]
    for i,key in [(0,"away"), (0,"end"), (0,"saved"), (1,"opening"), (1,"away")]:
        assert one(i,"double",key)[:10] == away[:10]
        assert one(i,"rider",key)[:2] == [ride,original] and one(i,"rider",key)[8:10] == ["True","False"]
    for i,key in [(0,"mounted"), (1,"returned"), (1,"continued"), (1,"end"), (2,"opening"), (2,"end")]:
        assert not many(i,"double",key) and one(i,"rider",key)[:2] == [ride,original]
    assert not many(0, "decision") and not many(0,"order")
    coin, deleted, quantity, parent, holding = one(0,"coin","opening")
    assert [deleted, quantity, parent, holding] == ["False","1",one(0,"funds","opening")[0],"False"]
    for i in range(3):
        for stage in ("opening","end") + (("saved",) if i < 2 else ()):
            assert one(i,"coin",stage) == one(0,"coin","opening")
    assert one(0,"funds","opening")[1:4] == ["1","7","0"] and one(0,"funds","opening")[5:7] == ["25","7"]
    for i in range(3):
        assert one(i,"funds","end")[1:7] == ["1","7","0",one(0,"funds","opening")[4],"0","7"]
    assert one(0,"contract","opening")[1:5] == ["True","0","300","7"]
    for i,key in [(0,"paid"),(1,"renewed")]:
        c = one(i,"contract",key)
        assert c[1] == "False" and c[2] == c[5] != "0" and c[6:10] == ["325","7","1","True"]
    assert one(1,"contract","token")[1:5] == ["True","0","325","7"]
    assert one(2,"contract","end")[1:5] == ["True","0","325","7"]
    assert one(1,"decision") == [leader,identity,"True","False"]
    assert one(1,"group","asking")[3:11] == ["5","2","0",leader,"0","1","1","True"]
    pending = one(1,"pending")
    assert pending[:6] == [identity,"Day","True","True","True","True"] and int(pending[6]) > 0
    assert pending[7:] == ["0"] and not many(1,"reply")
    assert one(1,"closed")[:4] == [identity,"False","False","False"]
    assert one(1,"gone") == [identity]+["True"]*5+["False","False"]
    p = back["hearing"]
    since = int(many(1,"pending")[0][1])
    stopped = int(many(1,"closed")[0][1])
    login = int(many(1,"in","2")[0][1])
    formed = int(many(1,"group","formed")[0][1])
    assert one(1,"group","formed")[3:8] == ["5","2","0",leader,"0"]
    assert formed < p["listedAgain"] <= since <= p["released"] <= stopped <= login
    assert login + int(hz)*6 <= int(many(1,"group","end")[0][1])
    assert all(any(r[0]=="speak" and r[-1]==1 for r in v["replies"]) for v in p["players"])
    deploy, = p["actions"]
    assert deploy[:2] == ["deploy",1] and p["listedAgain"] <= deploy[2] <= since
    assert all(r[3:13] == away[:10] for i in range(3) for r in many(i,"double"))
    assert all(v["times"]["entered"] < next(r[2] for r in v["replies"] if r[0] == "speak")
               for v in p["players"])
    assert one(1,"closed")[4:] == ["True","False"]
    assert one(1,"group","returned")[3:11] == ["0","0","0","0","0","1","1","False"]
    assert not many(2,"double")
    assert not any(int(r[1]) >= stopped for r in many(1,"double"))
    for i in (0,1):
        for section in ("funds","rider","contract","coin"):
            assert one(i,section,"saved") == one(i+1,section,"opening")
        assert one(i,"contract","saved")[6:12] == ["325","7","1","True","True","True"]
    return dict(seats=2, hireGold=25, remaining=325, pendingWithSeat=True,
                closeMs=round((stopped-since)*1000/int(hz),3), mounted=True, excluded=True)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--closed"]
    raw = gzip.decompress(RECEIPT.read_bytes())
    assert hashlib.sha256(raw).hexdigest() == "afa22715293aeb6dc03d1973be98e2a578e51459d9124932d1a346f02d08efb3"
    data = json.loads(raw)
    assert data["head"] == "12e04cf8ff7e8fa626eafa0c350bc821121dff0f"
    assert not data["success"] and data["failure"] == "AssertionError" and "night" not in data
    print("Original assertion failed. Reconciled observation", summary(data))
