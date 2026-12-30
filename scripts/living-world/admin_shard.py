"""One private gameplay visit. User alone signs in via a clean, visible ClassicUO."""
import ctypes as c
import json
import mmap
import os
from pathlib import Path
import shutil
import sys
import time

import admin_box as box
from admin_box import private
import admin_build as build
import lab
import observer as service
import observer_files as files
import observer_win as win
from observer_records import encode, fingerprint, need
import owner_world
import viewer

PROFILE = sys.modules[__name__]
HERE = Path(__file__).resolve()
STAGE = lab.scratch / "run-admin-a01"
HOME = lab.scratch / "admin-a01"
PREPARED = lab.scratch / "admin-a01.review.json"
BUILD = "e817f1306f25e29a0c0006a2c61b4d88ead70b3f"
INPUT = "abd06d01c6c6b087a07726b305ff3410f6f9a41dbdb5da4c28d813c674d2f601"
REVIEW = lab.scratch / "admin-a01-final.review.json"


def select():
    # Fresh Python interpreter per role. No switches or fallbacks in the W03 entry point.
    need(files.STAGE.name == "run-owner-w03" and not win.SERVER_ONLY and
         service.LIMIT == 1800000 and HERE.parent == lab.here, "profile-selection")
    files.STAGE, files.SLOT, files.REVIEW = STAGE, HOME, REVIEW
    files.CLIENT, files.CONFIG = STAGE/"standalone", STAGE/"visitor/settings.json"
    files.SOURCES += ("admin_shard.py", "admin_box.py", "admin_build.py", "AdminAdmission.cs.txt", "check_admin.py")
    service.HOME, service.STAGE, service.SCRIPT = HOME, STAGE, HERE
    service.TRACE, service.STATUS, service.SUMMARY = HOME/"telemetry", HOME/"status.json", HOME/"result.json"


def slots(*, claim=False):
    need(HOME == lab.scratch/"admin-a01" and box.absent(HOME) and
         STAGE == lab.scratch/"run-admin-a01" and REVIEW == lab.scratch/"admin-a01-final.review.json"
         and not (files.EVIDENCE/"admin-a01.json.gz").exists(), "spent-private")
    need(not any((lab.research.parents[1]/"clients").glob("LivingWorld.Admin.*")), "existing-private-mirror")
    need(len(list(lab.scratch.glob("observer-*"))) <= 4, "retained-slots")
    box.generation()
    if claim:
        need(REVIEW.is_file() and STAGE.is_dir(), "unprepared")


def attest():
    # Keep the prepared manifest intact. Only the host supervision and its
    # offline test changed. Bind the new driver pins to the entire original image.
    files.REVIEW = PREPARED
    with files.exclusive(profile=PROFILE):
        need(box.absent(REVIEW) and fingerprint(files.valid(PREPARED)) == INPUT, "preparation")
        original = json.loads(PREPARED.read_bytes())
        revision = lab.git("rev-parse", "HEAD")
        allowed = {"admin_box.py", "check_admin.py", "admin_shard.py"}
        paths = set(lab.git("diff", "--name-only", BUILD, revision).splitlines())
        need(original["source"] == BUILD and original["dataTree"] == build_tree() and
             paths == {"scripts/living-world/"+name for name in allowed}, "host-only")
        drivers = files.source()
        need(drivers.keys() == original["drivers"].keys() and
             {k for k in drivers if drivers[k] != original["drivers"][k]} == allowed, "driver-change")
        baseline, image = files.image()
        need(image == original["staged"] and files.endpoint_free() and
             box.absent(STAGE/"identity") and box.absent(STAGE/"Saves/Accounts") and
             lab.sha(STAGE/"ConficturaServer.exe") == original["exe"] and
             lab.sha(files.CLIENT/"ClassicUO.exe") == original["engine"]["exe"], "rechecked-image")
        owner_world.check_copy(STAGE/"Saves", owner_world.inventory(owner_world.SOURCE, True))
        need(not lab.git("status", "--porcelain") and lab.git("rev-parse", "HEAD") == revision, "checkout")
        with files.valid(REVIEW).open("xb") as out:
            out.write(encode(dict(original, prepared=INPUT, buildRevision=BUILD, drivers=drivers, source=revision)))
        print("Original image verified", image, revision, fingerprint(REVIEW))


def build_tree():
    return lab.git("rev-parse", "HEAD:Data")


def remove_private():
    need(files.valid(STAGE) == lab.scratch/"run-admin-a01" and STAGE.is_dir(), "retire-root")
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


def compile_check(meta):
    """Exercise native -nocache under a separate zero-capability profile before adding any world."""
    need(not (STAGE/"Saves").exists() and not (STAGE/"identity").exists() and
         not files.CLIENT.exists() and files.endpoint_free(), "compile-isolation")
    (STAGE/"Data/Logs").mkdir(exist_ok=True)
    initial = files.inventory(STAGE)
    mask = meta["hostProfile"]["mask"]
    env = environment(STAGE)
    env.update(LW_ROOT=str(STAGE), LW_VISIT=os.urandom(16).hex(), LW_MASK=str(mask))
    scope = box.Box()
    job = win.Job()
    pages = []
    try:
        scope.open()
        scope.compile_only = True
        scope.permit(STAGE, ("_lw", "_local", "Data/Logs"))
        job.isolation = scope
        start = win.clock()
        proc = job.start("server", [STAGE/"ConficturaServer.exe", "-service", "-nocache", "-compileonly"],
                         STAGE, env, mask, before=lambda child: pages.append(provider_page(child)))
        while proc.poll(100) is None:
            try:
                job.audit(True)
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
        output = STAGE/"_lw/Data.bin"
        need(output.is_file() and files.endpoint_free() and not job.members(), "compile-closure")
        return dict(script=lab.sha(output), milliseconds=win.clock()-start, processes=job.total())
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


class AdminStream(owner_world.OwnerStream):
    paused = False

    def feed(self, kind, stamp, raw, facts, now, extra):
        if kind == "operator":
            need(self.pilot.login and not self.first_exit and raw == ("0" if self.paused else "1"), "operator-order")
            self.paused = raw == "1"
            return
        super().feed(kind, stamp, raw, facts, now, extra)

    def expected_pause(self, login, closing):
        return int(self.paused or super().expected_pause(login, closing))

    def terminal(self):
        summary = super().terminal()
        summary.pop("disabled")
        summary.update(purpose="private-admin", nativeLogin=bool(self.pilot.login))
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

    def __init__(self, *args):
        super().__init__(*args)
        self.box = box.Box()
        self.screen = None
        self.gui_start = None

    def prepare_maps(self, shared):
        self.box.open()
        pin = lab.research / "Evidence/00/client-assets.json"
        need(fingerprint(pin) == viewer.assets_pin, "map-pin")
        return self.box.maps(shared, json.loads(pin.read_bytes())["copied"])

    def isolate(self):
        self.job.isolation = self.box
        (STAGE/"identity").mkdir()
        for name in ("Data/Logs", "standalone/Data", "standalone/Logs"):
            (STAGE/name).mkdir(exist_ok=True)
        self.box.permit(STAGE, ("_lw", "_local", "visitor", "Data/Logs", "standalone/Data", "standalone/Logs"))

    def bind_provider(self, child):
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
        if self.client and not self.ready and not self.stream.first_exit:
            now = win.clock()
            if self.screen is None and win.visible(self.client):
                if self.gui_start is None:
                    self.gui_start = now
                if now - self.gui_start >= 1000:
                    self.screen = now
                    info = dict(self.alive(), state="manual-login", inputRetired=self.box.input is None)
                    files.publish(HOME/"screen.json", dict(body=info, mac=service.sign(info, self.request["key"])))
        super().handoff(linked, window)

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
    screen = False
    while worker.poll() is None:
        if not screen and (HOME/"screen.json").is_file():
            notice = service.verify_ready(request, json.loads((HOME/"screen.json").read_bytes()))
            need(notice["inputRetired"] and 0 <= win.clock()-notice["at"] < 20000, "screen-stale")
            screen = True
            print("Responsive manual sign-in window. Admin only. Do not save your password.", flush=True)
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
    if args == ["attest"]:
        attest()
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
        raise SystemExit("Use attest, admin <approved-review>, status or verify-closed.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
