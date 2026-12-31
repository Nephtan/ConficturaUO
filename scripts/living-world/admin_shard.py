"""One private gameplay visit. User alone signs in via a clean, visible ClassicUO."""
import ctypes as c
import hashlib
import json
import mmap
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import admin_box as box
from admin_box import private
import admin_build as build
import admin_link
import admin_window
import lab
import observer as service
import observer_files as files
import observer_win as win
from observer_records import encode, fingerprint, need, numbers
import owner_world
import viewer

PROFILE = sys.modules[__name__]
HERE = Path(__file__).resolve()
STAGE = lab.scratch / "run-admin-a07"
HOME = lab.scratch / "admin-a07"
REVIEW = lab.scratch / "admin-a07.review.json"
RETAINED = {
    "admin-a06.review.json": "f09a37a1f77a59a0f51510f45b7c2c6673625caa958fb9b7b4484c672e5346b6",
    "admin-a06/assigned.json": "ef43caed299b0f2c3175beabd6b45a778000e80bcb19704ae4928778c0d7f463",
    "admin-a06/ready.json": "184739713da0ef3f2012d907133c8fd8d6db43ecfdea74a8bc436ea1277105b7",
    "admin-a06/result.json": "c039f682df6533a327869980b698386b03a04fb7e800690da369e50b77b7ed2a",
    "admin-a06/screen.json": "64036573574ece50063aa2f7e89d5dce55e76b6f9a6d8f536b554e29e961cbfd",
    "admin-a06/sealed.json": "6f7c11bb7b5875c4bc77667cdf08a5856d65f99aff4827ef81c67d7aa85ab7ef",
    "admin-a06/status.json": "0a52e75c59fd9f7dbbab9cf3731362d62c44670cb42d9141a627a25da66df09b",
    "admin-a06/telemetry": "203f67e2594278c9eb133e079f77b7c246594e256dbb7ac0c1dcf2ac39fef726",
    "admin-a05.review.json": "d06084934e14509bddffc1be4310a751c3251f1c4f00189f4aa7e7ac821e146f",
    "admin-a01.review.json": "abd06d01c6c6b087a07726b305ff3410f6f9a41dbdb5da4c28d813c674d2f601",
    "admin-a01-final.review.json": "86ee50b0c6a262e14bc60bd7ef0f35d8221c8c236baee360c032ccbf8c49d345",
    "admin-a01/assigned.json": "d88c2bf50072b6dda2b6a606cdfcc73a1d46b4233319dddc0c61a296cd84f943",
    "admin-a01/result.json": "6bcbe57bc7f4c4843dc403513f701adad2931471275c1b721acd030412930dd4",
    "admin-a01/sealed.json": "fdbbcce50afbc6557481858e8fbb07397a6f06295b11cc556e9965fb4d3d6652",
    "admin-a01/status.json": "32951031299f44888e22ec277a4871b639d2acc1cce0462d9fba55cd5b851a80",
    "admin-a01/telemetry": "249bcbb5c3bc7baaf3fd6d91bb8575494cdb0dfc884bb8a1ba3a1282537596b5",
    "admin-a02.review.json": "d42a95238991f4750b08e567ebc9bb63651a7f973074e0b0bd0ea640e33a339a",
    "admin-a02/assigned.json": "9415c38b5389de3f8e3d0be5a8bb95697045775cc387db631e114ebc6be378e4",
    "admin-a02/result.json": "f5a4da00dc5c1c401828ecff53ee06202e710c4bc4e1c2281fd63b3f936037f0",
    "admin-a02/screen.json": "aa39ca5d9ff9ac38f72367613e0d1d8a72e045ec6fbcaa8d2acf8f02f91a8e10",
    "admin-a02/sealed.json": "b254ea635861afaab09334fe9c030f30e508fb65a5e5f0d9545f03786b6902d0",
    "admin-a02/status.json": "7fa6088d67168aac4b40557247ad512fb63b42184a1287fcc7001aa3dbf1dbcb",
    "admin-a02/telemetry": "df5c0fad6d93abbd370ae5c6a643eff8d0a7ab4c7152804f2d1d0cac4f2da78a",
    "admin-a03.review.json": "8a9c892f44ec8fb13bf3b87395b877a034ecebc3ba31a4ade59656bb5aea0b5b",
    "admin-a03/assigned.json": "569bd783f82eb615a24ad767d41c24f764d46977b9b8ab7038d6478756c4d9d2",
    "admin-a03/result.json": "34bccbf1b9df4b1575279d48951d7d304a5620fd0ea936e8cbca96a5e9774b6a",
    "admin-a03/screen.json": "71a762134acedb13707259ad3a526aa5ed104edf5f02268c841e465671eac365",
    "admin-a03/sealed.json": "991850cb9302a3bbeef69344f7f131c1a96d858529940d4c6177f441c2979d46",
    "admin-a03/status.json": "27b4d99823d8f963ec38c04e2cf451a5012a241f0e08e2095327a1d014272c84",
    "admin-a03/telemetry": "f3254e044c719845f1a63ec25f9f639791cf9d3779e2cfcf7ed8eda997a02164",
    "admin-a04.review.json": "4fa48dfec3690f789a0d1899402ca2ec92bb3be0df6b8da1ee76c229e32b1f68",
    "admin-a04/assigned.json": "34c0e947ae643fc8a0369dc70833130690a90fc56018175c105f8666d34bb9ae",
    "admin-a04/result.json": "43b57617a1be5378c001c20fb8577b32bdbef20c8975c4f5776233f0d4d3b173",
    "admin-a04/screen.json": "be764d7118cd7458ccb3351884a8501bc9a1de0f68e1fda4cc784be587a98b45",
    "admin-a04/sealed.json": "b2dc12bcb54c56c9df6d4b3477ef1fcf95b824f2dafb1b033503862cc0e6e6d4",
    "admin-a04/status.json": "d362c4bff4ff8de2371b10383994b5bbe316308bbaf48297366427b0c9011af3",
    "admin-a04/telemetry": "75d8e1387c59b1364cfa556cd83cb5c2f9fc1c015b1a5eab9f46ae8d41900170",
    "admin-a05-final.review.json": "81fe71d1039ca0ccf6e6b252afce0edfe67d35169b3e1326bfa6d93373aab3cf",
    "admin-a05/assigned.json": "b899a9792a566be36736bd87baa31afa69c1f883b4a64d593256d0796d61ef72",
    "admin-a05/result.json": "88893247389213d6cf80e65990ac2b71ab2aff9a0157655bbfa64323707f64c5",
    "admin-a05/screen.json": "6ce9c9777dd82ab5b557f4231bbb8a88771be6461b32b663cf8f81f390c0a86b",
    "admin-a05/sealed.json": "dbf42ca275b810a214ac4c532ab2ca9338bb243ea91d0bd96b524c3a31841dec",
    "admin-a05/status.json": "691e191e2f496d80f4463bba1d94cb1f5f931167458ba644c5469219d0aa2d05",
    "admin-a05/telemetry": "5eb9202959dbdb2969d055ffaa3802cf6a8aa1e69e4bacd8c305c46152211823",
}


def select():
    # Fresh Python interpreter per role. No switches or fallbacks in the W03 entry point.
    need(files.STAGE.name == "run-owner-w03" and not win.SERVER_ONLY and
         service.LIMIT == 1800000 and HERE.parent == lab.here, "profile-selection")
    # Private process only. Preserve all previous section offsets and cap the
    # total spool below four MiB. No validation ledger is written by this profile.
    for i in range(4, len(build.ROLES)):
        service.policy.SLOTS["actor"+str(i)] = (20, 512)
    service.Journal.SIZE = sum(n*w for n, w in service.policy.SLOTS.values())
    need(service.Journal.SIZE <= 4*1024*1024, "private-log-bound")
    files.STAGE, files.SLOT, files.REVIEW = STAGE, HOME, REVIEW
    files.CLIENT, files.CONFIG = STAGE/"standalone", STAGE/"visitor/settings.json"
    files.SOURCES += ("admin_shard.py", "admin_box.py", "admin_build.py", "AdminAdmission.cs.txt", "check_admin.py",
                      "AdminStartup.cs.txt", "admin_window.py", "AdminSockets.cs.txt", "admin_link.py", "AdminLink.cs.txt")
    service.HOME, service.STAGE, service.SCRIPT = HOME, STAGE, HERE
    service.TRACE, service.STATUS, service.SUMMARY = HOME/"telemetry", HOME/"status.json", HOME/"result.json"


def slots(*, claim=False):
    need(HOME == lab.scratch/"admin-a07" and box.absent(HOME) and
         STAGE == lab.scratch/"run-admin-a07" and REVIEW == lab.scratch/"admin-a07.review.json"
         and not (files.EVIDENCE/"admin-a07.json.gz").exists(), "spent-private")
    need(not any((lab.research.parents[1]/"clients").glob("LivingWorld.Admin.*")), "existing-private-mirror")
    need(len(list(lab.scratch.glob("observer-*"))) <= 4, "retained-slots")
    need(all(fingerprint(files.valid(lab.scratch/name)) == digest for name, digest in RETAINED.items()), "prior-private")
    box.generation()
    if claim:
        need(REVIEW.is_file() and STAGE.is_dir(), "unprepared")


def remove_private():
    need(files.valid(STAGE) == lab.scratch/"run-admin-a07" and STAGE.is_dir(), "retire-root")
    files.inventory(STAGE)
    shutil.rmtree(STAGE)
    need(not STAGE.exists(), "stage-cleanup")


def environment(root):
    result = lab.environment(root)
    for key in ("ALLUSERSPROFILE", "USERNAME", "PUBLIC", "HOMEDRIVE", "HOMEPATH"):
        if key in os.environ:
            result[key] = os.environ[key]
    result["PATH"] = os.environ["SystemRoot"] + r"\System32"
    return result


def credentials(tag, mask, assets):
    # No account data or auto-login token. This profile is destroyed on every exit.
    server = environment(STAGE)
    # The shared isolated stage checks this exact name before BOTH native
    # authentication handlers. No test aliases or password belong here.
    need(not any(k.upper().startswith("SF_NAME_") for k in server), "unexpected-login-alias")
    server["SF_NAME_owner"] = "Admin"
    server.update(LW_VISIT=tag, LW_ROOT=str(STAGE), LW_PORT=str(lab.port), LW_INDEX="0", LW_MASK=str(mask),
                  LW_SAVE="0", LW_LOCKED="1", LW_STERILE="0", LW_ARCH="x86")
    folder = files.CONFIG.parent
    folder.mkdir()
    profile = folder/"Data/Profiles"
    profile.mkdir(parents=True)
    local = environment(folder)
    config = dict(username="", password="", ip="127.0.0.1", port=lab.port, ignore_relay_ip=True,
                  ultimaonlinedirectory=str(assets), profilespath=str(profile), clientversion="7.0.15.1",
                  lang="IVL", lastservernum=1, last_server_name="Confictura: Legend & Adventure", fps=45,
                  screen_scale=1, window_position={"X": 20, "Y": 26}, window_size={"X": 1060, "Y": 780},
                  is_win_maximized=False, saveaccount=False, autologin=False, reconnect=False, reconnect_time=1,
                  login_music=False, login_music_volume=0, fixed_time_step=True, run_mouse_in_separate_thread=True,
                  force_driver=0, use_verdata=False, maps_layouts=None, encryption=0, plugins=[], files_override=None)
    with files.valid(files.CONFIG).open("xb") as out:
        out.write(encode(config))
    return server, local


def private_client():
    return [files.CLIENT/"ClassicUO.exe", "-ip", "127.0.0.1", "-port", str(lab.port),
            "-settings", files.CONFIG]


def provider_page(child):
    with files.valid(STAGE/"_lw/provider").open("x+b") as page:
        page.truncate(4096)
        view = mmap.mmap(page.fileno(), 4096)
    need(not any(view[:]), "provider-stale")
    service.put(view, 0, child.key[0])
    service.put(view, 1, child.key[1])
    return view


def console_members():
    # Called only in the disposable CREATE_NO_WINDOW worker. Never attach to a caller's console.
    members = (win.D*8)()
    count = win.K.GetConsoleProcessList(members, len(members))
    need(0 < count <= len(members), "build-console-count")
    return set(members[:count])


def dedicated_console():
    window = win.bind(win.K, "GetConsoleWindow", win.H)()
    need(win.K.GetConsoleCP() and (not window or not win.U.IsWindowVisible(win.H(window))) and
         console_members() == {os.getpid()}, "build-console")


def console_chain(job, proc):
    members = console_members()
    peers = members - {os.getpid(), proc.pid}
    if not peers or proc.pid not in members:
        return False
    need(os.getpid() in members and peers <= job.members(), "build-console-owner")
    for pid in peers:
        child = win.Owner(pid, None)
        try:
            matched = win.B()
            win.check(win.in_job(child._handle, job.handle, c.byref(matched)))
            need(matched.value and child.poll() is None, "build-console-job")
            if win.filename(child._handle) == files.build.COMPILER:
                job.isolation.verify(child._handle)
                return True
        finally:
            child.close()
    return False


def bind_assembly(env, seal):
    for key in ("response", "script"):
        need(len(seal[key]) == 64 and all(ch in "0123456789abcdef" for ch in seal[key]), "script-pin")
    env.update(LW_BUILD_MODE="verified", LW_SCRIPT_HASH=seal["script"], LW_RESPONSE_HASH=seal["response"])


def sealed_server(job, child):
    need(job.admitted_total is None and job.total() == 1 and job.members() == {child.pid}, "sealed-job")
    job.admitted_total = 1
    job.audit(False)


def locked_product(page, assembly, response):
    pins = hashlib.sha256(assembly).hexdigest() + hashlib.sha256(response).hexdigest()
    need(page[256:384] == pins.encode("ascii"), "build-lock")


def compile_pass(meta, seal=None):
    """Recheck the sealed build in a different zero-capability job, before any private input."""
    building = seal is None
    need(not (STAGE/"Saves").exists() and not (STAGE/"identity").exists() and
         not files.CLIENT.exists() and files.endpoint_free(), "compile-isolation")
    (STAGE/"Data/Logs").mkdir(exist_ok=True)
    initial, image = files.image()
    mask = meta["hostProfile"]["mask"]
    env = environment(STAGE)
    env.update(LW_ROOT=str(STAGE), LW_VISIT=os.urandom(16).hex(), LW_MASK=str(mask))
    if building:
        dedicated_console()
        need(box.absent(STAGE/"verified"), "prior-product")
        env["LW_BUILD_MODE"] = "source"
    else:
        bind_assembly(env, seal)
    scope = box.Box()
    job = win.Job()
    pages = []
    attached = False
    def bind(child):
        if not building:
            sealed_server(job, child)
        pages.append(provider_page(child))
    try:
        scope.open()
        scope.compile_only = True
        scope.source_build = building
        scope.permit(STAGE, ("_lw", "_local", "Data/Logs"))
        job.isolation = scope
        start = win.clock()
        proc = job.start("server", [STAGE/"ConficturaServer.exe", "-service", "-nocache", "-compileonly"],
                         STAGE, env, mask, before=bind)
        while proc.poll(100) is None:
            try:
                job.audit(building)
                if building and not attached:
                    attached = console_chain(job, proc)
            except Exception as exc:
                detail = {}
                print("Compile-only guard", service.safe_cause(exc, detail), detail,
                      service.provider_mark(pages[0], proc.key), win.clock()-start, flush=True)
                raise
            need(win.clock()-start < 150000 and files.endpoint_free(), "compile-deadline")
            lab.headroom()
        mark = service.provider_mark(pages[0], proc.key)
        if proc.poll() != 0 or mark != "returned":
            alarm = STAGE/"_lw/fault"
            print("Compile-only stop", proc.poll(), mark, alarm.read_text("ascii")[:100] if alarm.is_file() else "")
            raise RuntimeError("Private script compilation")
        need(files.endpoint_free() and not job.members() and win.clock()-start < 150000, "compile-closure")
        job.audit(False)
        elapsed, total = win.clock()-start, job.total()
        if building:
            dedicated_console()
            need(attached and 2 <= total <= 3, "build-chain")
            product = (STAGE/"_lw/Data.bin", STAGE/"_lw/runtime.rsp")
            need(all(0 < owner_world.checked(path, False).st_size <= limit for path, limit in
                     zip(product, (64*lab.MiB, 2*lab.MiB))), "build-size")
            assembly, response = (path.read_bytes() for path in product)
            locked_product(pages[0], assembly, response)
        else:
            need(total == 1 and box.absent(STAGE/"_lw/Data.bin") and box.absent(STAGE/"_lw/runtime.rsp"),
                 "recompile")
    finally:
        job.halt()
        for child in job.children.values():
            need(child.poll(1500) is not None, "compiler-still-alive")
        job.close()
        for page in pages:
            page.close()
        try:
            if scope.label:
                box.acl(STAGE, "/remove:g", scope.label, "/T")
        finally:
            scope.close()
        after = files.inventory(STAGE)
        need(all(after.get(path) == length for path, length in initial.items()), "compile-input-change")
        for path in after.keys() - initial.keys():
            need(path.parts[0] in ("_lw", "_local"), "unexpected-compile-output")
            files.valid(STAGE/path).unlink()
    need(files.image()[1] == image, "build-inputs")
    if building:
        # Fresh files inherit the private root's ACL, never the writable output directory's ACL.
        directory = files.valid(STAGE/"verified")
        directory.mkdir()
        result = dict(milliseconds=elapsed, processes=total, attached=attached, inputs=image)
        for name, key, data in (("Data.bin", "script", assembly), ("runtime.rsp", "response", response)):
            target = directory/name
            with target.open("xb") as out:
                need(out.write(data) == len(data), "short-product")
            need(owner_world.checked(target, False).st_nlink == 1 and target.read_bytes() == data, "build-copy")
            result[key] = fingerprint(target)
        return result
    return dict(milliseconds=elapsed, processes=total)


def compile_check(meta):
    result = compile_pass(meta)
    result["reload"] = compile_pass(meta, result)
    return result


class SocketCensus:
    """Independent check of each accepted transport, including an old relay being disposed."""
    prior = None
    finished = False
    max_pending = None
    workers = ()

    def accept(self, raw, *, interval, final=False):
        label, _, body = raw.partition(" ")
        need(label == "s1" and not self.finished, "socket-schema")
        values = numbers(body, 12)
        count, a, ai, b, bi, listening, closed, waiting, pump, disposal, live, at = values
        need(interval[0] <= at <= interval[1] and closed in (0, 1) and (closed or listening) and
             count == int(a > 0) + int(b > 0) and (not b or a) and waiting <= count and
             disposal <= live == int(2 <= a < 4) + int(2 <= b < 4), "socket-census")
        for i in (1, 3):
            phase, bits = values[i:i+2]
            need(phase <= 4 and bits <= 7 and (phase >= 2 or not bits), "socket-state")
            if self.prior:
                need(self.prior[i] <= phase and self.prior[i+1] & bits == self.prior[i+1],
                     "socket-regression")
        if self.prior:
            need(at >= self.prior[-1] and closed >= self.prior[6], "listener-regression")
        if final:
            need(closed and not any((listening, waiting, pump, disposal, live)) and
                 a == 4 and b in (0, 4), "socket-tail", True)
            self.finished = True
        self.live = live
        self.prior = values
        return ["s1", values]


class PlayClock:
    """Track the actual session boundaries. No pilot, collection ledger or qualification."""
    login = end = pending = disconnect = None
    cuts = threads = notes = ()
    retired = 0

    def __init__(self, journal, probe):
        self.login = None

    def open(self, ms, gc):
        need(self.login is None and ms > 0 and gc >= 0, "duplicate-login")
        self.login = ms

    def report(self, meter, now, flags):
        # Stream.process already records the rolling health, queue and service readings.
        pass

    def eligible(self, opening):
        return False


class PlayInbox(service.Inbox):
    capacity = build.FRAMES


class PlayEnvelope(owner_world.OwnerEnvelope):
    resident_limit = len(build.ROLES)
    completed_timers = True


class AdminStream(owner_world.OwnerStream):
    model_type = PlayEnvelope
    resident_count = len(build.ROLES)
    activity_size = build.ACTIVITY
    census_type = SocketCensus
    login_transports = 2
    paused = False
    proofs = 0

    def __init__(self, *args):
        super().__init__(*args)
        self.access = []

    def feed(self, kind, stamp, raw, facts, now, extra):
        if kind == "access":
            need(self.started and len(self.access) < 16 and raw in (
                "account", "admission-refused", "native-check", "refused", "list", "list-refused", "relay", "game",
                "characters", "game-refused", "selected", "slot-refused"), "access-phase")
            self.access.append([raw, stamp])
            return
        if kind == "operator":
            need(self.pilot.login and not self.first_exit and raw == ("0" if self.paused else "1"), "operator-order")
            self.paused = raw == "1"
            return
        if kind == "settled":
            # An issued response may legitimately precede acceptance in a live sample.
            fields = raw.partition("|")[2].split()
            need(1 <= self.proofs <= 2 and fields[:2] == ["s1", str(self.proofs)],
                 "link-settlement", True)
        super().feed(kind, stamp, raw, facts, now, extra)

    def expected_pause(self, login, closing):
        return int(self.paused or super().expected_pause(login, closing))

    def terminal(self):
        summary = super().terminal()
        summary.pop("disabled")
        summary.pop("callbackGenerations")
        summary.pop("maxPending")
        summary.update(purpose="private-admin", nativeLogin=bool(self.pilot.login), peerProofs=self.proofs,
                       access=self.access, ownershipScope="s1-transport-disposal")
        return summary


class Recovery:
    """Independent deletion of the sole OS copy, including a partial copy on supervisor death."""
    child = None

    def bind(self, link):
        if self.child is None and service.get(link, 14):
            self.child = win.Owner(service.get(link, 12), service.get(link, 13))
            need(win.filename(self.child._handle) == STAGE/"ConficturaServer.exe", "recovery-image")
            service.put(link, 15, 1)

    def retire(self, parent):
        if parent.poll(3000) is None:
            return False
        if self.child is not None and self.child.poll(3000) is None:
            return False
        try:
            target = files.valid(STAGE/"identity/input")
            if not box.absent(target):
                if not self.child:
                    return False
                owner_world.checked(STAGE, True)
                owner_world.checked(target.parent, True)
                owner_world.checked(target, False)
                target.unlink()
            return box.absent(target)
        except Exception:
            return False

    def close(self):
        if self.child:
            self.child.close()


class Supervision(service.Supervision):
    profile = PROFILE
    operator = "manual-admin"
    stream_type = AdminStream
    clock_type = PlayClock
    inbox_type = PlayInbox
    session_limit = None

    def __init__(self, *args):
        super().__init__(*args)
        self.box = box.Box()
        self.proof = admin_link.Witness(self.tag)
        self.screen = None
        self.surface = admin_window.Window()

    def prepare_maps(self, shared):
        self.box.open()
        pin = lab.research / "Evidence/00/client-assets.json"
        need(fingerprint(pin) == viewer.assets_pin, "map-pin")
        return self.box.maps(shared, json.loads(pin.read_bytes())["copied"])

    def isolate(self):
        self.job.isolation = self.box
        bind_assembly(self.environment, self.meta["compileOnly"])
        self.proof.bind(self.environment)
        need("LW_LOCAL_LINK" not in self.local, "private-link")
        (STAGE/"identity").mkdir()
        for name in ("Data/Logs", "standalone/Data", "standalone/Logs"):
            (STAGE/name).mkdir(exist_ok=True)
        self.box.permit(STAGE, ("_lw", "_local", "visitor", "Data/Logs", "standalone/Data", "standalone/Logs"))

    def bind_provider(self, child):
        sealed_server(self.job, child)
        self.provider = provider_page(child)
        # Acknowledge the exact suspended child before its first instruction.
        link = self.watch.link
        service.put(link, 12, child.key[0])
        service.put(link, 13, child.key[1])
        service.put(link, 14, 1)
        until = win.clock()+1500
        while service.get(link, 15) != 1:
            need(win.clock() < until and self.watch.proc.poll() is None, "recovery-bind")
            time.sleep(.01)

    def drain(self, *args):
        super().drain(*args)
        if self.client and not self.stream.first_exit and not self.stream.pilot.login:
            self.proof.service(self.provider, lab.port, self.job, self.server, self.client, self.box)
            self.stream.proofs = self.proof.count
        if self.stream.pilot.login:
            need(1 <= self.proof.count <= 2, "link-missing")
        if self.stream.configured and self.box.source_id is None:
            need(not self.stream.setup and self.client is None and self.server.poll() is None and
                 service.provider_mark(self.provider, self.server.key) == "returned", "input-stage")
            self.job.audit(False)
            need(service.get(self.watch.link, 15) == 1 and self.watch.proc.poll() is None, "recovery-lost")
            self.box.provision()

    def launch_client(self):
        need(self.box.source_id is not None and self.box.input is not None and self.stream.setup, "native-bind")
        self.box.forget()
        super().launch_client()

    def handoff(self, linked, window):
        state = self.stream
        if not self.client or state.first_exit:
            return
        now = win.clock()
        if not self.ready:
            if self.screen is None:
                need(self.launcher.poll() is None, "launcher-left-early")
            if state.pilot.login and linked == 1:
                need(1 <= self.proof.count <= 2 and self.client.poll() is None, "login-link")
                self.ready = now
                service.send_ready(self.request, self.alive())
            elif not linked and not state.pilot.login and self.screen is None and not self.proof.count:
                # A window is only a cue to the person signing in. No UI
                # inspection during authentication, selection or play.
                try:
                    cue = self.surface.sample(self.client, now, True) and self.surface.cue(self.client)
                except OSError:
                    cue = False
                if cue:
                    self.screen = self.visible = now
                    info = dict(self.alive(), state="game-window",
                                inputRetired=self.box.input is None)
                    files.publish(HOME/"screen.json", dict(body=info, mac=service.sign(info, self.request["key"])))
        handed = self.screen or self.ready
        if handed and self.parent_end is None:
            result = self.launcher.poll()
            if result is not None:
                need(result == 0, "launcher-failed")
                self.parent_end = now
            else:
                need(now-handed < 20000, "launcher-stalled")
        if (self.parent_end and self.ready and not self.continued and linked == 1 and
                state.last-max(self.parent_end, self.ready) > 300000):
            self.continued = [self.parent_end, state.last, self.audit_count, state.model.ordinal]

    def retire(self):
        try:
            if self.box.input is not None:
                self.box.forget()
        finally:
            try:
                if self.provider is not None:
                    self.provider.close()
                    self.provider = None
                super().retire()
            finally:
                self.box.close()
        need(not self.box.bound and self.box.input is None and not STAGE.exists(), "retirement")


def cleared():
    need(not STAGE.exists() and files.endpoint_free() and
         not any((lab.research.parents[1]/"clients").glob("LivingWorld.Admin.*")), "cleanup-outstanding")
    box.generation()
    owner_world.inventory(owner_world.SOURCE, True)
    print("Private stage and asset mirror absent. Port free. 11 original fingerprints and account metadata match.")


def launch(review):
    need(len(review) == 64 and review == fingerprint(files.valid(REVIEW)) and not HOME.exists()
         and not c.windll.shell32.IsUserAnAdmin(), "launch-seal")
    request = dict(review=review, tag=os.urandom(16).hex(), key=os.urandom(32).hex(), launcher=list(win.self_id()))
    worker = service.child(["_own"], request)
    request["supervisor"] = [worker.pid, win.birth(int(worker._handle))]
    while worker.poll() is None:
        if (HOME/"screen.json").is_file():
            notice = service.verify_ready(request, json.loads((HOME/"screen.json").read_bytes()))
            now = win.clock()
            need(notice["inputRetired"] and notice["state"] == "game-window" and
                 0 <= now-notice["at"] < 20000 and len(notice["roles"]) == len(build.ROLES) and
                 worker.poll() is None and not (HOME/"result.json").exists() and
                 win.birth(int(worker._handle)) == notice["supervisor"][1], "screen-stale")
            print("ClassicUO window ready. Manual Admin sign-in. Leave Save Account off.",
                  len(notice["roles"]), "residents. No sign-in countdown.", flush=True)
            return 0
        if (HOME/"ready.json").is_file():
            data = service.verify_ready(request, json.loads((HOME/"ready.json").read_bytes()))
            need(0 <= win.clock()-data["at"] < 20000 and worker.poll() is None and
                 win.birth(int(worker._handle)) == data["supervisor"][1], "stale-handoff")
            print("Local authenticated Admin and selected Owner. Temporary residents", data["roles"],
                  "Type [TestClose then exit ClassicUO. No save or reconnect.", flush=True)
            return 0
        time.sleep(.1)
    print("Local visit stopped before handoff. Check the bounded status.", flush=True)
    return 1


def main(args):
    need(sys.dont_write_bytecode and __debug__ and sys.maxsize == 2**63-1 and
         HERE.parent == lab.here and HERE.parents[2] == lab.root, "private-location")
    select()
    if args == ["prepare"]:
        # Reserve a separate invisible build console, not the user's or the caller's.
        # Each native operation owns its own deadline and finally block. Never
        # kill the cleanup owner halfway through revoking a private grant.
        worker = subprocess.run([sys.executable, "-B", HERE, "_prepare"], cwd=lab.root,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)
        print(worker.stdout.decode(errors="replace")[-3600:], flush=True)
        return worker.returncode
    elif args == ["_prepare"]:
        dedicated_console()
        files.prepare(PROFILE)
    elif args == ["_own"]:
        return 0 if service.supervise(json.loads(sys.stdin.buffer.read(2048)), Supervision) else 1
    elif args == ["_watch"]:
        service.guardian(json.loads(sys.stdin.buffer.read(2048)), Recovery())
    elif args == ["status"]:
        return service.main(args)
    elif len(args) == 2 and args[0] == "admin":
        return launch(args[1])
    elif args == ["verify-closed"]:
        cleared()
    else:
        raise SystemExit("Use prepare, admin <approved-review>, status or verify-closed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
