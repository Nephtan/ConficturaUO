"""One sterile, offline interruption in the current packet and command paths."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import secrets
import select
import sys

import candidate_image
import peer_visit as peer
import voice_visit as voice

LABEL = "lw465"
TREE = candidate_image.ROSTER.tree
REGISTRY = "bef91834083c0b28577e66708883c388182f1dcf3de740bdb5f411c669555e93"
ARGS = [LABEL] + voice.ARGS[1:]
RECEIPT = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"/(LABEL + ".json.gz")
INPUTS = ("lab.py", "onward.py", "voice_visit.py", "Voices.cs.txt", "quiet_service.py",
          "QuietService.cs.txt", "peer_visit.py", "viewer.py")


def lock(lab):
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.port == peer.ADDRESS[1]
                and not RECEIPT.exists() and lab.git("rev-parse", "HEAD:Data") == TREE
                and not lab.git("status", "--porcelain"), "Only the sterile service visit")


ADAPTER = b"""
        internal static void Simulate()
        {
            if (!Core.Service || Available || Mode != null || Scope != null ||
                Environment.GetEnvironmentVariable("LW_STERILE") != "1" ||
                Environment.GetEnvironmentVariable("LW_LOCKED") != "1" ||
                Environment.GetEnvironmentVariable("LW_SAVE") != "0")
                throw new InvalidOperationException("offline");
            Mode = "offline";
            Scope = "fixture";
            Enabled = true;
        }

        internal static string TestCounts
        {
            get
            {
                return String.Format("{0}/{1}/{2}/{3}/{4}/{5}",
                    Attempts, Accepted, Fallback, Discarded, Last, Active != null);
            }
        }

        internal static bool EndTestWait()
        {
            if (!Enabled || Mode != "offline" || Last != "backoff" || Active != null)
                return false;
            Retry = Stopwatch.GetTimestamp() - 1;
            return true;
        }
    }
}
"""


def adapter(source):
    # Keep request, cancel, cache, opt-in and response checks. No executable worker in this build.
    dispatch = b"ThreadPool.QueueUserWorkItem(Invoke, work)"
    tail = b"        private static void Invoke(object state)"
    assert source.count(dispatch) == source.count(tail) == 1
    source = source[:source.index(tail)].replace(dispatch, b"LW.Voices.Queue(work)") + ADAPTER
    assert not any(x in source for x in (b"ProcessStartInfo", b"Process.Start", b"new Process(", b"QueueUserWorkItem"))
    return source


def prepare(lab, meta, env):
    lab.require(meta["dataTree"] == TREE and meta["candidate"] == candidate_image.ROSTER.archive
                and meta["exe"] == candidate_image.SHA and env["LW_LOCKED"] == env["LW_STERILE"] == "1"
                and meta["args"]["label"] == LABEL and not meta["args"]["cold"]
                and not (lab.stage/"Saves").exists() and not (lab.stage/"ShardfolkState").exists()
                and {k.upper() for k in env if k.upper().startswith(("SF_NAME_", "LW_SEAT_", "SF_DIALOGUE"))}
                    == {"SF_NAME_PLAYER"}
                and meta["viewer"]["access"] == "Player" and not meta["viewer"]["plugins"], "Service candidate")
    meta["viewer"]["access"] = "Owner"
    meta["voiceInputs"] = {f:lab.sha(lab.here/f) for f in INPUTS}
    for role in peer.ROLES[1:]:
        env["SF_NAME_" + role] = "lw-" + secrets.token_hex(8)
        env["LW_SEAT_" + role] = secrets.token_hex(12)
    target = lab.safe(lab.stage/lab.SCRIPT/"LWVoices.cs")
    assert lab.sha(target) == meta["probes"]["Voices"] == meta["voiceInputs"]["Voices.cs.txt"]
    lab.atomic(target, (lab.here/"QuietService.cs.txt").read_bytes())
    meta["probes"]["Voices"] = lab.sha(target)
    path = "Custom/Shardfolk/DialogueProvider.cs"
    dest = lab.safe(lab.stage/lab.SCRIPT/path)
    before = lab.sha(dest)
    lab.atomic(dest, adapter(dest.read_bytes()))
    meta["voiceHooks"] = {path: [before, lab.sha(dest)]}


class Hearing(voice.Hearing):
    def progress(self, players, sockets, now, hz):
        guest, leaving = players
        clock = self.evidence.setdefault("steps", {})
        def say(key, who, line):
            clock[key] = peer.qpc()
            who.s.sendall(peer.speak(line))

        if not self.started:
            if self.signaled("visitors"):
                self.started = True
                say("on", leaving, "[FolkTalk on")
        elif "first" not in clock:
            if now - clock["on"] > hz // 2:
                say("first", leaving, "Torin, what brings you joy?")
        elif "close" not in clock:
            if self.signaled("leaving") and not leaving.pending:
                clock["close"] = peer.qpc()
                del sockets[leaving.s]
                leaving.s.close()
        elif "second" not in clock:
            if "secondOn" not in clock:
                if self.signaled("next"):
                    say("secondOn", guest, "[FolkTalk on")
            elif now - clock["secondOn"] > hz // 2:
                say("second", guest, "Nola, what sound do you like?")
        elif "failure" not in clock:
            if self.signaled("backoff"):
                clock["failure"] = now
        elif now - clock["failure"] > 7*hz:
            if "third" not in clock:
                say("third", guest, "Torin, how do you relax?")
        elif guest.moves < 4 and "move" not in guest.pending and now-clock.get("lastMove",0) > hz:
            guest.request("move", now)
            clock["lastMove"] = now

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
            self.started = False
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
                "Incomplete service visit")
    print("Service rows", len(event["voices"]), flush=True)
