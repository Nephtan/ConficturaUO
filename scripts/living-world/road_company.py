"""Disposable party visit using three synthetic player seats, ordinary client packets and native decisions."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import secrets
import select
import struct
import sys

import candidate_image
import peer_visit as peer
import voice_visit as voice

LABEL = "lw466"
TREE = candidate_image.ROSTER.tree
REGISTRY = "db6a3edc4ef36fc8dd5d83d9390c45203424f1a3f12ac7db218cfc4b4de4138d"
ARGS = [LABEL] + voice.ARGS[1:]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "road_company.py",
          "RoadCompany.cs.txt", "peer_visit.py", "viewer.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the sterile party visit")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and not meta["args"]["cold"]
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_", "SF_DIALOGUE"))}
                    == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Party candidate")
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"RoadCompany.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)


class Hearing(voice.Hearing):
    def progress(self, players, sockets, now, hz):
        leader, visitor = players
        clock = self.evidence.setdefault("steps", {})
        if self.waiting is not None or now < self.next:
            return
        for key in ("human", "step", "first", "second", "releaseone", "releasetwo", "double",
                    "passive", "idle", "assist", "confirm", "interfere", "challenge", "releasecopy"):
            if key in clock or not self.signaled(key):
                continue
            clock[key] = peer.qpc()
            self.next = now + hz
            if key in ("human", "first", "second", "double"):
                index = {"human":0, "first":4, "second":5, "double":6}[key]
                self.waiting = (key, self.cast[index], 0)
                leader.s.sendall(struct.pack(">BHHB", 0xbf, 6, 6, 1))
            elif key == "step":
                if leader.here == leader.home and leader.moves < 2:
                    if not leader.pending:
                        leader.request("move", now)
                    del clock[key]
            elif key.startswith("release"):
                index = {"releaseone":4, "releasetwo":5, "releasecopy":6}[key]
                leader.s.sendall(struct.pack(">BHHBI", 0xbf, 10, 6, 2, self.cast[index]))
            elif key == "passive":
                leader.s.sendall(peer.speak("Mira, passive"))
            elif key == "interfere":
                visitor.s.sendall(struct.pack(">BI", 5, self.foe))
            else:
                if key == "idle":
                    rows = self.path.read_text("utf-8-sig").splitlines()
                    foe, = [r.split("\t") for r in rows if r.startswith("foe\t")]
                    self.foe = int(foe[2])
                    peer.check(self.foe > 0 and self.foe not in self.cast, "opponent")
                self.waiting = (key, self.foe, 1)
                leader.s.sendall(peer.speak("Mira, attack"))
            break

    def receive(self, player, packet, stamp):
        if packet[0] != 0x6c or player.seat != 1 or self.waiting is None:
            return
        key, serial, flags = self.waiting
        peer.check(len(packet) == 19 and packet[1] == 0 and packet[6] == flags, "unexpected cursor")
        # The server resolves mobile targets by serial and checks actual server position and visibility.
        player.s.sendall(packet[:7] + struct.pack(">IHHhH", serial, 0, 0, 0, 0))
        self.evidence.setdefault("targets", []).append([key, stamp, serial, flags])
        self.waiting = None

    def run(self):
        phase = "setup"
        players = []
        try:
            peer.tree()
            while not self.signaled("start-voices"):
                self.alive()
                self.cancel.wait(0.08)
            path = self.lab.safe(self.folder/"voices.tsv")
            record = path.read_text("utf-8-sig").splitlines()[0].split("\t")
            peer.check(record[0] == "cast" and len(record) == 11, "cast")
            self.cast = [int(s) for s in record[2:10]]
            peer.check(len(set(self.cast)) == 8 and min(self.cast) > 0, "actor list")
            actors = {self.cast[i]:i for i in (3, 4, 5, 6)}
            self.path, self.waiting, self.next = path, None, 0
            phase = "admit"
            players = peer.wave_login(self.lab, self.proc, self.env, 1, (1, 2))
            peer.clear(self.env)
            phase = "listen"
            sockets = {p.s:p for p in players}
            closing = 0
            next_ping = 0
            hz = self.evidence["hz"]
            while True:
                self.alive()
                now = peer.qpc()
                if not closing and self.signaled("end-voices"):
                    closing = now
                    self.evidence["depart"] = now
                if all("entered" in p.times for p in players):
                    if not self.evidence.get("joined"):
                        self.evidence["joined"] = now
                        print("Both synthetic listeners in the world", flush=True)
                    if not closing:
                        self.progress(players, sockets, now, hz)
                    if not closing and now >= next_ping:
                        for p in sockets.values():
                            if not p.pending:
                                p.request("ping", now)
                        next_ping = now + 5*hz
                if closing and now-closing > hz and not any(p.pending for p in players):
                    break
                readable, _, _ = select.select(list(sockets), [], [], 0.04)
                for s in readable:
                    data = s.recv(65536)
                    stamp = peer.qpc()
                    peer.check(data, "unexpected close")
                    player = sockets[s]
                    for packet in player.reader.read(data):
                        player.on_packet(packet, stamp)
                        self.receive(player, packet, stamp)
                        row = voice.fingerprint(packet, actors)
                        if row is not None:
                            self.evidence["heard"].append([stamp, player.seat] + row)
            self.evidence["ended"] = peer.qpc()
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

collect = voice.collect


def seal(lab, meta, event):
    # A failure in the offline reader must not interfere with the native shutdown record.
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save")
                and len(event["hearing"]["players"]) == 2 and "failure" not in event["hearing"],
                "Incomplete party visit")
    print("Party rows", len(event["voices"]), flush=True)


RUN = "3fee701c4eddcbbdaed5ba637860c61558b88e3e"
RAW = "02377425b12eb20399932f983ee0830366ca3c2970b90a1d175ddcd4ffff98f9"


def bindings(data):
    import check_machine
    import subprocess
    assert (data["success"] and not data["edits"] and data["source"] == data["head"] == RUN
            and data["dataTree"] == TREE and data["candidate"] == candidate_image.ROSTER.archive
            and data["exe"] == candidate_image.SHA and data["registryProof"]["inputs"] == REGISTRY
            and data["args"]["label"] == LABEL and data["args"]["world"] == "empty"
            and data["args"]["probe"] == "Voices" and check_machine.check(data))
    def source(file):
        return subprocess.check_output(["git", "show", RUN + ":" + file], cwd=RECEIPT.parents[3])

    assert set(data["voiceInputs"]) == set(INPUTS)
    for name, digest in data["voiceInputs"].items():
        blob = source("scripts/living-world/" + name)
        assert digest in (sha256(blob).hexdigest(), sha256(blob.replace(b"\n", b"\r\n")).hexdigest())
    assert not data.get("voiceHooks")
    assert data["voiceInputs"]["RoadCompany.cs.txt"] == data["probes"]["Voices"]


def summary(boot):
    rows = [r.split("\t") for r in boot["voices"]]
    h = boot["hearing"]
    hz = h["hz"]
    assert (boot["shutdownMarks"] == dict(exiting=1, shutdown=1, done=True)
            and boot["client"]["exit"] == 0 and boot["client"]["established"] and "failure" not in h
            and not boot["save"] and boot["rows"][-1]["clients"] == 0
            and all(r["accounts"] == 4 and r["bodies"] == 3 and r["healthy"] == "True"
                    and r["saves"] == 0 for r in boot["rows"]))
    ticks = [int(r[1]) for r in rows]
    assert ticks == sorted(ticks)

    def many(key):
        return [r for r in rows if r[0] == key]

    def fields(key):
        return [" ".join(r[2:]) for r in many(key)]

    cast, = many("cast")
    assert len(set(cast[2:10])) == 8 and hz == int(cast[10])
    orin, hettie, corwin, host, first, second, double, original = cast[2:10]
    assert not many("fail") and fields("ready") == ["True False True"]
    assert sorted(r[2:5] for r in many("in")) == [[str(i),"Player","False"] for i in range(3)]
    assert sorted(fields("out")) == ["%d Player Player" % i for i in range(3)]
    sites = {int(r[2]): r[3:] for r in many("site")}
    assert len(sites) == len(many("site")) == 9
    assert all(r[5:] == sites[int(r[2])] for r in many("in"))
    assert fields("arrival") == ["1 True 2 True"]
    company, = many("company")
    assert company[2:] == [host, hettie] + sites[7][:2] + sites[3][:2] + ["True", "True"]
    room, = many("room")
    assert room[2:] == [first, second] + sites[4][:2] + sites[5][:2] + sites[7][:2] + ["7"]
    leaders = h["players"]
    assert len(leaders) == 2
    assert [r[-1] for r in leaders[0]["replies"] if r[0] == "move"] in ([1, 2], [2])
    changes = many("roster")
    assert [int(r[3]) for r in changes] == [0,1,2,3,4,3,2,3,2]
    assert all(r[4:7] == ["True"]*3 and r[-1] == "0" for r in changes[2:])
    assert all(r[7:10] == ["False"]*3 for r in (changes[2], changes[6], changes[8]))
    assert changes[4][7:10] == ["True","True","False"] and changes[7][7:10] == ["False","False","True"]
    after, = many("after")
    assert after[2:4] != room[4:6] and after[4:6] != room[6:8] and after[6] == "4"
    clock = h["steps"]
    assert (clock["human"] < int(changes[2][1]) < int(company[1]) < int(room[1]) < int(after[1]) <
            clock["releaseone"] < clock["releasetwo"] < clock["double"] < clock["passive"])
    lines = ["I'll wait for your attack order.", "I can't attack that.",
             "That could kill us. Repeat on the same foe within twenty seconds.",
             "As you wish. Stay close!", "I can't attack that."]
    heard = h["heard"]
    assert [p[1:] for p in heard] == [[1, 6, 0xae, 0, sha256(s.encode()).hexdigest()] for s in lines]
    assert [r[0] for r in heard] == sorted(r[0] for r in heard)
    assert [r[2:] for r in many("answer")] == [[str(n), hettie, double, "spoken/" + order]
                for n,order in [(10,"Passive"), (11,"Refuse"), (13,"Warn"), (14,"Attack"), (16,"Refuse")]]
    foe, = many("foe")
    assert foe[3:6] == sites[8] and foe[-2:] == ["True","True"] and foe[2] not in cast[2:10]
    wanted = [("human", orin), ("first", first), ("second", second), ("double", double)]
    wanted += [(k, foe[2]) for k in ("idle", "assist", "confirm", "challenge")]
    assert [(k,str(serial)) for k,t,serial,f in h["targets"]] == wanted
    assert all(h["steps"][k] < t and f == int(str(serial)==foe[2]) for k,t,serial,f in h["targets"])
    assert len(many("foe")) == 1 and len(many("result")) == 1
    assert fields("result") == ["2 True True True True True 0 1 5"]
    fights = many("fight")
    assert all(r[5] == "0" and r[10] == "True" for r in fights)
    def state(phase):
        return [r for r in fights if int(r[2]) == phase]
    assert all(state(i) for i in range(11,18))
    assert state(11)[0][3:8] == ["2","0","0","0","0"]
    assert int(state(12)[-1][4]) > 0 and state(12)[-1][3] == "7"
    assert any(r[3] == "15" and int(r[6]) > 0 and r[7] == "0" for r in state(14))
    assert state(15)[-1][3] == "1" and int(state(15)[-1][7]) > 0
    assert all(r[6] == state(15)[-1][6] and int(r[3]) & 14 == 0 for r in state(16) + state(17))
    when = {name:t for name,t,serial,f in h["targets"]}
    assert (int(state(11)[0][1]) < when["idle"] < int(state(12)[-1][1]) < when["assist"] <
            when["confirm"] < int(state(14)[-1][1]) < clock["interfere"] < int(state(15)[-1][1]) <
            when["challenge"] < int(state(17)[0][1]) < clock["releasecopy"])
    assert when["confirm"] - when["assist"] < hz*20
    assert all(state(15)[-1][i] == "True" for i in (10,12))
    assert all(r[9] == "False" for r in state(16)+state(17))
    assert int(state(17)[-1][7]) > int(state(15)[-1][7])
    finish, = many("finish")
    assert finish[2:5] == state(17)[-1][4:5] + state(17)[-1][6:8]
    assert finish[6:] == ["True","False","True","True","True"]
    assert int(finish[1]) - int(state(16)[0][1]) >= 4 * hz
    cuts = many("cut")
    assert cuts[-1][2:6] == ["end","19","7","7"]
    assert all(r[6:14] == ["True"]*5 + ["2","2","7"] for r in cuts)
    return dict(room=room[2:], after=fields("after"), party=fields("result"),
                hits=finish[2:5], cuts=len(cuts), targets=len(h["targets"]),
                interval=(int(finish[1])-int(state(16)[0][1]))/hz)


def controls(boot):
    from copy import deepcopy
    tests = {
        "overheard": lambda b: b["hearing"]["heard"][1].__setitem__(1,2),
        "stale": lambda b: b["hearing"]["targets"][6].__setitem__(1,b["hearing"]["targets"][5][1]),
        "different foe": lambda b: b["hearing"]["targets"][-1].__setitem__(2,0),
        "step": lambda b: next(r for r in b["hearing"]["players"][0]["replies"]
                               if r[0]=="move" and r[-1]==2).__setitem__(-1,0)}
    for name, key, index, value in (("identity","company",3,"0"), ("members","arrival",4,"1"),
                                    ("yield","room",10,"3"), ("retained","result",5,"False"),
                                    ("silent","answer",5,"spoken/Attack"), ("late hit","fight",6,"99"),
                                    ("still legal","fight",3,"7"), ("follower","roster",10,"1"),
                                    ("stock","cut",12,"3")):
        def change(b,k=key,i=index,s=value):
            j = max(j for j,r in enumerate(b["voices"]) if r.startswith(k+"\t"))
            fields = b["voices"][j].split("\t")
            fields[i] = s
            b["voices"][j] = "\t".join(fields)
        tests[name] = change
    for name, change in tests.items():
        changed = deepcopy(boot)
        change(changed)
        try:
            summary(changed)
        except AssertionError:
            continue
        raise AssertionError(name)
    return len(tests)


if __name__ == "__main__":
    if sys.argv[1:] != ["--closed"] or not __debug__:
        raise SystemExit("Use --closed with assertions")
    raw = gzip.decompress(RECEIPT.read_bytes())
    assert sha256(raw).hexdigest() == RAW
    data = json.loads(raw)
    bindings(data)
    one, = data["boots"]
    print(summary(one), "rejected", controls(one))
