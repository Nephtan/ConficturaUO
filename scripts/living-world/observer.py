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

import connection_lifetime as h6
import lab
import observer_files as files
import observer_policy as policy
from observer_records import Fault, Inbox, Journal, Pilot, encode, fingerprint, need, types, read_record
from owner_world import OwnerStream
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


# Only these exact checks may name a predicate in an incident. Other code also
# calls lab.require with unrestricted text. Never render its message or locals.
GUARDS = {
    win.Owner.__init__: ("process-open", ("process-identity",)),
    win.Owner.poll: ("process-poll", ("lost-process-identity", "process-wait")),
    win.Job.__init__: ("job-create", ("Windows ABI",)),
    win.Job.verify: ("job-verify", ("job-flags",)),
    win.Job.members: ("job-list", ("job-inventory",)),
    win.Job.total: ("job-total", ("job-accounting",)),
    win.Job.audit: ("job-audit", ("unexpected-child-generation", "escaped-child", "job-membership",
                                 "unexpected-descendant", "child-census", "unexpected-compiler", "ambiguous-helper")),
    win.Job.start: ("child-start", ("child-order", "child-image", "attribute-list", "image-identity",
                                   "affinity", "resume-child")),
    win.peers: ("socket-table", ("network-table", "network-visibility", "network-length",
                                "unexpected-address-family", "unapproved-network", "endpoint")),
    win.endpoint: ("socket-check", ("listener", "listener-lost", "guest-link")),
    win.Changes.__init__: ("directory-open", ("stage-watch",)),
    win.Changes.take: ("directory-read", ("stage-watch-status", "stage-watch-overflow", "stage-event",
                                        "stage-relative", "stage-event-bound", "stage-watch-overrun")),
    win.Changes.close: ("directory-close", ("stage-cancel", "stage-cancel-wait", "stage-cancel-result")),
    lab.safe: ("private-path", ("Outside assigned scratch",)),
    viewer.inspect: ("asset-location", ("Unexpected viewer location",)),
    viewer.Client.hold: ("asset-lock", ("Asset manifest changed", "Unexpected asset inventory",
                                       "Shared asset not read only", "Shared asset changed")),
    None: ("host-memory", ("Memory status",)),  # pinned helper installed at preflight
}
PHASES = ("admission", "startup", "client-start", "login", "observing", "closing", "cleanup")


def guard_codes():
    for function, (area, names) in GUARDS.items():
        module = ("rig_watch" if function is None else "viewer" if function.__globals__ is vars(viewer)
                  else "lab" if function.__globals__ is vars(lab) else "observer_win")
        for name in names:
            yield function, name, dict(predicate=name.lower().replace(" ", "-"), area=area, module=module)


CATALOG = tuple(guard_codes())
IMAGE_READ = dict(predicate="helper-image-read", module="observer_win", area="job-audit")
WATCH_LABELS = tuple(labels for _, _, labels in CATALOG) + (IMAGE_READ,)

# Diagnostic labels only, after Job.audit has already rejected a live member.
# Match the path already returned for its handle. Never resolve it, open an
# image, look up another PID or retain a name supplied by the host.
SYSTEM_IMAGES = (
    ("conhost.exe", "console"), ("WerFault.exe", "report"), ("WerFaultSecure.exe", "secure-report"),
    ("wermgr.exe", "report-manager"), ("cmd.exe", "command"), ("dllhost.exe", "com-host"),
    ("rundll32.exe", "dll-runner"), ("WindowsPowerShell/v1.0/powershell.exe", "powershell"),
)
REJECTED_IMAGES = tuple(
    (folder+"/"+name, prefix+"-"+label)
    for folder, prefix in (("System32", "sys32"), ("SysWOW64", "wow64"))
    for name, label in SYSTEM_IMAGES
) + tuple(
    ("Microsoft.NET/Framework64/v4.0.30319/"+name+".exe", "fx64-"+name)
    for name in ("csc", "cvtres", "vbc")
)
IMAGE_LABELS = ("other", "unavailable", "stage-server", "stage-client") + tuple(label for _, label in REJECTED_IMAGES)


def rejected_image(path, windows):
    if path.is_absolute() and ".." not in path.parts:
        if path == STAGE/"ConficturaServer.exe":
            return "stage-server"
        if path == files.CLIENT/"ClassicUO.exe":
            return "stage-client"
        for relative, label in REJECTED_IMAGES:
            if path == windows/relative:
                return label
    return "other"


def bounded(n):
    return min(65535, n) if type(n) is int and n >= 0 else None


def guard_detail(exc):
    """Decode only the failing instruction, without polling a dying process again."""
    if type(exc) is not RuntimeError or len(exc.args) != 1 or type(exc.args[0]) is not str:
        return None
    previous, last = None, exc.__traceback__
    while last and last.tb_next:
        previous, last = last, last.tb_next
    if not last:
        return None
    direct = last.tb_frame.f_code is not lab.require.__code__
    site = last if direct else previous
    if site is None:
        return None
    frame = site.tb_frame
    for function, name, labels in CATALOG:
        if name != exc.args[0] or direct != (name == "stage-watch-overrun"):
            continue
        function = function or getattr(lab, "memory", None)
        if not function or frame.f_code is not function.__code__ or frame.f_globals is not function.__globals__:
            break
        detail = dict(labels, line=bounded(site.tb_lineno))
        area = labels["area"]
        if area == "job-audit":
            local = frame.f_locals
            pending = local.get("actual")
            if type(pending) is set:
                detail["remainingMembers"] = bounded(len(pending))
            detail["compiling"] = local.get("compiling") is True
            helper = local.get("exe")
            if name == "unexpected-compiler" and isinstance(helper, Path):
                detail["knownCompiler"] = helper.name.lower() in ("csc.exe", "cvtres.exe", "vbc.exe")
                windows = Path(os.environ["SystemRoot"])
                detail["expectedRoot"] = helper.parent == windows/"Microsoft.NET/Framework/v4.0.30319"
                try:
                    detail["imageClass"] = rejected_image(helper, windows)
                except Exception:
                    # An optional label must never replace the original failing predicate.
                    detail["imageClass"] = "unavailable"
        elif area == "socket-table":
            detail["attempt"] = bounded(frame.f_locals.get("attempt"))
        elif area == "directory-read":
            detail["batchesBefore"] = bounded(frame.f_locals.get("_"))
        return detail
    return None


def safe_cause(exc, detail=None):
    if isinstance(exc, Fault):
        return exc.code
    try:
        guard = guard_detail(exc)
        if guard:
            if detail is not None:
                detail.update(guard)
            return "{predicate}-{module}-{line}".format(**guard)
        # Do not expose exception text, class names supplied by plugins, filenames
        # or a synthetic Windows error number for a failed Python check.
        last = exc.__traceback__
        while last and last.tb_next:
            # A verified member can exit during the image read. Preserve the
            # original OS error below. Never retry or attribute a previous image.
            if (detail is not None and isinstance(exc, OSError)
                    and last.tb_frame.f_code is win.Job.audit.__code__
                    and last.tb_frame.f_globals is last.tb_next.tb_frame.f_globals is vars(win)
                    and last.tb_next.tb_frame.f_code is win.filename.__code__):
                detail.update(IMAGE_READ, line=bounded(last.tb_lineno), imageClass="unavailable")
            last = last.tb_next
        if last is None:
            return "unclassified"
        modules = ((globals(), "observer"), (vars(lab), "lab"), (vars(win), "observer_win"),
                   (vars(files), "observer_files"), (vars(viewer), "viewer"), (vars(h6), "connection_lifetime"))
        origin = next((n for d, n in modules if last.tb_frame.f_globals is d), "external")
        kind = ("os-error" if isinstance(exc, OSError) else "runtime-error"
                if isinstance(exc, RuntimeError) else "unclassified")
        number = bounded(getattr(exc, "winerror", None)) if isinstance(exc, OSError) else None
        suffix = "" if number is None else "-"+str(number)
        return f"{kind}-{origin}-{bounded(last.tb_lineno)}{suffix}"
    except Exception:
        # Logging must never suppress a stop or keep the job from being retired.
        return "guard-unclassified"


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


# Independent of the watchdog. Never used to admit a helper. Only the supervised
# server writes byte 16, immediately before and after the native provider call.
PROVIDER = ("unmarked", "entered", "returned", "transition", "unavailable")


def provider_mark(page, key):
    try:
        if page is not None and (get(page, 0), get(page, 1)) == key:
            value = page[16]
            if value in (0, 1, 2):
                return PROVIDER[value]
    except (ValueError, TypeError, IndexError, BufferError, OSError):
        pass
    return "unavailable"


def provider_interval(first, last):
    if "unavailable" in (first, last) or PROVIDER.index(first) > PROVIDER.index(last):
        return "unavailable"
    return first if first == last else "transition"


# Use only the unused part of the existing watchdog page. Commit the index
# last, before retirement. No file access or wait on the stop path.
def latch(link, detail):
    index = next(i for i, labels in enumerate(WATCH_LABELS, 1) if labels["predicate"] == detail["predicate"])
    put(link, 7, PHASES.index(detail["phase"]))
    put(link, 8, detail["line"])
    put(link, 9, detail["audit"])
    if "imageClass" in detail:
        put(link, 10, IMAGE_LABELS.index(detail["imageClass"])+1)
    if "provider" in detail:
        put(link, 11, PROVIDER.index(detail["provider"])+1)
    put(link, 6, index)


def rescue_detail(link):
    index, phase, line, audit = (get(link, n) for n in range(6, 10))
    if 1 <= index <= len(WATCH_LABELS) and 0 <= phase < len(PHASES) and 1 <= line <= 65535 and 0 <= audit <= 65535:
        detail = dict(WATCH_LABELS[index-1], line=line, phase=PHASES[phase], audit=audit)
        if detail["predicate"] == "unexpected-compiler":
            image = get(link, 10)
            if 1 <= image <= len(IMAGE_LABELS):
                detail["imageClass"] = IMAGE_LABELS[image-1]
        elif detail["predicate"] == IMAGE_READ["predicate"]:
            detail["imageClass"] = "unavailable"
        provider = get(link, 11)
        if detail["area"] == "job-audit" and detail["phase"] == "startup" and 1 <= provider <= len(PROVIDER):
            detail["provider"] = PROVIDER[provider-1]
        return detail
    return None


def guardian(request, recovery=None):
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
                if recovery:
                    recovery.bind(link)
                previous, limit = get(link, 0), get(link, 2)
                if limit not in (1000, 3000, 20000) or now - previous >= limit:
                    parent.terminate_guarded()
                    recovered = recovery.retire(parent) if recovery else None
                    files.publish(HOME / "guardian.json", dict(reason="supervisor-timeout", stamp=now,
                                                             partner=request["owner"], state="unknown",
                                                             quarantine=True, inputAbsent=recovered,
                                                             firstGuard=rescue_detail(link)))
                    return
                put(link, 1, now)
                time.sleep(.035)
            # The supervisor never acknowledged a clean watchdog stop. The job
            # closes on process death, but its prior receipt cannot certify cleanup.
            recovered = recovery.retire(parent) if recovery else None
            files.publish(HOME / "guardian.json", dict(reason="supervisor-lost", stamp=clock(),
                                                      partner=request["owner"], state="unknown", quarantine=True,
                                                      inputAbsent=recovered, firstGuard=rescue_detail(link)))
    finally:
        if recovery:
            recovery.close()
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


def watchdog_limits(previous, now, client):
    need(previous is None or 0 <= now-previous < (1000 if client else 3000), "audit-gap")
    return 1000 if client else 3000


def freshness(state, start, at):
    if state.model.silence(at-(state.last if state.started else start)):
        raise Fault("heartbeat")


def closure(model, details, result, elapsed, facts, forced):
    evidence = None
    if result == "owner-close" and details and details.pilot.disconnect and details.zero:
        evidence = policy.ManualExit(bool(details.pilot.login), not forced,
                                     details.pilot.disconnect-details.first_exit, details.zero-details.first_exit)
    return model.finish(result, elapsed, facts, evidence)


def publish_verdict(result, first):
    files.publish(SUMMARY, result)
    need(json.loads(SUMMARY.read_bytes()) == result, "verdict-readback")
    through = clock()-first
    if through > 20000 and result["elapsedToSeal"] <= 20000:
        result.update(qualified=False, outcome="unhealthy", elapsedToSeal=through,
                      issues=result["issues"]+["late-publication"])
        files.publish(SUMMARY, result)
        need(json.loads(SUMMARY.read_bytes()) == result, "late-verdict-readback")
    return result["qualified"]


class Supervision:
    profile = None
    session_limit = LIMIT
    clock_type = Pilot
    inbox_type = Inbox
    operator = "startup-only" if win.SERVER_ONLY else "owner-visit"
    stream_type = OwnerStream

    def __init__(self, request, meta, other, baseline, launcher):
        self.request, self.meta, self.launcher = request, meta, launcher
        self.tag = request["tag"]
        self.owner = win.self_id()
        self.other, self.baseline = other, baseline
        self.job = self.watch = self.storage = self.inbox = self.book = self.start = None
        self.opening_job_total = None
        self.client = self.server = self.stream = self.probe = self.model = None
        self.client_start = self.ready = self.parent_end = self.continued = self.visible = None
        self.server_exit = self.client_exit = self.failure_at = self.status = self.last_audit = None
        self.first = None
        self.result = {}
        self.maps = viewer.Client(lab, {})
        self.errors = []
        self.first_guard = None
        self.provider = self.provider_fault = None
        self.phase = "admission"
        self.reason = None
        self.forced = False
        self.last_hot = self.audit_max = self.audit_count = self.max_cost = 0
        self.closed = {}
        self.proven_gui = False
        self.last_gui = self.active_ms = 0
        self.cpu = time.process_time_ns()

    def alive(self):
        return dict(tag=self.tag, review=self.request["review"], launcher=self.request["launcher"],
                    supervisor=list(self.owner), watchdog=list(self.watch.key),
                    server=list(self.server.key), client=list(self.client.key),
                    roles=self.stream.roles, login=self.stream.pilot.login, at=clock())

    def bind_provider(self, child):
        # A fresh per-visit page, bound while the child is suspended. The
        # service never opens the supervisor's separate watchdog page.
        self.provider = channel("provider-"+self.tag)
        need(not any(self.provider[:]), "provider-stale")
        put(self.provider, 0, child.key[0])
        put(self.provider, 1, child.key[1])

    def admission(self):
        self.book = Journal(TRACE, self.tag)
        assets = self.maps.hold()
        need(len(self.maps.resources) == self.meta["engine"]["count"], "asset-census")
        assets = self.prepare_maps(assets)
        self.storage = files.Volumes(self.other, self.baseline)
        profile = self.profile or files
        self.environment, self.local = profile.credentials(self.tag, self.meta["hostProfile"]["mask"], assets)
        need(files.endpoint_free() and self.launcher.poll() is None and
             files.source() == self.meta["drivers"] and not c.windll.shell32.IsUserAnAdmin(), "preflight")
        self.last_hot = self.storage.sample()
        self.job = win.Job()
        self.isolate()
        self.watch = Watchdog(self.tag)
        self.start = clock()
        self.server = self.job.start("server", [STAGE/"ConficturaServer.exe", "-service", "-nocache"],
                                     STAGE, self.environment, self.meta["hostProfile"]["mask"], before=self.bind_provider)
        self.environment.clear()
        self.probe = Readings(self.server)
        self.inbox = self.inbox_type(STAGE/"_lw/bus", self.tag, self.server.key)
        self.stream = self.stream_type(self.book, self.clock_type(self.book, self.probe), self.server.key)
        self.model = self.stream.model
        self.last_audit = self.start

    def prepare_maps(self, assets):
        return assets

    def isolate(self):
        pass

    def launch_client(self):
        need(not win.SERVER_ONLY, "server-only")
        self.phase = "client-start"
        def identify(client):
            with files.valid(STAGE/"_lw/peer").open("x", encoding="ascii") as out:
                out.write("%d %d" % client.key)
        need(self.stream.started and self.server.poll() is None and not self.client and
             self.stream.model.ordinal > 0 and self.launcher.poll() is None, "client-admission")
        expected = 1 if self.profile else None
        need(self.opening_job_total is None and self.job.admitted_total == expected, "opening-job")
        self.opening_job_total = self.job.total()
        if self.profile:
            need(self.opening_job_total == expected, "private-child")
        self.job.admitted_total = self.opening_job_total
        self.last_hot = self.storage.sample()
        self.job.audit()
        bound, _, sockets = win.endpoint(self.server, None, lab.port, True, False, False)
        need(bound == sockets == 1, "pre-client-endpoint")
        self.client_start = clock()
        self.client = self.job.start("client", (self.profile or files).private_client(), files.CLIENT,
                                     self.local, before=identify)
        self.local.clear()

    def handoff(self, linked, window):
        state = self.stream
        if not self.client or state.first_exit:
            return
        now = clock()
        if not self.ready:
            need(self.launcher.poll() is None, "launcher-left-early")
            need(now-self.client_start < 120000, "login-deadline")
        if state.pilot.login and linked and window is not None:
            self.last_gui = now
            self.proven_gui = window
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
        if not self.status or clock()-self.status >= 5000 or (state.first_exit and self.status < state.first_exit):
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

    def drain(self, flags, extra):
        # Sample exits BEFORE the high-water read. A dead producer's last committed
        # record must already be visible, including any fault published after the last pulse.
        for kind, when, fields in self.inbox.poll(clock):
            checks = flags
            if kind == "pulse":
                previous = self.stream.last if self.stream.started else self.start
                age = clock()-previous
                if when < previous or not 0 <= age < (20000 if self.stream.started else 150000):
                    # Evaluate a trusted row's budgets too. A late row must
                    # never acquire a new deadline or clear a known breach.
                    checks = dict(flags, supervisor=None)
            self.stream.feed(kind, when, fields, checks, clock, extra)
        alarm = STAGE/"_lw/fault"
        if alarm.is_file():
            code = alarm.read_text("ascii")[:180].split()
            self.errors.append(code[-1] if code and code[-1].replace("-", "").replace(",", "").isalpha()
                               else "native-failure")
            raise Fault("native-stop", True)

    def cycle(self, before):
        state = self.stream
        if not state.started:
            first = provider_mark(self.provider, self.server.key)
            try:
                self.job.audit(not self.profile)
            except BaseException:
                # A transition while checking the membership is ambiguous.
                self.provider_fault = provider_interval(first, provider_mark(self.provider, self.server.key))
                raise
        else:
            self.job.audit(False)
        server_end = self.server.poll()
        client_end = self.client.poll() if self.client else None
        was_online = bool(state.pilot.login)
        bound, linked, sockets = win.endpoint(self.server if server_end is None else None,
                                             self.client if client_end is None else None,
                                             lab.port, False, False, True)
        window = None
        if not self.profile and self.client and client_end is None and was_online and not state.first_exit and before-self.last_gui >= 500:
            window = win.visible(self.client)
        self.last_hot = self.storage.sample()
        flags = dict(inputs=True, containment=True, loopback=True,
                     no_write=True, no_restart=True, host_reserve=True, supervisor=True)
        extra = [self.audit_count, self.audit_max, self.last_hot, self.max_cost, bound, linked, sockets,
                 (time.process_time_ns()-self.cpu)//1000000]
        self.drain(flags, extra)
        if not state.first_exit and (state.pilot.login and not was_online or state.started and not bound):
            # A login/opening may have happened after the endpoint snapshot. Pair the
            # new phase with current evidence and first reconcile any published close.
            bound, linked, sockets = win.endpoint(self.server, self.client, lab.port, False, False, True)
            self.drain(flags, extra[:4]+[bound, linked, sockets]+extra[-1:])
        return server_end, client_end, bound, linked, window

    def monitor(self):
        while True:
            self.phase = ("closing" if self.stream.first_exit else "observing" if self.ready else
                          "login" if self.client else "startup")
            before = clock()
            both = self.client is not None
            limit = watchdog_limits(self.last_audit, before, both)
            self.watch.tick(limit)
            self.audit_max = max(self.audit_max, before-self.last_audit)
            self.last_audit = before
            self.audit_count += 1
            state = self.stream
            server_end, client_end, bound, linked, window = self.cycle(before)
            now = clock()
            if state.first_exit:
                self.first = state.first_exit
                self.reason = state.reason
                need(now-self.first < 20000, "teardown-bound", True)
                if state.reason == "validation-limit":
                    raise Fault("validation-limit")
            freshness(state, self.start, now)
            if (self.session_limit is not None and state.pilot.login and not self.first and
                    now-state.pilot.login >= self.session_limit):
                self.reason = "validation-limit"
                raise Fault("validation-limit")
            if state.started and not state.first_exit:
                need(bound == 1, "listener-lost")
                if not self.client:
                    need(provider_mark(self.provider, self.server.key) == "returned", "provider-marker")
                if state.pilot.login:
                    need(linked == 1, "connection-lost")
                    need(self.session_limit is None or now-state.pilot.login < self.session_limit, "validation-limit")
            if server_end is not None and self.server_exit is None:
                need(state.settled and server_end == 0xffffffff, "unexpected-server-exit", True)
                self.server_exit = [now, server_end]
            if client_end is not None and self.client_exit is None:
                if self.profile and not state.pilot.login and not state.first_exit:
                    self.client_exit = [now, client_end]
                    self.reason = "client-before-entry"
                    raise Fault("client-before-entry")
                need(state.first_exit and client_end == 0, "unexpected-client-exit", True)
                self.client_exit = [now, client_end]
            if win.SERVER_ONLY:
                need(self.client is None and not state.first_exit and not state.pilot.login and not linked
                     and self.launcher.poll() is None, "startup-ownership")
                need(0 <= now-self.start < 150000, "startup-deadline")
                if state.started:
                    need(state.model.ordinal == 1 and not state.model.stop and self.server.poll() is None,
                         "startup-opening")
                    self.last_hot = self.storage.sample()
                    self.job.audit()
                    need(win.endpoint(self.server, None, lab.port, True, False, False) == (1, 0, 1),
                         "startup-listener")
                    # Cumulative membership includes short-lived helpers, without identifying them.
                    self.opening_job_total = self.job.total()
                    verified = clock()
                    need(0 <= verified-self.start < 150000 and 0 <= verified-before < limit, "startup-deadline")
                    self.first, self.reason = verified, "startup-only"
                    return
            elif state.started and not self.client:
                self.launch_client()
            self.handoff(linked, window)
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
        detail = {}
        self.errors.append(safe_cause(exc, detail))
        if self.first is None:
            self.first = (self.stream and self.stream.first_exit) or clock()
        if detail and self.first_guard is None:
            detail.update(phase=self.phase, audit=bounded(self.audit_count),
                          frames=bounded(self.inbox.next) if self.inbox else None,
                          children=bounded(len(self.job.children)) if self.job else None)
            if self.provider_fault and self.phase == "startup" and detail["area"] == "job-audit":
                detail["provider"] = self.provider_fault
            self.first_guard = detail
            if self.watch and self.phase != "cleanup":
                try:
                    latch(self.watch.link, detail)
                except Exception:
                    detail["watchdogCopyMissing"] = True
        if self.reason is None:
            self.reason = fallback
        if self.model and self.model.stop is None:
            failed = isinstance(exc, Fault) and exc.verified
            self.model.stop = policy.decide(self.errors if failed else [], [] if failed else self.errors)

    def retire(self):
        self.phase = "cleanup"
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
                if not self.forced:
                    self.job.audit()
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
            (self.profile or files).remove_private()
            self.closed["stage_removed"] = not STAGE.exists()

    def finalize(self):
        state = self.stream
        native = bool(state and state.settled and state.census.finished and not self.forced)
        summary = state.terminal() if state else {}
        self.closed.update(stop_admissions=native, paused=native, isolated=native, no_write=native,
                           no_restart=native, operations_retired=native)
        if not self.model:
            self.model = policy.Observer(None)
        sample_pass = bool(state and state.pilot.eligible(state.opening))
        summary.update(review=self.request["review"], build=self.meta["source"], launched=self.start,
                       childStart=self.client_start, launcher=self.request["launcher"], supervisor=list(self.owner),
                       jobTotal=self.job.admitted_total if self.job else None,
                       openingJobTotal=self.opening_job_total,
                       launchReturned=self.parent_end, afterFive=self.continued, ready=self.ready,
                       server=list(self.server.key) if self.server else None, client=list(self.client.key) if self.client else None,
                       lastWindow=self.visible, serverExit=self.server_exit, clientExit=self.client_exit,
                       typedMs=self.probe.total_cost if self.probe else None, typedEligible=sample_pass,
                       maxMutable=self.storage.high if self.storage else None,
                       minReserves=self.storage.low if self.storage else None,
                       audits=self.audit_count, longestAuditGap=self.audit_max, longestPoll=self.max_cost,
                       supervisorCPUms=(time.process_time_ns()-self.cpu)//1000000, pollMs=self.active_ms,
                       reason=self.reason, errors=self.errors, forced=self.forced, cleanup=dict(self.closed),
                       phase="pre-seal-evidence", firstGuard=self.first_guard)
        sealed = self.book.seal(summary)
        manifest = HOME/"sealed.json"
        files.publish(manifest, sealed)
        need(json.loads(manifest.read_bytes()) == sealed and fingerprint(TRACE) == sealed["digest"] and
             read_record(TRACE, self.tag, "terminal", 0) == summary, "seal-verification")
        self.closed["summary_sealed"] = True
        elapsed = clock()-self.first
        decision = closure(self.model, state, self.reason, elapsed, self.closed, self.forced)
        # A distinct full-world visit can never qualify the Britain pilot.
        valid = False
        self.result = dict(**sealed, reason=self.reason, outcome=decision.state.value, qualified=valid,
                           typedEligible=sample_pass, elapsedToSeal=elapsed, errors=self.errors,
                           issues=list(decision.why), pendingReview=True, sealedAt=clock(), firstGuard=self.first_guard)
        return publish_verdict(self.result, self.first)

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
            if self.provider is not None:
                try:
                    self.provider.close()
                except BaseException as exc:
                    self.error(exc, "supervisor-fault")
            if self.watch:
                try:
                    self.watch.close()
                except BaseException as exc:
                    self.error(exc, "supervisor-fault")
        return self.finalize()


def supervise(request, runner=Supervision):
    launcher = win.Owner(*request["launcher"])
    try:
        need(filename_ok(launcher) and launcher.poll() is None and len(request["key"]) == 64 and
             len(request["tag"]) == 32, "launcher")
        with files.exclusive(profile=runner.profile) as other:
            meta, baseline = files.check_manifest(request["review"])
            need(launcher.poll() is None, "launch-canceled")
            (runner.profile or files).slots(claim=True)
            need(launcher.poll() is None, "launch-canceled")
            HOME.mkdir()
            # Durable one-shot registration before any process can be admitted.
            with (HOME/"assigned.json").open("xb") as out:
                out.write(encode(dict(review=request["review"], session=request["tag"], at=clock(),
                                      source=meta["source"], operator=runner.operator,
                                      supervisor=win.self_id())))
            subject = None
            try:
                subject = runner(request, meta, other, baseline, launcher)
                return subject.supervise()
            except BaseException as exc:
                detail = {}
                failure = safe_cause(exc, detail)
                if detail:
                    detail.update(phase="publication" if subject else "admission",
                                  audit=bounded(subject.audit_count) if subject else 0)
                files.publish(HOME/"incomplete.json", dict(state="unknown", failure=failure,
                                                          firstGuard=(subject and subject.first_guard) or detail or None,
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
            need(not win.SERVER_ONLY, "server-only")
            data = verify_ready(request, json.loads(ready.read_bytes()))
            need(0 <= clock()-data["at"] < 20000 and worker.poll() is None and
                 win.birth(int(worker._handle)) == data["supervisor"][1], "stale-handoff")
            print("Local Owner is ready on the Dec 23 copy. Four temporary residents", data["roles"],
                  "Use [Go, [Tele, [Where or [BotList. Home [Go 3010 1010 5.")
            print("When finished type [ObserveClose and immediately exit ClassicUO. No save or reconnect.", flush=True)
            return
        time.sleep(.12)
    if win.SERVER_ONLY:
        need(not ready.exists() and not (HOME/"guardian.json").exists() and not (HOME/"incomplete.json").exists()
             and SUMMARY.is_file(), "startup-result-missing")
        result = json.loads(SUMMARY.read_bytes())
        need(result["session"] == request["tag"] and result["qualified"] is False
             and result["digest"] == fingerprint(TRACE), "startup-result")
        print("Server-only diagnostic ended. See status for the sealed result. No observer qualification.")
        return 1
    raise Fault("observer-closed-before-handoff")


def main(args):
    need(__debug__ and not sys.flags.optimize and sys.dont_write_bytecode and sys.maxsize == 2**63-1 and
         SCRIPT.parent == lab.here and lab.root == SCRIPT.parents[2], "launch-location")
    if args == ["prepare"]:
        files.prepare()
    elif len(args) == 2 and args[0] == ("startup" if win.SERVER_ONLY else "owner"):
        return launch(args[1])
    elif args in (["_watch"], ["_own"]):
        request = json.loads(sys.stdin.buffer.read(2048))
        if args == ["_watch"]:
            guardian(request)
        else:
            return 0 if supervise(request) else 1
    elif args == ["status"]:
        for name in ("guardian", "incomplete", "result", "status", "assigned"):
            path = files.valid(HOME/(name+".json"))
            if path.is_file():
                data = json.loads(path.read_text("ascii"))
                if name == "status" and not 0 <= clock()-data["ms"] < 20000:
                    data.update(state="unknown", stale=True)
                print(name, data)
                break
    else:
        mode = "startup" if win.SERVER_ONLY else "owner"
        raise SystemExit(f"Use prepare, {mode} <reviewed digest> or status from the LivingWorld worktree.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
