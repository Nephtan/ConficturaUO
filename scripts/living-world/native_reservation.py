"""One sterile native write comparison. Both arms request the same save. Only the terminal answer differs."""
from hashlib import sha256
from pathlib import Path
import gzip
import json
import msvcrt
import os
import re
import subprocess
import threading
import time

from reservation_exchange import receive
from reservation_fixture import Publications, check, one, install as passive
from reservation_handoff import Decision, PULSE


SOURCE = "c22aaeda82457c7ae2d571d4100324d3932b322a"
COMMAND = ["lw299", "--source", SOURCE, "--probe", "Reservations", "--cold", "--seconds", "32"]
BEFORE_TIMER = "fba15a395dee2870a748f80c73ecddba5193b12be4787fd64435d720d3fef208"
PINS = {
    "LWSession.cs": "ec5d8db23763add33f6f4aa59618fa5548785616768fd7779b63dc5559ef6b5c",
    "LWTown.cs": "7c17f28c69b9aa619fd34a30a627791171dffd3bc44140e6bb04bb2234f7ecd4",
    "Timer.cs": "9a959f4d41c59a38ef78c5e781f65f49857e8c0a6c633965a90be6f5f82e209c",
    "StandingSpots.cs": "845da0441d488ec80944e5417351b7c94eb6213a5a753476c420848a3ce6c467",
    "ResidentTravel.cs": "7c8593c4d4463a5ac5ade3b24296626ee7aa079730f01f88aa20df73c6a96932",
    "Errands.cs": "2bc918a7bc86875e6665a068ee7545fe479dc74fc8b82af8c70eaf6bb55bfd23",
    "LWReservationExchange.cs": "4710869c2b8f2b0e7132c5e6f0a27693f29f408d2e7f3c1c966c1f402ab85961",
    "LWNativeReservation.cs": "f565e28e1720f443dc9423260c76597940dc0f9346880db5cd1b60de046cb201"
}


def dispatch(source):
    # Record the original due time before TimerThread advances it. The queue lock
    # synchronizes these writes with the actual callback, including the next one.
    site = "        private bool m_Queued;"
    code = one(source, site, site + """
        private long lwDue, lwCheck, lwTry, lwIn;
        public static readonly long[,] LWDispatch = new long[1024, 9];
        public static int LWCount;""")
    code = one(code, """                                lock (m_Queue)
                                    m_Queue.Enqueue(t);""", """                                t.lwDue = t.m_Next.Ticks;
                                t.lwCheck = now.Ticks;
                                t.lwTry = System.Diagnostics.Stopwatch.GetTimestamp();
                                lock (m_Queue)
                                {
                                    t.lwIn = System.Diagnostics.Stopwatch.GetTimestamp();
                                    m_Queue.Enqueue(t);
                                }""")
    return one(code, "                    t.OnTick();", """                    int slot = LWCount++;
                    if (slot < LWDispatch.GetLength(0))
                    {
                        LWDispatch[slot, 0] = t.lwDue;
                        LWDispatch[slot, 1] = t.lwCheck;
                        LWDispatch[slot, 2] = t.lwTry;
                        LWDispatch[slot, 3] = t.lwIn;
                        LWDispatch[slot, 4] = m_QueueCountAtSlice;
                        LWDispatch[slot, 5] = m_Queue.Count;
                        LWDispatch[slot, 6] = DateTime.Now.Ticks;
                        LWDispatch[slot, 7] = System.Diagnostics.Stopwatch.GetTimestamp();
                    }
                    t.OnTick();
                    if (slot < LWDispatch.GetLength(0))
                        LWDispatch[slot, 8] = System.Diagnostics.Stopwatch.GetTimestamp();""")


def measure(source):
    original = dispatch(source)
    check(sha256(original.encode()).hexdigest() == BEFORE_TIMER, "Changed dispatch measurement")
    fragment = Path(__file__).with_name("GateTimers.cs.txt").read_text("utf8").rstrip()
    code = one(original, "            public TimerThread() { }", fragment)
    code = one(code, "        public static int LWCount;", """        public static int LWCount;
        private static int lwOrderErrors;
        private int lwOrder;""")
    code = one(code, "                    ProcessChangeQueue();", """                    lock (lwCensus)
                        ProcessChangeQueue();""")
    code = one(code, """                                t.m_Queued = true;

                                t.lwDue = t.m_Next.Ticks;
                                t.lwCheck = now.Ticks;
                                t.lwTry = System.Diagnostics.Stopwatch.GetTimestamp();""", """                                lock (lwCensus)
                                {
                                    t.m_Queued = true;
                                    t.lwDue = t.m_Next.Ticks;
                                    t.lwCheck = now.Ticks;
                                    t.lwOrder = ++lwEligible;
                                    lwWaiting = t;
                                    t.lwTry = System.Diagnostics.Stopwatch.GetTimestamp();
                                }""")
    code = one(code, "                                    m_Queue.Enqueue(t);", """                                    m_Queue.Enqueue(t);
                                    lwWaiting = null;""")
    return one(code, "                    int slot = LWCount++;", """                    int slot = LWCount++;
                    if (t.lwOrder != slot + 1)
                        ++lwOrderErrors;""")


def core(lab, meta):
    path = lab.safe(lab.stage / "Data/System/Source/Timer.cs")
    start = lab.sha(path)
    lab.atomic(path, measure(path.read_text("utf-8-sig")).encode("utf-8"))
    meta["nativeGate"] = dict(timer=[start, lab.sha(path)], code=lab.sha(Path(__file__)),
                              scope="sterile", command=COMMAND, children=["invalid", "accept"])


def session(code):
    code = one(code, "            ++loops;", "            ++loops;\n            NativeReservation.Loop();")
    code = one(code, "                if (ended)", """                NativeReservation.Shutdown(saves, ended);
                if (ended)""")
    code = one(code, "            Clock.Start();", """            NativeReservation.Attach(Boot, Clock, limit);
            Clock.Start();""")
    code = one(code, "            long sampling = Stopwatch.GetTimestamp();", """            if (kind != "saved")
                NativeReservation.Begin();
            long sampling = Stopwatch.GetTimestamp();""")
    code = one(code, "            long duration = Stopwatch.GetTimestamp() - sampling;",
               """            long duration = Stopwatch.GetTimestamp() - sampling;
            SampleAt = Clock.ElapsedMilliseconds;""")
    code = one(code, "kind, Clock.ElapsedMilliseconds, Core.ProcessorCount", "kind, SampleAt, Core.ProcessorCount")
    code = one(code, "            batches = 0;", """            batches = 0;
            if (NativeReservation.Active && (kind == "started" || kind == "pulse") &&
                !NativeReservation.Hold(Publication, SampleAt, false, saves))
                Refuse();""")
    code = one(code, "        private static void Write(string name)", """        private static long SampleAt;

        private static void Refuse()
        {
            NativeReservation.Rejected = true;
            Settings("end");
            Core.Kill(false);
            throw new InvalidOperationException("Stopped before release");
        }

        private static void Write(string name)""")
    code = one(code, """            Stopwatch elapsed = Stopwatch.StartNew();
            World.Save(false, false);""", """            Stopwatch elapsed = new Stopwatch();
            if (NativeReservation.Active && (name != "save" ||
                !NativeReservation.Hold(Publication, SampleAt, true, saves) || !NativeReservation.EnterWrite()))
            {
                Refuse();
                return;
            }
            elapsed.Start();
            World.Save(false, false);""")
    check(code.count("World.Save(") == 1, "Native write path changed")
    return code


def town(code):
    return one(code, """            if (!admission)
                PreparedWalks();""", """            if (Environment.GetEnvironmentVariable("LW_INDEX") == "3")
                ActorRoutine.Planning += Idle;
            else if (!admission)
                PreparedWalks();""")


def claims(code):
    call = "                LW.Town.CaptureOwner(pair.Key);"
    return one(code, call, call + "\n                LW.NativeReservation.Deadline(l.Until.Ticks);")


def install(lab, meta, env):
    passive(lab, meta, env)
    native = meta["nativeGate"]
    meta.pop("reservationStudy")
    for name in ("ReservationExchange", "NativeReservation"):
        lab.install(meta, name)
    for name, change in (("LWSession", session), ("LWTown", town), ("Custom/Shardfolk/StandingSpots", claims)):
        path = lab.safe(lab.stage / lab.SCRIPT / (name+".cs"))
        before = lab.sha(path)
        lab.atomic(path, change(path.read_text("utf-8-sig")).encode("utf-8"))
        native[name] = [before, lab.sha(path)]
        if name.startswith("LW"):
            meta["probes"][name[2:]] = native[name][1]
    native["reader"] = {n: lab.sha(lab.here / (n+".py")) for n in (
        "reservation_exchange", "reservation_fixture", "reservation_handoff", "reservation_watch", "check_walks")}
    prior = lab.root/"docs/living-world/evidence/reservation-exchange.json.gz"
    hashes = json.loads(gzip.decompress(prior.read_bytes()))["files"]
    check(meta["probes"]["ReservationExchange"] == hashes["ReservationExchange.cs.txt"] and
          all(native["reader"][n] == hashes[n+".py"] for n in
              ("reservation_exchange", "reservation_handoff", "reservation_watch", "check_walks")), "Changed exchange")
    scripts = lab.stage/lab.SCRIPT
    sources = {name: (lab.stage/"Data/System/Source" if name == "Timer.cs" else
                      scripts if name.startswith("LW") else scripts/"Custom/Shardfolk")/name for name in PINS}
    native["pins"] = {name: lab.sha(lab.safe(path)) for name, path in sources.items()}
    check(native["pins"] == PINS, "Unexpected native gate sources")


def compiler_check(lab, meta, env):
    # lw297 failed to resolve System.IO.Pipes before any world opened.
    # Keep its exact core sources and script set. Only the disposable compiler list changes.
    from reservation_exchange import COMPILER
    source = lab.root/"docs/living-world/evidence/lw297.json.gz"
    raw = gzip.decompress(source.read_bytes())
    check(sha256(raw).hexdigest() == "d385eefb8f1c0a6fd4a6b7be6c82fc8fb2519917947f3b9eb4da14c55ce30d2e",
          "Unexpected compiler evidence")
    prior = json.loads(raw)
    check(meta["source"] == SOURCE and prior["coreInputs"]["Timer.cs"] == BEFORE_TIMER and
          (prior["coreInputs"] | {"Timer.cs": PINS["Timer.cs"]}) == meta["coreInputs"] and
          prior["nativeGate"]["pins"] == (PINS | {"Timer.cs": BEFORE_TIMER}) and
          prior["registryProof"]["inputs"] == meta["registryProof"]["inputs"], "Candidate input drift")
    cfg = lab.safe(lab.stage/"Data/System/CFG/Assemblies.cfg")
    original = cfg.read_bytes()
    names = original.decode("utf-8-sig").splitlines()
    check(names == (lab.root/"Data/System/CFG/Assemblies.cfg").read_text("utf-8-sig").splitlines()
          and len(names) == 9 and "System.Core.dll" not in names, "Unexpected script references")
    lab.atomic(cfg, original + b"\nSystem.Core.dll\n")
    files = sorted((lab.stage/lab.SCRIPT).rglob("*.cs"))
    check(len(files) == 6766 and cfg.read_text("utf-8-sig").splitlines() == names+["System.Core.dll"],
          "Unexpected native script surface")
    rsp = lab.safe(lab.stage/"gate.rsp")
    args = ["/nologo", "/target:library", "/define:Framework_2_0", "/out:gate-check.bin"]
    args += ["/reference:"+name for name in names+["System.Core.dll", "ConficturaServer.exe"]]
    args += ['"'+str(lab.safe(p).relative_to(lab.stage))+'"' for p in files]
    lab.atomic(rsp, ("\n".join(args)+"\n").encode("utf-8-sig"))
    check_info = meta["nativeGate"]["compile"] = dict(original=sha256(original).hexdigest(),
        staged=lab.sha(cfg), compiler=lab.sha(COMPILER), input=lab.sha(rsp), scripts=len(files))
    lab.command([str(COMPILER), "/noconfig", "@gate.rsp"], "gate-check.log", env)
    check_info["output"] = lab.sha(lab.safe(lab.stage/"gate-check.bin"))
    print("Compiled all staged scripts before startup", len(files), flush=True)


def valid_verdict(ordinal, result):
    # An intermediate WATCH continues the same Decision. It never authorizes a write.
    return ((ordinal == 0 and result == "OPEN") or
            (1 <= ordinal <= 6 and result in ("CLEAR", "WATCH")) or
            (ordinal == 7 and result == "CLOSED"))


def reason(error):
    if isinstance(error, RuntimeError) and re.fullmatch(r"[a-zA-Z -]{1,80}", str(error)):
        return str(error)
    return type(error).__name__


class NativeReader(Publications):
    """Drain the inherited pipes independently of the host's existing socket and memory checks."""
    def __init__(self, event, env, write):
        super().__init__(event, env)
        self.index = event["index"]
        self.owner = self.index in (1, 2)
        self.invalid = self.index == 1
        check(self.index in range(4) and write == (self.index != 3), "Unregistered write boundary")
        self.audit["active"] = self.owner
        env["LW_OWNER"] = str(int(self.owner))
        self.completed = None
        self.error = None
        self.worker = None
        self.event["requestedSave"] = write
        self.frames = self.event["decisions"] = []

    def kinds(self):
        return ["started"] + ["pulse"]*(6 if self.owner else 1) + ["end"] + (
            ["saved"] if self.index in (0, 2) else [])

    def spawn(self, command, **args):
        rx, outbound = os.pipe()
        inbound, tx = os.pipe()
        handles = [msvcrt.get_osfhandle(fd) for fd in (inbound, outbound)]
        self.reader, self.writer = os.fdopen(rx, "rb"), os.fdopen(tx, "wb", 0)
        try:
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            args["env"] = dict(args["env"], LW_IN=str(handles[0]), LW_OUT=str(handles[1]))
            info = subprocess.STARTUPINFO(lpAttributeList={"handle_list": handles})
            return subprocess.Popen(command, close_fds=True, startupinfo=info, **args)
        except Exception:
            self.reader.close()
            self.writer.close()
            raise
        finally:
            for fd in (outbound, inbound):
                os.close(fd)

    def start(self, lab, folder, meta):
        self.worker = threading.Thread(target=self.consume, args=(lab, folder, meta), daemon=True)
        self.worker.start()

    def status(self):
        check(self.writer.write(b"?\n") == 2, "Lost request")
        reply = self.reader.readline(160).decode("ascii")
        check(reply.endswith("\n"), "Lost status")
        key, n, ms, utc, digest = reply[:-1].split("\t")
        current = key, int(n), int(ms), int(utc), digest
        self.frames[-1]["polls"].append(current)
        return current

    def consume(self, lab, folder, meta):
        try:
            for ordinal in range(8):
                observation = dict(polls=[])
                parts = receive(self.reader, observation)
                started = time.perf_counter_ns()
                if ordinal == 0:
                    decision = Decision(self.key, self.status, 0)
                self.frames.append(observation)
                old = self.last
                # Includes the unaltered lab.pressure and independent count, identity and activity checks.
                rows = super().sample(lab, folder, meta)
                check(observation["boot"] == self.key and observation["ordinal"] == ordinal and
                      len(rows) == ordinal+1 and all(body[len(prior):] == chunk for body, prior, chunk in
                      zip(self.last, old, parts, strict=True)), "Published bytes differ from disk")
                result = decision.poll(parts)
                observation.update(outcome=result, failed=decision.failed, reply=decision.reply)
                check(valid_verdict(ordinal, result) and not decision.alarms and
                      decision.digest == observation["digest"], "Native decision refused")
                reply = decision.reply
                if ordinal == 7 and self.invalid:
                    # The only experimental difference. Same native save request and real approved terminal cut.
                    reply = (*reply[:3], "CLEAR", reply[4])
                message = ("\t".join(map(str, reply))+"\n").encode("ascii")
                check(self.writer.write(message) == len(message), "Lost response")
                observation.update(sent=reply, elapsedNs=time.perf_counter_ns()-started)
                self.completed = rows, time.monotonic_ns()
        except Exception as failure:
            self.audit["firstRefusal"] = [ordinal, reason(failure)]
            self.error = failure
            try:
                self.writer.write(b"STOP\n")
            except OSError:
                pass

    def sample(self, lab, folder, meta, final=False):
        if not self.owner:
            return super().sample(lab, folder, meta, final)
        if final:
            try:
                rows = super().sample(lab, folder, meta, True)
            except Exception as failure:
                if self.error is None:
                    raise
                self.audit["finalFailure"] = reason(failure)
                raise self.error from failure
            if self.error is not None:
                raise self.error
            return rows
        if self.error is not None:
            raise self.error
        current = self.completed
        if current is None:
            return []
        check(time.monotonic_ns()-current[1] < 2*PULSE*1000000, "Stale producer")
        return current[0]

    def collect(self, folder):
        if self.worker:
            self.worker.join(3)
            check(not self.worker.is_alive(), "Unclosed reader")
        self.writer.close()
        self.reader.close()
        for name in ("native", "dispatch"):
            file = folder/(name+".tsv")
            if file.is_file():
                lines = file.read_text("utf-8-sig").splitlines()
                check(0 < len(lines) <= 1024 and all(re.fullmatch(
                    r"(?:hold|close|\d+)(?:\t(?:[0-9]+|OPEN|CLEAR|WATCH|CLOSED|age|latched|mismatch|refused|expired|timeout|"
                    r"True|False)){1,14}", line) for line in lines), "Unexpected dispatch evidence")
                self.event[name] = lines

    def confirm(self, folder):
        if self.error is not None:
            raise self.error
        check(len(self.frames) == 8 and len(self.event.get("native", [])) == 9 and
              self.event.get("dispatch") and not self.event.get("forced"), "Incomplete gate evidence")
        invalid = self.invalid
        rows = self.event["native"]
        check(rows[7].split("\t")[-3] == ("mismatch" if invalid else "CLOSED") and
              rows[8].split("\t")[-3:-1] == [str(invalid), str(not invalid)], "Different terminal decision")
        check((folder/"rejected").is_file() == invalid and (folder/"done").is_file() != invalid,
              "Incorrect shutdown marker")
        if invalid:
            check(not self.event["strategies"] and not self.event["cuts"] and
                  not any((folder/name).exists() for name in ("save.tsv", "writer.tsv", "second.tsv"))
                  and not any(r["saves"] for r in self.event["rows"]), "Rejected child wrote")
            self.event.update(save=False, refused=True)


def collect_cut(event, folder):
    file = folder / "pending.tsv"
    if file.is_file():
        rows = file.read_text("utf-8-sig").splitlines()
        check(2 <= len(rows) <= 1025 and all(re.fullmatch(
            r"(?:cut|queued|waiting|due|cpu)(?:\t[0-9]{1,19}){1,7}", line) for line in rows),
            "Unexpected shutdown timer record")
        event["timerCut"] = rows


def image(lab):
    # Include the native originals, all sidecar files, HEAD and PREVIOUS, even outside the manifest.
    files = {p.relative_to(lab.stage).as_posix(): lab.sha(lab.safe(p)) for name in ("Saves", "ShardfolkState")
             for p in (lab.stage/name).rglob("*") if p.is_file()}
    check(21 <= len(files) <= 96 and "ShardfolkState/HEAD" in files, "Unexpected sterile generation")
    return dict(files=files, digest=sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())


def compare(lab, args, meta, env, used):
    from check_native_gate import held, custody
    first = meta["boots"][0]
    parent = first["pair"]
    check(parent["sequence"] == 1 and parent == lab.verify_pair(), "Unverified sterile parent")
    snapshots = meta["nativeGate"]["evidence"] = [image(lab)]
    for i in (1, 2, 3):
        lab.continuation_room(used)
        baseline = parent if i < 3 else meta["boots"][2]["pair"]
        check(lab.verify_pair() == baseline and image(lab) == snapshots[-1], "Parent changed before opening")
        try:
            lab.launch(meta, args, env, i, i < 3)
        except Exception:
            if len(meta["boots"]) > i and meta["boots"][i].get("exit") is not None:
                try:
                    meta["nativeGate"]["interrupted"] = image(lab)
                except Exception as exc:
                    meta["nativeGate"]["imageFailure"] = type(exc).__name__
            raise
        event = meta["boots"][i]
        snapshots.append(image(lab))
        if i == 1:
            check(lab.verify_pair() == parent and snapshots[-1] == snapshots[0], "Refusal changed parent")
        elif i == 2:
            event["previous"] = lab.verify_pair(previous=True)
            check(event["previous"] == parent and event["pair"]["sequence"] == 2 and
                  lab.verify_pair() == event["pair"], "Wrong publication")
        else:
            check(lab.verify_pair() == baseline and lab.verify_pair(previous=True) == parent and
                  snapshots[2] == snapshots[3], "Cold check changed generation")
        if i < 3:
            held(event)
        expected = first if i < 3 else meta["boots"][2]
        check(custody(event, "opening") == custody(expected, "end"), "Cold custody changed")
