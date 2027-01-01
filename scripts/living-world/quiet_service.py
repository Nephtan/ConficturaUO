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


RUN = "da3a758f840eab72ba0d4678488885101b0938a4"
RAW = "9841a26e1fad73eb1790aae41cabe12ec785f8e0d3795de0ce2b5b6a4c25a7a5"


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
    path = "Custom/Shardfolk/DialogueProvider.cs"
    before = source("Data/Scripts/"+path).replace(b"\n", b"\r\n")
    assert data["voiceHooks"] == {path:[sha256(b).hexdigest() for b in (before, adapter(before))]}
    assert data["voiceInputs"]["QuietService.cs.txt"] == data["probes"]["Voices"]


def summary(boot):
    rows = [r.split("\t") for r in boot["voices"]]
    h = boot["hearing"]
    hz = h["hz"]
    assert (boot["shutdownMarks"] == dict(exiting=1, shutdown=1, done=True)
            and boot["client"]["exit"] == 0 and boot["client"]["established"] and "failure" not in h
            and not boot["save"] and boot["rows"][-1]["clients"] == 0
            and all(r["accounts"] == 4 and r["bodies"] == 2 and r["healthy"] == "True"
                    and r["saves"] == 0 for r in boot["rows"]))
    ticks = [int(r[1]) for r in rows]
    assert ticks == sorted(ticks)

    def many(key):
        return [r for r in rows if r[0] == key]

    def fields(key):
        return [" ".join(r[2:]) for r in many(key)]

    cast, = many("cast")
    assert len(set(cast[2:9])) == 7 and hz == int(cast[9]) and cast[10] == "21"
    assert not many("fail") and fields("ready") == ["7 7 7"]
    assert [r[2:5] for r in many("in")] == [["1","Player","False"],["2","Player","False"],["0","Owner","False"]]
    assert fields("out") == ["2 Player Player","0 Owner Owner","1 Player Player"]
    assert fields("switch") == ["1 Player Owner Owner True True True False", "2 Owner Owner Player True True True False"]
    assert fields("cmd") == [
        "0 Owner botwatch True 0 True 2", "0 Owner botwatch True 0 False 2",
        "0 Owner botstats True 0 False 2", "0 Owner botllm True 0 False 2",
        "2 Player folktalk True 0 False 2", "1 Player folktalk True 0 False 2",
        "0 Player folktalk True 0 False 2", "0 Player folktalk True 0 False 2",
        "0 Owner botllm True 0 False 2", "0 Owner botllm False 1 False 2",
        "0 Owner botstats False 1 False 2", "0 Owner botlist False 1 False 2"]
    assert fields("frame") == ["1 True Joy", "2 True Sound", "3 True Taste", "4 True Season"]
    assert fields("late") == ["True True False False"]
    assert [r[2] for r in many("result")] == [
        "topic","discarded","topic","unavailable","backoff","topic","ok","topic","limit"]
    assert [r[2:5] for r in many("ask") if r[5] == "True"] == [
        ["2","0","Joy"],["1","0","Sound"],["1","0","Rest"],["0","0","Taste"],["0","0","Season"]]
    assert all(r[6:] == ["Player","True","False"] for r in many("ask"))
    answers = many("answer")
    assert [r[2:7] for r in answers] == [
        ["1","1",cast[5],"Resident/Sound","3"], ["2","1",cast[6],"Resident/Rest","3"],
        ["3","0",cast[5],"Resident/Taste","3"], ["4","0",cast[6],"Resident/Season","3"]]
    assert all(r[8] == "Player" for r in answers)
    events = [r[0] if r[0] != "result" else r[2] for r in rows
              if r[0] in ("frame","out","late","resume","result","answer")]
    assert events == ("topic frame discarded out late topic frame unavailable answer backoff answer "
                      "resume topic frame ok answer topic frame limit answer out out").split()

    # One actual delivery per accepted question. Any late, duplicated or reordered line fails.
    spoken = ["I like hearing rain on the roof when I'm warm inside.",
              "Give me a quiet corner and a good story and I'm happy.",
              "I like hot bread after a morning of work.",
              "Autumn. I like the smell of fallen leaves."]
    assert len(h["heard"]) == len(spoken)
    for i,(packet, line) in enumerate(zip(h["heard"],spoken)):
        assert packet[1:] == [1, 3+i%2, 0xAE, 0, sha256(line.encode()).hexdigest()]
        assert int(answers[i][1]) <= packet[0] < int((answers+[many("out")[1]])[i+1][1])

    steps = h["steps"]
    assert int(many("frame")[0][1]) <= steps["close"] <= int(many("late")[0][1]) < steps["secondOn"]
    assert [p["seat"] for p in h["players"]] == [1,2]
    moves = [r for r in h["players"][0]["replies"] if r[0] == "move"]
    assert [r[-1] for r in moves] == [1,2,1,2]
    assert all(steps["failure"] <= due <= sent <= returned < steps["third"]
               for _,due,sent,returned,_ in moves)

    cuts, trades, states = map(many, ("cut","trade","state"))
    assert len(cuts) == len(trades) == len(states) and cuts[-1][2] == "end"
    index, = [i for i,c in enumerate(cuts) if c[2] == "checkout"]
    sale = trades[index]
    assert cuts[index][3:9] == ["7","4","Player","False","False","2"]
    assert sale[9] == "True" and sale[-1] == "Player" and int(sale[8]) > 0 and int(sale[8]) != int(cast[8])
    resume, = many("resume")
    assert 0 < int(sale[10]) == int(resume[2]) < int(answers[1][7]) < int(answers[0][7]) == 60
    assert answers[2][7] == "0" and answers[3][7] == "60"
    assert int(answers[1][1]) < int(sale[1]) < int(resume[1]) and resume[3] == "True"
    assert states[index][3:9] == ["2","2","0","True","True","2/0/2/1/backoff/False"]
    revisions = []
    for i,(cut,trade,state) in enumerate(zip(cuts,trades,states)):
        assert cut[2] == trade[2] == state[2] and cut[9:] == ["True"]*3
        assert trade[3:10] == (["21","4","100","7","0","0","False"] if i < index else
                                ["21","3","79","7","1",sale[8],"True"])
        assert trade[-1] == cut[5]
        rev = state[5:7]
        if not revisions or revisions[-1] != rev:
            revisions.append(rev)
        if rev[0] != "0":
            assert state[3:5] == ["4","4"] and state[7:9] == ["True","4/1/3/1/limit/False"]
    assert revisions == [["0","True"],["1","False"],["2","True"],["3","False"]]
    return dict(cuts=len(cuts), moves=2, delivered=len(answers), leftAtCheckout=int(resume[2]),
                stepsMs=round((moves[-1][3]-moves[0][1])*1000/hz, 2),
                disconnectMs=round((int(many("late")[0][1])-steps["close"])*1000/hz,3))

def controls(boot):
    from copy import deepcopy
    tests = {
        "duplicate": lambda b: b["hearing"]["heard"].append(b["hearing"]["heard"][0]),
        "stale": lambda b: b["hearing"]["heard"][2].__setitem__(-1,
                            sha256(b"I like the sound of the old hammer.").hexdigest()),
        "refused": lambda b: next(r for r in b["hearing"]["players"][0]["replies"]
                                   if r[0]=="move" and r[-1]==2).__setitem__(-1,0)}
    for name, key, index, value in (("details","frame",3,"False"), ("pending","late",4,"True"),
                                    ("double charge","state",8,"5/1/3/1/limit/False"),
                                    ("shelf","trade",4,"4"), ("purse","trade",5,"78"),
                                    ("custody","trade",9,"False"), ("enabled","state",6,"True"),
                                    ("privilege","switch",3,"Administrator")):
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
