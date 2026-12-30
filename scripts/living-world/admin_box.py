"""OS boundary for one private local shard. No capability or network exception is requested."""
import ctypes as c
import os
from pathlib import Path
import secrets
import shutil
import subprocess

import lab
import observer_files as files
from observer_records import need
import observer_win as win
from observer_win import bind, check, H, P, D, w, B
import owner_world

ENV = c.WinDLL("userenv", use_last_error=True)
ADV = c.WinDLL("advapi32", use_last_error=True)
create = bind(ENV, "CreateAppContainerProfile", c.c_long, w.LPCWSTR, w.LPCWSTR, w.LPCWSTR, P, D, P)
drop = bind(ENV, "DeleteAppContainerProfile", c.c_long, w.LPCWSTR)
sid_string = bind(ADV, "ConvertSidToStringSidW", B, P, P)
free_sid = bind(ADV, "FreeSid", P, P)
free_string = bind(win.K, "LocalFree", P, P)
access = bind(ADV, "OpenProcessToken", B, H, D, P)
read = bind(ADV, "GetTokenInformation", B, H, D, P, D, P)
same = bind(ADV, "EqualSid", B, P, P)
copy = bind(win.K, "CopyFileW", B, w.LPCWSTR, w.LPCWSTR, B)
hold = bind(win.K, "CreateFileW", H, w.LPCWSTR, D, D, P, D, D, H)
ORIGINAL = owner_world.SOURCE / "Accounts/accounts.xml"
STAMP = (599760, 1798076479597051000)
ASSET_BYTES = 2811241389


def descriptor(sid):
    ptr = w.LPWSTR()
    check(sid_string(sid, c.byref(ptr)))
    try:
        return "*" + ptr.value
    finally:
        free_string(ptr)


def info(handle, kind):
    token, size = H(), D()
    check(access(handle, 8, c.byref(token)))
    try:
        data = c.create_string_buffer(4096)
        check(read(token, kind, data, c.sizeof(data), c.byref(size)))
        return data
    finally:
        check(win.close_handle(token))


def acl(path, *options):
    need(path.exists() and path.resolve() == path, "acl-root")
    tool = Path(os.environ["SystemRoot"])/"System32/icacls.exe"
    status = subprocess.run([str(tool), str(path), *options, "/Q"], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    need(status.returncode == 0, "acl")


def private(folder):
    # Applied to the new empty directory BEFORE any data is written.
    need(folder.parent.resolve() == folder.parent and not os.path.lexists(folder), "fresh-directory")
    folder.mkdir()
    current = info(H(-1), 1)
    principal = descriptor(P.from_buffer(current))
    need(principal.startswith("*S-1-5-21-") and not any(folder.iterdir()), "private-user")
    acl(folder, "/inheritance:r", "/grant:r", principal+":(OI)(CI)F", "*S-1-5-18:(OI)(CI)F")


def generation():
    owner_world.checked(ORIGINAL.parent, True)
    stat = owner_world.checked(ORIGINAL, False)
    need((stat.st_size, stat.st_mtime_ns) == STAMP, "account-generation")
    return stat.st_ino


def absent(path):
    # A denied metadata query is not evidence of retirement.
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


class Capabilities(c.Structure):
    _fields_ = [("sid", P), ("caps", P), ("count", D), ("reserved", D)]


class Box:
    compile_only = False
    source_build = False
    def __init__(self):
        self.name = "LivingWorld.Admin." + secrets.token_hex(12)
        self.sid = P()
        self.bound = False
        self.label = self.source_id = self.input = self.assets = None
        self.block_children = D(1)

    def open(self):
        need(not self.bound and not self.sid.value, "profile-reuse")
        status = create(self.name, self.name, self.name, None, 0, c.byref(self.sid))
        need(status == 0 and bool(self.sid.value), "container-create")
        self.bound = True
        self.label = descriptor(self.sid)
        need(self.label.startswith("*S-1-15-2-"), "package-sid")
        self.caps = Capabilities(self.sid, None, 0, 0)

    def count(self, role):
        return 1 if role == "server" and self.source_build and self.compile_only else 2

    def attributes(self, storage, role):
        check(win.put_attr(storage, 0, 0x20009, c.byref(self.caps), c.sizeof(self.caps), None, None))
        if self.count(role) == 2:
            check(win.put_attr(storage, 0, 0x2000E, c.byref(self.block_children), c.sizeof(D), None, None))

    def verify(self, process):
        meta = info(process, 31)
        need(D.from_buffer(info(process, 29)).value == 1 and same(self.sid, P.from_buffer(meta)) and
             D.from_buffer(info(process, 30)).value == 0, "appcontainer-token")

    def maps(self, shared, expected):
        # No ACL changes on the toolbox, its shared game files, or either original tree.
        # A separate immutable mirror has exactly the existing 282 public game assets.
        parent = lab.research.parents[1] / "clients"
        root = parent / self.name
        need(shared == lab.research/"Runs/Clients/Files" and parent.resolve() == parent and
             shutil.disk_usage(parent).free > 102*lab.GiB + ASSET_BYTES and len(expected) == 282, "maps-reserve")
        private(root)
        self.assets = root
        for name, digest in expected.items():
            src, dest = shared/name, root/name
            need(dest.is_relative_to(root) and dest == dest.resolve() and src == src.resolve(), "asset-path")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with src.open("rb") as reader, dest.open("xb") as writer:
                shutil.copyfileobj(reader, writer, 2**20)
            need(lab.sha(dest) == digest, "asset-mirror")
        size = files.inventory(root)
        need(sum(size.values()) == ASSET_BYTES and len(size) == 282, "maps-volume")
        acl(root, "/grant:r", self.label+":(OI)(CI)RX")
        return root

    def permit(self, stage, writable):
        need(stage == files.STAGE and stage.parent == lab.scratch, "private-stage")
        acl(stage, "/grant:r", self.label+":(OI)(CI)RX")
        for sub in writable:
            path = stage/sub
            need(path.is_relative_to(stage) and path.is_dir() and path.resolve() == path, "write-scope")
            acl(path, "/setintegritylevel", "(OI)(CI)L")
            acl(path, "/grant:r", self.label+":(OI)(CI)M")

    def provision(self):
        # Called only after the isolated service has verified and configured. No host
        # code opens an input stream, hashes or decodes the identity file. No client yet.
        need(self.bound and self.input is None and self.source_id is None, "input-reuse")
        target = files.valid(files.STAGE / "identity/input")
        need(absent(target) and not any(target.parent.iterdir()), "existing-input")
        self.source_id = generation()
        check(copy(str(ORIGINAL), str(target), True))
        acl(target, "/reset")
        state = owner_world.checked(target, False)
        need(state.st_size == STAMP[0] and generation() == self.source_id, "input-copy")
        raw = hold(str(target), 0x80010000, 5, None, 3, 0x04000000 | 0x00200000, None)
        if raw in (None, H(-1).value):
            raise c.WinError(c.get_last_error())
        self.input = raw
        with files.valid(files.STAGE / "_lw/provisioned").open("xb") as out:
            out.write(b"1")

    def forget(self):
        if self.input is not None:
            check(win.close_handle(self.input))
            self.input = None
        need(absent(files.valid(files.STAGE/"identity/input")), "input-not-retired")

    def close(self):
        try:
            if self.input is not None:
                self.forget()
        finally:
            try:
                if self.assets is not None:
                    root = self.assets
                    need(root == lab.research.parents[1]/"clients"/self.name and
                         root.resolve() == root and root.name.startswith("LivingWorld.Admin."), "maps-retire")
                    files.inventory(root)
                    shutil.rmtree(root)
                    need(not root.exists(), "maps-present")
            finally:
                if self.bound:
                    free_sid(self.sid)
                    need(drop(self.name) == 0, "profile-cleanup")
                    self.bound = False
