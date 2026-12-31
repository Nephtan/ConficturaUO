"""Exclusive private staging, immutable run inputs and rollback-free output accounting."""
from contextlib import contextmanager
import base64
import ctypes as c
import gzip
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import secrets
import shutil
import stat
import subprocess
import zlib

import lab
import observer_build as build
import observer_policy as policy
import observer_win as win
import viewer
import owner_world
from observer_records import Journal, digest, encode, fingerprint, need, read_record

# Static name prevents simultaneous staging by the historical lab's own exclusion.
STAGE = lab.scratch / "run-owner-w03"
SLOT = lab.scratch / "observer-w03"
REVIEW = lab.scratch / "owner-w03.review.json"
CLIENT = STAGE / "standalone"
CONFIG = STAGE / "visitor" / "settings.json"
SOURCES = ("lab.py", "machine.py", "register.py", "settings.py", "viewer.py", "connection_lifetime.py",
           "handle_lifetime.py", "WatchBritain.cs.txt", "VisitorSettings.ps1", "ObserverStation.cs.txt",
           "ObserverCore.cs.txt", "ObserverEnvelope.cs.txt", "ObserverCompiler.cs.txt", "observer_build.py", "observer_files.py",
           "observer_records.py", "observer_win.py", "observer.py", "observer_policy.py", "check_observer.py",
           "owner_world.py", "OwnerVisit.cs.txt", "Slots.cs.txt", "check_owner_world.py")


def valid(path):
    need(path.resolve() == path and path.is_relative_to(lab.scratch), "path")
    return path


def publish(path, value):
    valid(path)
    data = encode(value)
    need(len(data) <= 65536, "status-size")
    tmp = valid(path.with_name(path.name+".new"))
    with tmp.open("xb") as stream:
        need(stream.write(data) == len(data), "status-write")
    os.replace(tmp, path)


EVIDENCE = lab.root / "docs/living-world/evidence"
RETIRED_ARCHIVE = "da5a122311402774248f7c636a380be1c2ae2c384e9bf82b400bb0363793c9c7"


def verified_oldest():
    """Only the oldest remaining, fully archived, server-only record is eligible for scratch reuse."""
    old = valid(lab.scratch/"observer-o11e")
    review = valid(lab.scratch/"britain-o11e.review.json")
    archive = EVIDENCE/"observer-o11e.json.gz"
    need(archive.resolve() == archive and archive.stat().st_size == 15076 and
         lab.git("ls-files", "--", archive.relative_to(lab.root).as_posix()) ==
         archive.relative_to(lab.root).as_posix(), "missing-archive")
    raw = archive.read_bytes()
    need(digest(raw).hex() == RETIRED_ARCHIVE, "archive-digest")
    saved = json.loads(gzip.decompress(raw))
    files = {name: encode(value) for name, value in saved["files"].items()}
    files["telemetry"] = zlib.decompress(base64.b64decode(saved["telemetry"], validate=True))
    need(review.stat().st_size == len(files[review.name]) and files.pop(review.name) == review.read_bytes() and
         set(files) == {"assigned.json", "telemetry", "sealed.json", "status.json", "result.json"} and
         {f.name for f in old.iterdir()} == set(files), "retirement-inventory")
    need(inventory(old) == {Path(k): len(v) for k, v in files.items()} and
         all(valid(old/name).read_bytes() == data for name, data in files.items()), "retirement-bytes")
    terminal = saved["terminal"]
    assigned, sealed, final = (saved["files"][k+".json"] for k in ("assigned", "sealed", "result"))
    need(assigned["review"] == terminal["review"] == fingerprint(review) and
         assigned["session"] == sealed["session"] == final["session"] and
         sealed["size"] == final["size"] == Journal.SIZE and sealed["sizes"] == final["sizes"] == {"health": 1, "terminal": 1}
         and sealed["digest"] == final["digest"] == fingerprint(old/"telemetry") and
         read_record(old/"telemetry", sealed["session"], "terminal", 0) == terminal and
         assigned["operator"] == final["reason"] == terminal["reason"] == "startup-only" and
         not final["qualified"] and terminal["forced"] and terminal["client"] is terminal["login"] is None and
         terminal["counts"] == 1 and read_record(old/"telemetry", sealed["session"], "health", 0)[0][0] == 0 and
         all(terminal["cleanup"][key] for key in ("owned_processes_gone", "port_free", "secrets_removed",
                                                "stage_removed")), "retirement-seal")
    return old, files


def slots(*, claim=False):
    """Called under the lab lock. Preparation only inspects. Admission checks again after review."""
    occupied = set(lab.scratch.glob("observer-*"))
    assignment = REVIEW.name.removesuffix(".review.json")+".assigned.json"
    need(not (EVIDENCE/(SLOT.name+".json.gz")).exists() and
         not valid(lab.scratch/assignment).exists(), "spent-slot")
    if SLOT.name == "observer-w03":
        need(occupied == {lab.scratch/("observer-"+suffix) for suffix in ("o11e", "o11f", "w01", "w02")} and
             SLOT == lab.scratch/"observer-w03" and STAGE == lab.scratch/"run-owner-w03" and
             REVIEW == lab.scratch/"owner-w03.review.json" and not SLOT.exists(), "retirement-set")
        retained = valid(lab.scratch/"britain-o11e.assigned.json")
        need(not retained.exists(), "retirement-used")
        old, files = verified_oldest()
        if not claim:
            return
        # Retain the original registration beside the immutable review. Only remove exact
        # redundant working copies. Any interruption leaves admission closed.
        valid(old/"assigned.json").rename(retained)
        need(retained.read_bytes() == files["assigned.json"], "retirement-assignment")
        for name in ("status.json", "result.json", "sealed.json", "telemetry"):
            item = valid(old/name)
            need(item.stat().st_nlink == 1 and item.read_bytes() == files[name], "retirement-race")
            item.unlink()
        old.rmdir()
        occupied = set(lab.scratch.glob("observer-*"))
    need(len(occupied) < 4, "slot-limit")


@contextmanager
def exclusive(*, fresh=False, profile=None):
    lab.preflight()
    build.fixed()
    need(not lab.git("status", "--porcelain") and os.name == "nt" and __debug__ and
         not c.windll.shell32.IsUserAnAdmin(), "ordinary-clean-checkout")
    with valid(lab.scratch/"guard").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        others = set(lab.scratch.glob("run-*"))
        need(others == (set() if fresh else {STAGE}) and not list(lab.root.glob("lwtmp*")), "active-stage")
        need(not valid(SLOT).exists() and valid(REVIEW).is_file() != fresh, "already-used-or-incomplete")
        (profile.slots if profile else slots)()
        lab.stage = valid(STAGE)
        runs = [p for p in (lab.research/"Runs").iterdir() if p.name != "Clients"]
        need(sum((p/"ConficturaServer.exe").exists() for p in runs) < 2, "stage-limit")
        size = lab.usage(runs + [p for p in lab.scratch.iterdir() if p != STAGE and p.is_dir()])
        size += sum(p.stat().st_size for p in lab.scratch.iterdir() if p.is_file())
        need(size+1600*lab.MiB < 4*lab.GiB, "setup-reserve")
        yield size


def inventory(base):
    files = {}
    for directory, folders, names in os.walk(base, onerror=raise_io):
        for name in folders + names:
            path = Path(directory)/name
            state = path.lstat()
            need(not state.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, "reparse")
            if stat.S_ISREG(state.st_mode):
                need(state.st_nlink == 1, "nonprivate-stage")
                files[path.relative_to(base)] = state.st_size
    return files


def raise_io(error):
    raise error


def image():
    files = inventory(STAGE)
    summary = hashlib.sha256()
    for relative in sorted(files):
        summary.update(encode([relative.as_posix(), files[relative], fingerprint(STAGE/relative)]))
    return files, dict(count=len(files), size=sum(files.values()), sha256=summary.hexdigest())


def source():
    return {name: fingerprint(lab.here/name) for name in SOURCES}


def engine():
    original = lab.research.parents[1] / "clients/player"
    base = lab.research / "Evidence/00"
    pin = base / "player-client.json"
    maps = base / "client-assets.json"
    need(fingerprint(pin) == viewer.engine_pin and fingerprint(maps) == viewer.assets_pin, "client-manifest")
    engine, assets = json.loads(pin.read_bytes()), json.loads(maps.read_bytes())
    files = engine["files"]
    need(engine["role"] == "player" and len(files) == 270 and len(assets["copied"]) == 282 and
         not engine["plugins"] and not engine["originalProfilesCopied"], "engine")
    for relative, expected in files.items():
        src = viewer.inspect(lab, original / relative, original)
        dst = viewer.inspect(lab, CLIENT / relative, CLIENT)
        dst.parent.mkdir(exist_ok=True, parents=True)
        with src.open("rb") as incoming, dst.open("xb") as out:
            shutil.copyfileobj(incoming, out)
        need(fingerprint(dst) == expected, "client-copy")
    for name, entry in assets["comparison"].items():
        need(entry["authoritative"] == assets["copied"][name] ==
             fingerprint(lab.safe(STAGE / "Data/Files" / name)), "map-pin")
    return dict(client=viewer.engine_pin, exe=files["ClassicUO.exe"], files=len(files),
                shared=viewer.assets_pin, count=len(assets["copied"]), paired=len(assets["comparison"]))


def remove_private():
    need(valid(STAGE).is_dir() and STAGE.parent == lab.scratch and STAGE.name == "run-owner-w03",
         "cleanup-path")
    # Reject substituted directories, links, and shared files before touching any content.
    inventory(STAGE)
    shutil.rmtree(STAGE)
    need(not STAGE.exists(), "cleanup-failed")


def prepare(profile=None):
    with exclusive(fresh=True, profile=profile) as other:
        drivers = source()
        if profile:
            profile.private(STAGE)
        else:
            STAGE.mkdir()
        try:
            meta = build.prepare(profile.build if profile else None)
            if profile:
                meta["compileOnly"] = profile.compile_check(meta)
            meta["world"] = owner_world.stage()
            if profile:
                meta["world"].update(temporaryResidents=len(profile.build.ROLES),
                                     roster=list(profile.build.ROLES))
            meta["engine"] = engine()
            files, meta["staged"] = image()
            need(len(files) > 6771 and meta["staged"]["size"] < 1600*lab.MiB, "stage-volume")
            need(source() == drivers and meta["source"] == lab.git("rev-parse", "HEAD") and
                 not lab.git("status", "--porcelain"), "source-moved")
            meta["drivers"] = drivers
            meta["setup"] = other
            with REVIEW.open("xb") as stream:
                stream.write(encode(meta))
            print("Review input", fingerprint(REVIEW), meta["source"], meta["staged"],
                  meta["exe"], meta["registryProof"]["inputs"], flush=True)
        except BaseException:
            if not REVIEW.exists():
                (profile.remove_private if profile else remove_private)()
            raise


def check_manifest(expected):
    need(fingerprint(REVIEW) == expected, "review-hash")
    meta = json.loads(REVIEW.read_bytes())
    need(meta["drivers"] == source() and meta["source"] == lab.git("rev-parse", "HEAD")
         and meta["dataTree"] == build.TREE and meta["buildTool"] == lab.sha(lab.MSBUILD)
         and meta["scriptCheck"]["compiler"] == lab.sha(build.COMPILER) == build.COMPILER_PIN, "review-build")
    files, summary = image()
    need(summary == meta["staged"] and lab.sha(STAGE/"ConficturaServer.exe") == meta["exe"]
         and lab.sha(CLIENT/"ClassicUO.exe") == meta["engine"]["exe"], "review-stage")
    owner_world.check_copy(STAGE/"Saves", owner_world.inventory(owner_world.SOURCE, True))
    return meta, files


def credentials(tag, mask, assets):
    server = lab.environment(STAGE)
    login, phrase = "lw-"+secrets.token_hex(8), secrets.token_hex(12)
    server.update(LW_VISIT=tag, LW_ROOT=str(STAGE), LW_PORT=str(lab.port), LW_INDEX="0", LW_MASK=str(mask),
                  LW_SAVE="0", LW_LOCKED="1", LW_STERILE="0", LW_ARCH="x86", SF_NAME_player=login,
                  LW_VISIT_SECRET=phrase)
    if win.SERVER_ONLY:
        return server, {}
    folder = CONFIG.parent
    folder.mkdir()
    profile = folder/"Data/Profiles"
    profile.mkdir(parents=True)
    local = lab.environment(folder)
    shell = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    proc = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(lab.here/"VisitorSettings.ps1")],
                          cwd=CLIENT, env=dict(local, LW_VISIT_SECRET=phrase), stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    need(proc.returncode == 0 and 0 < len(proc.stdout) < 500, "profile")
    data = dict(username=login, password=proc.stdout.decode("ascii").strip(), ip="127.0.0.1", port=lab.port,
                ignore_relay_ip=True, ultimaonlinedirectory=str(assets), profilespath=str(profile),
                clientversion="7.0.15.1", lang="IVL", lastservernum=1,
                last_server_name="Confictura: Legend & Adventure", fps=45, screen_scale=1,
                window_position={"X": 20, "Y": 26}, window_size={"X": 960, "Y": 760},
                is_win_maximized=False, saveaccount=False, autologin=True, reconnect=False,
                reconnect_time=1, login_music=False, login_music_volume=0, fixed_time_step=True,
                run_mouse_in_separate_thread=True, force_driver=0, use_verdata=False, maps_layouts=None,
                encryption=0, plugins=[], files_override=None)
    with valid(CONFIG).open("xb") as out:
        out.write(encode(data))
    return server, local


def private_client():
    cmd = [CLIENT/"ClassicUO.exe", "-ip", "127.0.0.1", "-port", str(lab.port),
           "-settings", CONFIG, "-skiploginscreen"]
    return cmd


def endpoint_free():
    return win.peers({}, lab.port, idle=True) == []


class Volumes:
    def __init__(self, other, files):
        self.base, self.other, self.start = files, other, sum(files.values())
        self.watch = win.Changes(STAGE)
        self.outputs = {}
        self.high = 0
        self.core = 0
        self.low = None
        self.changed = False
        self.seen = 0

    def change(self, relative):
        # Never read a file's content or keep its name in the receipt.
        parts = {s.casefold() for s in relative.parts}
        need(not parts.intersection({"saves", "backups", "accounts.xml", "profiles.xml"}) or
             (STAGE/relative).is_dir(), "durable-write", True)
        need(relative not in self.base, "input-mutation", True)
        path = STAGE/relative
        try:
            state = path.lstat()
        except FileNotFoundError:
            self.outputs.pop(relative, None)
            return
        need(not state.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, "stage-link")
        if stat.S_ISREG(state.st_mode):
            need(state.st_nlink == 1, "output-linked")
            self.outputs[relative] = state.st_size
            need(len(self.outputs) <= 4096, "incidental-overflow")

    def sample(self):
        pending = self.watch.take()
        for relative in pending:
            self.change(relative)
        # Windows can defer the last size notification until a handle is closed.
        # Bound the dynamic set separately, including logs, viewer profiles and compiler output.
        for relative in set(self.outputs)-pending:
            self.change(relative)
        hot = sum(self.outputs.values()) + sum(f.stat().st_size for f in SLOT.iterdir() if f.is_file())
        self.high = max(self.high, hot)
        mem = lab.memory()
        numbers = [mem[1], mem[3], shutil.disk_usage(lab.research).free, shutil.disk_usage(lab.root).free]
        self.low = numbers if self.low is None else list(map(min, numbers, self.low))
        verdict = policy.reserves(*numbers, self.start+self.other+hot, hot)
        need(verdict.state == policy.State.NORMAL, "reserve-"+"-".join(verdict.why),
             verdict.state == policy.State.UNHEALTHY)
        self.seen += 1
        return hot

    def close(self):
        self.watch.close()
