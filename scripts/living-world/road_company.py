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
