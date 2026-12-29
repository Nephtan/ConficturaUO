"""Dedicated pause-only observer supervisor. No default or repeat admission."""
import ctypes as c
import hashlib
import hmac
import json
import mmap
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import traceback

import connection_lifetime as h6
import lab
import observer_files as files
import observer_policy as policy
from observer_records import Census, Fault, Inbox, Journal, Pilot, Stream, encode, fingerprint, need, types
import observer_win as win
from observer_win import clock
import viewer

HOME, STAGE = files.SLOT, files.STAGE
TRACE = HOME / "telemetry"
STATUS = HOME / "status.json"
SUMMARY = HOME / "result.json"
SCRIPT = Path(__file__).resolve()
# The parent supplies the per-review seal explicitly. No script can turn the pilot into open-ended use.
LIMIT = 1800000
FLAGS = subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000008  # detached, no console, no job breakaway


def safe_cause(exc):
    if isinstance(exc, Fault):
        return exc.code
    # Preserve site and error class but never arguments, paths, usernames or packet data.
    site = traceback.extract_tb(exc.__traceback__)[-1]
    return type(exc).__name__+"-"+Path(site.filename).stem+"-"+str(site.lineno)+"-"+str(getattr(exc, "winerror", 0))


def child(args, request):
    proc = subprocess.Popen([sys.executable, "-B", str(SCRIPT), *args], cwd=lab.root, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=FLAGS)
    proc.stdin.write(encode(request))
    proc.stdin.close()
    return proc


def channel(tag):
    return mmap.mmap(-1, 4096, tagname="Local\\LivingWorld-"+tag)


def get(link, n):
    return c.c_int64.from_buffer(link, 8*n).value


def put(link, n, value):
    c.c_int64.from_buffer(link, 8*n).value = value


def guardian(request):
    """No job handle. Can end only this supervisor through its original process handle."""
    parent = win.Owner(*request["owner"], terminate=True)
    try:
        with channel(request["tag"]) as link:
            need(get(link, 5) == request["challenge"] and filename_ok(parent), "watchdog-peer")
            while parent.poll() is None:
                now = clock()
                if get(link, 3):
                    put(link, 4, now)
                    return
                previous, limit = get(link, 0), get(link, 2)
                if limit not in (1000, 3000, 20000) or now - previous >= limit:
                    parent.terminate_guarded()
                    files.publish(HOME / "guardian.json", dict(reason="supervisor-timeout", stamp=now,
                                                             partner=request["owner"]))
                    return
                put(link, 1, now)
                time.sleep(.035)
    finally:
        parent.close()


def filename_ok(parent):
    return win.filename(parent._handle).resolve() == Path(sys.executable).resolve()


class Watchdog:
    def __init__(self, tag):
        self.link = channel(tag)
        self.proc = None
        try:
            need(all(get(self.link, i) == 0 for i in range(6)), "stale-watchdog")
            challenge = secrets.randbits(60)+1
            put(self.link, 5, challenge)
            start = clock()
            put(self.link, 2, 20000)
            put(self.link, 0, start)
            self.proc = child(["_watch"], dict(tag=tag, owner=win.self_id(), challenge=challenge))
            while not get(self.link, 1):
                need(self.proc.poll() is None and clock()-start < 20000, "watchdog-unavailable")
                time.sleep(.02)
            self.key = (self.proc.pid, win.birth(int(self.proc._handle)))
            self.tick(3000)
        except BaseException:
            self.close()
            raise

    def tick(self, limit):
        now = clock()
        need(self.proc.poll() is None and self.key == (self.proc.pid, win.birth(int(self.proc._handle))) and
             now - get(self.link, 1) < limit, "watchdog")
        put(self.link, 0, now)
        put(self.link, 2, limit)

    def close(self):
        put(self.link, 3, clock())
        try:
            if self.proc:
                need(self.proc.wait(timeout=2) == 0 and get(self.link, 4) >= get(self.link, 3), "watchdog-close")
        finally:
            self.link.close()


class Readings:
    def __init__(self, server):
        self.view = h6.Observer(server, dict(birth=server.birth))
        self.total_cost = 0
        self.count = 0

    def __call__(self, ordinal):
        start = clock()
        self.view.cut(ordinal)
        need("unavailable" not in self.view.info and self.view.snapshots, "snapshot-unavailable")
        sample = self.view.snapshots.pop()
        groups, workers = types(sample, self.view.proc.birth)
        self.view.slots.clear()
        at = sample["capture"]*1000//win.frequency.value
        self.total_cost += clock()-start
        self.count += 1
        return sample["before"], at, sample["after"], groups, workers


def sign(data, receipt):
    return hmac.new(bytes.fromhex(receipt), encode(data), "sha256").hexdigest()


def send_ready(request, detail):
    files.publish(HOME/"ready.json", dict(body=detail, mac=sign(detail, request["key"])))


def verify_ready(request, value):
    body = value["body"]
    need(hmac.compare_digest(sign(body, request["key"]), value["mac"]) and body["tag"] == request["tag"]
         and body["review"] == request["review"] and body["launcher"] == request["launcher"]
         and body["supervisor"] == request["supervisor"], "readiness")
    return body


def watchdog_limits(previous, now, client, closing=False):
    need(previous is None or 0 <= now-previous < (1000 if client else 3000), "audit-gap")
    return 1000 if client else 3000


def closure(model, details, result, elapsed, facts, forced):
    evidence = None
    if result == "owner-close" and details and details.pilot.disconnect and details.zero:
        evidence = policy.ManualExit(bool(details.pilot.login), not forced,
                                     details.pilot.disconnect-details.first_exit, details.zero-details.first_exit)
    return model.finish(result, elapsed, facts, evidence)


class Supervision:
    def __init__(self, request, meta, other, baseline, launcher):
        self.request, self.meta, self.launcher = request, meta, launcher
        self.tag = request["tag"]
        self.owner = win.self_id()
        self.other, self.baseline = other, baseline
        self.job = self.watch = self.storage = self.inbox = self.book = self.start = None
        self.client = self.server = self.stream = self.probe = self.model = None
        self.client_start = self.ready = self.parent_end = self.continued = self.visible = None
        self.server_exit = self.client_exit = self.failure_at = self.status = self.last_audit = None
        self.first = None
        self.result = {}
        self.maps = viewer.Client(lab, {})
        self.errors = []
        self.reason = None
        self.forced = False
        self.last_hot = self.audit_max = self.audit_count = self.max_cost = 0
        self.closed = {}
        self.first_sample = False
        self.proven_gui = False
        self.last_gui = self.active_ms = self.last_volume = 0
        self.began = clock()
        self.deadlines = {}
        self.readings = {}
        self.deductions = []
        self.cpu = time.process_time_ns()

    def alive(self):
        return dict(tag=self.tag, review=self.request["review"], launcher=self.request["launcher"],
                    supervisor=list(self.owner), watchdog=list(self.watch.key),
                    server=list(self.server.key), client=list(self.client.key),
                    roles=self.stream.roles, login=self.stream.pilot.login, at=clock())

    def admission(self):
        self.book = Journal(TRACE, self.tag)
        assets = self.maps.hold()
        need(len(self.maps.resources) == self.meta["engine"]["count"], "asset-census")
        self.storage = files.Volumes(self.other, self.baseline)
        self.environment, self.local = files.credentials(self.tag, self.meta["hostProfile"]["mask"], assets)
        need(files.endpoint_free() and self.launcher.poll() is None and
             files.source() == self.meta["drivers"] and not c.windll.shell32.IsUserAnAdmin(), "preflight")
        self.last_hot = self.storage.sample()
        self.job = win.Job()
        self.watch = Watchdog(self.tag)
        self.start = clock()
        self.server = self.job.start("server", [STAGE/"ConficturaServer.exe", "-service", "-nocache"],
                                     STAGE, self.environment, self.meta["hostProfile"]["mask"])
        self.environment.clear()
        self.probe = Readings(self.server)
        self.inbox = Inbox(STAGE/"_lw/bus", self.tag, self.server.key)
        self.stream = Stream(self.book, Pilot(self.book, self.probe), self.server.key)
        self.model = self.stream.model
        self.last_audit = self.start

    def launch_client(self):
        def identify(client):
            with files.valid(STAGE/"_lw/peer").open("x", encoding="ascii") as out:
                out.write("%d %d" % client.key)
        need(self.stream.started and self.server.poll() is None and not self.client and
             self.stream.model.ordinal > 0 and self.launcher.poll() is None, "client-admission")
        self.last_hot = self.storage.sample()
        self.job.audit()
        bound, _, sockets = win.endpoint(self.server, None, lab.port, True, False, False)
        need(bound == sockets == 1, "pre-client-endpoint")
        self.client_start = clock()
        self.client = self.job.start("client", files.private_client(), files.CLIENT, self.local, before=identify)
        self.local.clear()

    def handoff(self, linked):
        state = self.stream
        if not self.client or state.first_exit:
            return
        now = clock()
        if not self.ready:
            need(self.launcher.poll() is None, "launcher-left-early")
            need(now-self.client_start < 120000, "login-deadline")
        if state.pilot.login and linked and now-self.last_gui >= 500:
            self.last_gui = now
            self.proven_gui = win.visible(self.client)
            if self.proven_gui:
                self.visible = now
            if self.ready:
                need(self.proven_gui, "client-window")
        if state.pilot.login and linked and self.proven_gui and not self.ready:
            self.ready = now
            send_ready(self.request, self.alive())
        if self.ready and self.parent_end is None:
            exit_code = self.launcher.poll()
            if exit_code is not None:
                need(exit_code == 0, "launcher-failed")
                self.parent_end = now
            else:
                need(now-self.ready < 20000, "launcher-stalled")
        if (self.parent_end and not self.continued and state.last-self.parent_end > 300000 and
                now-self.visible < 1000 and self.visible-self.parent_end > 300000 and linked):
            self.continued = [self.parent_end, state.last, self.visible, self.audit_count, state.model.ordinal]

    def report(self):
        state = self.stream
        if not self.status or clock()-self.status >= 5000 or state.first_exit:
            now = self.status = clock()
            files.publish(STATUS, dict(state="stopping" if state.first_exit else "observing" if self.ready else "setup",
                session=self.tag, health=state.model.ordinal, ms=now, age=now-state.pilot.login if state.pilot.login else 0,
                launchReturned=self.parent_end, afterFive=self.continued, visible=self.visible,
                handles=state.model.counts.prev, warnings=state.model.counts.crossings, roles=state.roles,
                fullCollections=len(state.pilot.cuts), retiredRefs=state.pilot.retired,
                firstSignal=state.first_exit, closed=state.zero, minuteWrites=self.book.next["minutes"],
                floors=list(state.model.counts.floors), raw=state.model.counts.crossings,
                lateComparison=state.pilot.eligible(state.opening) if state.pilot.disconnect else None,
                pendingCollection=state.pilot.pending, auditGap=self.audit_max, mutable=self.storage.high))

    def monitor(self):
        while True:
            before = clock()
            both = self.client is not None
            limit = watchdog_limits(self.last_audit, before, both)
            self.watch.tick(limit)
            self.audit_max = max(self.audit_max, before-self.last_audit)
            self.last_audit = before
            self.audit_count += 1
            state = self.stream
            self.job.audit(not state.started)
            bound, linked, sockets = win.endpoint(self.server, self.client, lab.port, False, False, True)
            self.last_hot = self.storage.sample()
            alarm = STAGE/"_lw/fault"
            if alarm.is_file():
                # Drain only already-published rows. No extra poll or shutdown census on alarm.
                code = alarm.read_text("ascii")[:180].split()
                self.errors.append(code[-1] if code and code[-1].replace("-", "").replace(",", "").isalpha()
                                   else "native-failure")
            flags = dict(inputs=not self.storage.changed, containment=True, loopback=True,
                         no_write=True, no_restart=True, host_reserve=True, supervisor=True)
            extra = [self.audit_count, self.audit_max, self.last_hot, self.max_cost, bound, linked, sockets,
                     (time.process_time_ns()-self.cpu)//1000000]
            for kind, when, fields in self.inbox.poll(clock):
                state.feed(kind, when, fields, flags, clock, extra)
            if self.errors:
                raise Fault("native-stop", True)
            now = clock()
            if state.first_exit:
                self.first = state.first_exit
                self.reason = state.reason
                need(now-self.first < 20000, "teardown-bound", True)
                if state.reason == "validation-limit":
                    raise Fault("validation-limit")
            if self.model.silence(now-(state.last or self.start)):
                raise Fault("heartbeat")
            if state.pilot.login and not self.first and now-state.pilot.login >= LIMIT:
                self.reason = "validation-limit"
                raise Fault("validation-limit")
            if state.started and not state.first_exit:
                need(bound == 1, "listener-lost")
                if state.pilot.login:
                    need(linked == 1, "connection-lost")
                    need(now-state.pilot.login < LIMIT, "validation-limit")
            server_end = self.server.poll()
            client_end = self.client.poll() if self.client else None
            if server_end is not None and self.server_exit is None:
                need(state.settled and server_end == 0xffffffff, "unexpected-server-exit", True)
                self.server_exit = [now, server_end]
            if client_end is not None and self.client_exit is None:
                need(state.first_exit and client_end == 0, "unexpected-client-exit", True)
                self.client_exit = [now, client_end]
            if state.started and not self.client:
                self.launch_client()
            self.handoff(linked)
            self.report()
            done = self.server_exit and self.client_exit
            if done:
                need(state.settled and self.inbox.next == int((STAGE/"_lw/sealed").read_text().split()[1])
                     and (STAGE/"_lw/sealed").read_text() == self.tag+" "+str(self.inbox.next),
                     "unsealed-stream")
                return
            cost = clock()-before
            self.max_cost = max(cost, self.max_cost)
            self.active_ms += cost
            need(cost < limit, "monitor-time")
            time.sleep(.12)

    def error(self, exc, fallback):
        self.errors.append(safe_cause(exc))
        if self.first is None:
            self.first = clock()
        if self.reason is None:
            self.reason = fallback
        if self.model and self.model.stop is None:
            failed = isinstance(exc, Fault) and exc.verified
            self.model.stop = policy.decide(self.errors if failed else [], [] if failed else self.errors)

    def retire(self):
        if not self.first:
            self.first = clock()
        try:
            if self.job:
                if self.errors or not (self.server_exit and self.client_exit):
                    self.forced = True
                    self.job.halt()
                for _ in range(100):
                    if not self.job.members() and all(x.poll() is not None for x in self.job.children.values()):
                        self.closed["owned_processes_gone"] = True
                        break
                    time.sleep(.01)
                need(self.closed.get("owned_processes_gone"), "job-not-empty")
                self.closed["port_free"] = files.endpoint_free()
                need(self.closed["port_free"], "port-in-use")
            else:
                self.closed.update(owned_processes_gone=True, port_free=files.endpoint_free())
        except BaseException as exc:
            self.error(exc, "child-fault")
        finally:
            if self.job:
                self.job.close()
        if self.watch:
            self.watch.tick(20000)
        if self.inbox:
            self.inbox.close()
        if self.storage:
            try:
                self.storage.sample()
            except BaseException as exc:
                self.error(exc, "supervisor-fault")
            finally:
                self.storage.close()
        if getattr(self, "environment", None):
            self.environment.clear()
        if files.CONFIG.exists():
            files.valid(files.CONFIG).unlink()
        for handle in self.maps.resources:
            win.check(win.close_handle(handle))
        self.maps.resources.clear()
        self.closed["secrets_removed"] = not files.CONFIG.exists()
        endpoint = self.closed.get("owned_processes_gone") and self.closed.get("port_free")
        if endpoint:
            files.remove_private()
            self.closed["stage_removed"] = not STAGE.exists()

    def finalize(self):
        state = self.stream
        native = bool(state and state.settled and state.census.finished and not self.forced)
        summary = state.terminal() if state else {}
        self.closed.update(stop_admissions=native, paused=native, isolated=native, no_write=native,
                           no_restart=native, operations_retired=native)
        self.book.verify()
        # Record feasibility first. No sealed result exists until the terminal slot and the
        # separate receipt digest have both been written and verified after retirement.
        self.closed["summary_sealed"] = True
        if not self.model:
            self.model = policy.Observer(None)
        elapsed = clock()-self.first
        decision = closure(self.model, state, self.reason, elapsed, self.closed, self.forced)
        sample_pass = bool(state and state.pilot.eligible(state.opening))
        valid = bool(decision.state == policy.State.NORMAL and not self.errors and self.continued and
                     self.reason == "owner-close" and sample_pass and self.book.next["health"] > 120 and
                     self.book.next["minutes"] and self.closed.get("stage_removed"))
        summary.update(review=self.request["review"], build=self.meta["source"], launched=self.start,
                       childStart=self.client_start, launcher=self.request["launcher"], supervisor=list(self.owner),
                       launchReturned=self.parent_end, afterFive=self.continued, ready=self.ready,
                       server=list(self.server.key) if self.server else None, client=list(self.client.key) if self.client else None,
                       lastWindow=self.visible, serverExit=self.server_exit, clientExit=self.client_exit,
                       typedMs=self.probe.total_cost if self.probe else None, typedEligible=sample_pass,
                       maxMutable=self.storage.high if self.storage else None,
                       minReserves=self.storage.low if self.storage else None,
                       audits=self.audit_count, longestAuditGap=self.audit_max, longestPoll=self.max_cost,
                       supervisorCPUms=(time.process_time_ns()-self.cpu)//1000000, pollMs=self.active_ms,
                       reason=self.reason, errors=self.errors, forced=self.forced, cleanup=self.closed,
                       elapsed=elapsed, decision=decision.state.value, issues=list(decision.why), qualified=valid)
        sealed = self.book.seal(summary)
        done = clock()-self.first
        if done > 20000:
            valid = False
        need(fingerprint(TRACE) == sealed["digest"], "seal-verification")
        self.result = dict(**sealed, reason=self.reason, outcome=decision.state.value, qualified=valid,
                           typedEligible=sample_pass, elapsedToSeal=done, errors=self.errors,
                           pendingReview=True, sealedAt=clock())
        files.publish(SUMMARY, self.result)
        need(json.loads(SUMMARY.read_bytes()) == self.result, "seal-publication")
        return valid

    def supervise(self):
        try:
            self.admission()
            self.monitor()
        except BaseException as exc:
            self.error(exc, "safety-stop" if isinstance(exc, Fault) else "supervisor-fault")
        finally:
            try:
                self.retire()
            except BaseException as exc:
                self.error(exc, "supervisor-fault")
            if self.watch:
                try:
                    self.watch.close()
                except BaseException as exc:
                    self.error(exc, "supervisor-fault")
        return self.finalize()


def supervise(request):
    launcher = win.Owner(*request["launcher"])
    try:
        need(filename_ok(launcher) and launcher.poll() is None and len(request["key"]) == 64 and
             len(request["tag"]) == 32, "launcher")
        with files.exclusive() as other:
            meta, baseline = files.check_manifest(request["review"])
            need(launcher.poll() is None, "launch-canceled")
            HOME.mkdir()
            # Durable one-shot registration before any process can be admitted.
            with (HOME/"assigned.json").open("xb") as out:
                out.write(encode(dict(review=request["review"], session=request["tag"], at=clock(),
                                      source=meta["source"], operator="manual", supervisor=win.self_id())))
            try:
                return Supervision(request, meta, other, baseline, launcher).supervise()
            except BaseException as exc:
                files.publish(HOME/"incomplete.json", dict(state="unknown", failure=safe_cause(exc),
                                                          quarantine=STAGE.exists(), at=clock()))
                return False
    finally:
        launcher.close()


def launch(review):
    need(len(review) == 64 and review == fingerprint(files.valid(files.REVIEW)) and not HOME.exists()
         and not c.windll.shell32.IsUserAnAdmin(), "launch-seal")
    request = dict(review=review, tag=secrets.token_hex(16), key=secrets.token_hex(32), launcher=list(win.self_id()))
    worker = child(["_own"], request)
    request["supervisor"] = [worker.pid, win.birth(int(worker._handle))]
    ready = HOME/"ready.json"
    while worker.poll() is None:
        if ready.is_file():
            data = verify_ready(request, json.loads(ready.read_bytes()))
            need(0 <= clock()-data["at"] < 20000 and worker.poll() is None and
                 win.birth(int(worker._handle)) == data["supervisor"][1], "stale-handoff")
            print("Local ClassicUO is ready.", data["roles"], "Home [Go 3010 1010 5. Type [BotList to visit.")
            print("When finished type [ObserveClose and immediately exit ClassicUO. No save or reconnect.", flush=True)
            return
        time.sleep(.12)
    raise Fault("observer-closed-before-handoff")


def main(args):
    need(__debug__ and not sys.flags.optimize and sys.dont_write_bytecode and sys.maxsize == 2**63-1 and
         SCRIPT.parent == lab.here and lab.root == SCRIPT.parents[2], "launch-location")
    if args == ["prepare"]:
        files.prepare()
    elif len(args) == 2 and args[0] == "pilot":
        launch(args[1])
    elif args in (["_watch"], ["_own"]):
        request = json.loads(sys.stdin.buffer.read(2048))
        if args == ["_watch"]:
            guardian(request)
        else:
            return 0 if supervise(request) else 1
    elif args == ["status"]:
        for name in ("assigned", "status", "guardian", "incomplete", "result"):
            path = files.valid(HOME/(name+".json"))
            if path.is_file():
                print(name, path.read_text("ascii"))
    else:
        raise SystemExit("Use prepare, pilot <reviewed digest> or status from the LivingWorld worktree.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
