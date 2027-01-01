"""One isolated ClassicUO staff/player visit with two ordinary listening seats.

No world import, personal profiles, ambient credentials or raw dialogue. Only
decoded messages by the three synthetic speakers become receipt fingerprints.
"""
from hashlib import sha256
import re
import secrets
import select
import sys
import threading

import candidate_image
import peer_visit as peer

LABEL = "lw438"
ARGS = [LABEL, "--probe", "Voices", "--world", "empty", "--seconds", "480", "--cpu", "six", "--arch", "x64"]
REGISTRY = "612fbe8ff38d6f772cf782303adeabf1536daafb549fa94ec078b6b85ed3e176"


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and lab.git("rev-parse", "HEAD:Data") == candidate_image.SPEECH.tree, "Speech study only")


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == candidate_image.SPEECH.tree and meta["candidate"] == candidate_image.SPEECH.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and not meta["args"]["cold"]
                and not (lab.stage/"Saves/Accounts/accounts.xml").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_"))} == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Speech candidate")
    meta["viewer"]["access"] = "Owner"
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in
                           ("voice_visit.py", "Voices.cs.txt", "check_voices.py", "peer_visit.py", "viewer.py")}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)


def fingerprint(packet, actors):
    if not packet or packet[0] not in (0xAE, 0x1C) or len(packet) < 10:
        return None
    speaker = int.from_bytes(packet[3:7], "big")
    if speaker not in actors:
        return None
    tag = packet[0]
    unit, offset, codec = (2, 48, "utf-16be") if tag == 0xAE else (1, 44, "ascii")
    peer.check(int.from_bytes(packet[1:3], "big") == len(packet) and len(packet) >= offset + unit
               and packet[-unit:] == bytes(unit), "speech format")
    line = packet[offset:-unit].decode(codec, "strict")
    return [actors[speaker], tag, packet[9], sha256(line.encode()).hexdigest()]


class Hearing(peer.Wave):
    def __init__(self, lab, proc, folder, env, event):
        self.lab, self.proc, self.folder = lab, proc, folder
        self.env = {k:env[k] for role in peer.ROLES[1:] for k in ("SF_NAME_" + role, "LW_SEAT_" + role)}
        self.evidence = event["hearing"] = dict(hz=peer.frequency(), heard=[], players=[])
        self.cancel = threading.Event()
        self.thread = threading.Thread(target=self.run, name="two-listeners", daemon=True)
        self.thread.start()

    def actions(self, players):
        pass

    def receive(self, player, packet, stamp):
        pass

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
            actors = {int(record[i+2]):i for i in (3, 4, 5)}
            peer.check(len(actors)==3 and min(actors)>0, "speaker list")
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
                        self.actions(players)
                    if not closing and now >= next_ping:
                        for p in players:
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
                        row = fingerprint(packet, actors)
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


def collect(lab, event, folder):
    file = lab.safe(folder/"voices.tsv")
    rows = file.read_text("utf-8-sig").splitlines() if file.is_file() else []
    lab.require(all(re.fullmatch(r"[a-z]+\t[0-9]+(?:\t[-a-zA-Z0-9/]{1,64}){1,13}", r) for r in rows),
                "Unrecognized speech evidence")
    event["voices"] = rows


def seal(lab, meta, event):
    import check_voices
    lab.require(event["client"]["established"] and not event["client"].get("watchdog")
                and event["client"]["exit"] == 0 and event["rows"][-1]["clients"] == 0
                and all(r["saves"] == 0 for r in event["rows"]) and not event.get("save"),
                "Speech visitor did not exit normally")
    event["dialogue"] = check_voices.settled(event)
    print("Speech and staff check", event["dialogue"], flush=True)
