"""A private, local continuation store for one evolving LivingWorld shard.

No installers, sockets, logins or scheduled tasks. Do not put these data in source control.
"""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as win
from hashlib import sha256
import json
import msvcrt
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import uuid
import xml.etree.ElementTree as ET
import zlib

import lab
import check_backup_package as package
import check_backup_slot as strict

ROOT = lab.research / "LivingWorld"
OBJECTS = ROOT / "objects"
ACTIVE = ROOT / "CURRENT"
RULES = ("Bends", "BuilderPlots", "Commerce", "Crafters", "HomeQuotas", "Places", "Population",
         "Routines", "Settlements")
AREAS = ("Saves", "ShardfolkState", "Info", "Backups", "Data/Shardfolk")
LABELS = ("Most Recent", "Second Backup", "Third Backup", "Fourth Backup", "Fifth Backup", "Sixth Backup")
LIMIT = 256*lab.MiB
# Only the logged-on owner and LocalSystem have access to the private root.
ACL = r"""
$ErrorActionPreference = 'Stop'
$p = 'D:\ConficturaUOTestTools\Research\Shardfolk\LivingWorld'
$me = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$sys = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18')
$d = Get-Acl -LiteralPath $p
$entries = $d.GetAccessRules($true,$true,[System.Security.Principal.SecurityIdentifier])
if (!$d.AreAccessRulesProtected -or !$d.GetOwner([System.Security.Principal.SecurityIdentifier]).Equals($me) -or
    $entries.Count -ne 2 -or @($entries.IdentityReference.Value | Sort-Object -Unique).Count -ne 2) {exit 2}
foreach ($e in $entries) {
    if ($e.IsInherited -or $e.IdentityReference -notin ($me,$sys) -or $e.AccessControlType -ne 'Allow' -or
        $e.FileSystemRights -ne 'FullControl' -or [int]$e.InheritanceFlags -ne 3 -or [int]$e.PropagationFlags -ne 0) {exit 3}
}
"""

class Refusal(RuntimeError):
    pass


def need(test, reason):
    if not test:
        raise Refusal(reason)


def sha(data):
    return sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")


def checked(path, directory=False):
    s = path.lstat()
    need(not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and path.resolve()==path and
         (stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode) and s.st_nlink==1), "linked-path")
    return s


def present(path):
    try:
        checked(path)
        return True
    except FileNotFoundError:
        return False


def secure():
    need(__debug__ and ROOT==Path(r"D:\ConficturaUOTestTools\Research\Shardfolk\LivingWorld")
         and Path.cwd()==lab.root, "scope")
    checked(ROOT, True)
    lab.space()
    result = subprocess.run([lab.pwsh, "-NonInteractive", "-NoProfile", "-Command", ACL], timeout=15,
                            capture_output=True, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    need(result.returncode==0, "protected-root")


@contextmanager
def exclusive():
    secure()
    path = ROOT/"guard"
    exists = present(path)
    with path.open("r+b" if exists else "x+b") as handle:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        checked(path)
        OBJECTS.mkdir(exist_ok=True)
        checked(OBJECTS, True)
        yield


def valid_name(key):
    path = PureWindowsPath(key)
    need(":" not in key and path.as_posix()==key and not path.anchor and path.parts and ".." not in path.parts
         and all(not os.path.isreserved(p) for p in path.parts), "relative-name")


def stamp(path):
    item = checked(path)
    need(item.st_size<=LIMIT and item.st_ino, "object-bounds")
    return (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)


def scan(stage):
    checked(stage, True)
    dirs, files, names = set(), {}, set()

    def add(path):
        key = path.relative_to(stage).as_posix()
        valid_name(key)
        need(key.casefold() not in names, "case-alias")
        names.add(key.casefold())
        return key

    def visit(path):
        checked(path, True)
        dirs.add(add(path))
        for p in path.iterdir():
            if stat.S_ISDIR(p.lstat().st_mode):
                visit(p)
            else:
                files[add(p)] = stamp(p)

    for key in AREAS:
        visit(stage/key)
    return sorted(dirs),files


# An observation never denies delete/rename or write sharing to a native writer.
kernel = ct.WinDLL("kernel32",use_last_error=True)
create = kernel.CreateFileW
create.argtypes = [win.LPCWSTR, win.DWORD, win.DWORD, win.LPVOID, win.DWORD, win.DWORD, win.HANDLE]
create.restype = win.HANDLE
close = kernel.CloseHandle
close.argtypes = [win.HANDLE]
close.restype = win.BOOL


def observe(path, before=None):
    first = stamp(path)
    need(before is None or first==before, "new-source")
    raw = create(str(path),0x80000000,7,None,3,0x00200000,None)
    if raw==ct.c_void_p(-1).value:
        raise ct.WinError(ct.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(raw,os.O_RDONLY|os.O_BINARY|os.O_NOINHERIT)
    except BaseException:
        close(raw)
        raise
    with os.fdopen(fd,"rb") as f:
        data = f.read(first[2]+1)
    need(len(data)==first[2] and stamp(path)==first, "moving-source")
    return data


def fresh(path, data, replace=False):
    checked(path.parent, True)
    exists = present(path)
    need(not exists or (replace and path==ACTIVE), "occupied")
    temp = path.parent/("writing-"+uuid.uuid4().hex)
    with temp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    need(checked(temp).st_size==len(data) and temp.read_bytes()==data, "durability")
    if replace and exists:
        os.replace(temp,path)
    else:
        temp.rename(path)


def blob(digest):
    need(bool(re.fullmatch("[a-f0-9]{64}",digest)), "object-key")
    return OBJECTS/(digest+".z")


def unpack(digest):
    src = blob(digest)
    need(0<checked(src).st_size<=LIMIT+lab.MiB, "object-size")
    d = zlib.decompressobj()
    raw = d.decompress(src.read_bytes(),LIMIT+1)
    need(d.eof and not d.unused_data and len(raw)<=LIMIT and sha(raw)==digest, "object-changed")
    return raw


def put(data):
    digest = sha(data)
    p = blob(digest)
    if not present(p):
        fresh(p,zlib.compress(data,1))
    need(unpack(digest)==data, "object-recheck")
    return digest


def subset(files,prefix):
    prefix += "/"
    return {key[len(prefix):]:value for key,value in files.items() if key.startswith(prefix)}


def parents(files):
    ancestors = set()
    for name in files:
        valid_name(name)
        while "/" in name:
            name = name.rsplit("/",1)[0]
            ancestors.add(name)
    return ancestors-{"Data"}


def validate(cut):
    """Validate the entire native chain, including pins generated at the next write."""
    files, dirs = cut["files"],cut["dirs"]
    need(len(files)==len({p.casefold() for p in files}) and
         all(re.fullmatch("[0-9a-f]{64}",v) for v in files.values()), "file-record")
    need(set(k.split("/")[0] for k in files)=={"Info","Data","Backups","Saves","ShardfolkState"}, "root")
    need(set(subset(files,"Data"))=={"Shardfolk/"+s+".cfg" for s in RULES}, "population-settings")
    info = {k for k in files if k.startswith("Info/")}
    need(strict.BASE<=info<=strict.INFO, "active-settings")
    extra = {"Info/Articles","Info/Custom"}
    layout = parents(files)
    number = cut["number"]
    marks = cut["marks"]
    need(number>=8 and len(marks)==number and all(
        len(r)==3 and re.fullmatch("%016d-[0-9a-f]{32}"%n,r[0]) and re.fullmatch("[0-9a-f]{64}",r[1])
        and (r[2]=="-" if n==1 else re.fullmatch("[0-9a-f]{64}",r[2]))
        for n,r in enumerate(marks,1)), "marks")
    active = {k:v for k,v in files.items() if k.startswith(("Saves/","ShardfolkState/"))}
    keys = package.verify(active,marks[-1][1],marks[-2][1])
    need(len(active)==66 and keys==[r[0] for r in marks[:-3:-1]], "native-chain")
    backup = subset(files,"Backups")
    family = {v.split("/")[0] for v in backup}
    other = family-{"Paired","PairedPins"}
    need(len(other)==1 and re.fullmatch("Unpaired-[0-9a-f]{32}",next(iter(other))), "legacy")
    legacy = "Backups/"+next(iter(other))
    kept = subset(files,legacy)
    need(strict.BASE<=kept.keys() and subset(kept,"Saves")==cut["legacy"] and len(cut["legacy"])==11 and
         set(kept)=={"Saves/"+k for k in cut["legacy"]}|{k for k in kept if k in strict.INFO}, "legacy-copy")
    extra.update((legacy+"/Info/Articles",legacy+"/Info/Custom"))
    slots = subset(backup,"Paired")
    names = {p.split("/")[0] for p in slots}
    pins = subset(backup,"PairedPins")
    need(len(names)==len(pins)==6 and len(cut["world"])==32, "retention")
    for i,label in enumerate(LABELS,1):
        name, = [n for n in names if n.startswith(label+" (")]
        need(re.fullmatch(re.escape(label)+r" \(\d{1,2}-\d{1,2}-\d{4} \d{1,2}-\d\d-\d\d\)",name),"label")
        slot = subset(slots,name)
        h,p = marks[-1-i],marks[-2-i]
        receipt = marks[-i][2]
        key = cut["world"]+"-"+h[0]+".txt"
        need(pins.get(key)==receipt, "independent-receipt")
        actual, ancillary = strict.paired(slot,h[1],p[1],world=cut["world"],receipt_sha256=receipt)
        need(actual==[h[0],p[0]] and set(ancillary)<=strict.INFO, "backup-order")
        layout.update("Backups/Paired/"+name+"/"+path for path in ("Info/Articles","Info/Custom"))
    need(dirs==sorted(set(dirs)) and layout<=set(dirs)<=layout|extra, "directory-layout")
    return active


def profiles(cut):
    """Bind stored resident profiles to the world and their native generation."""
    seen = {}
    for path,digest in cut["files"].items():
        if not path.endswith("/profiles.xml"):
            continue
        key = path.split("/")[-2]
        if key in seen:
            need(seen[key]==digest,"profile-collision")
            continue
        raw = unpack(digest)
        need(len(raw)<=64*lab.MiB and b"<!DOCTYPE" not in raw and b"\0" not in raw, "profile-format")
        root = ET.fromstring(raw.decode("utf-8-sig"))
        identity = {"Version":"0", "Sequence":str(int(key[:16])), "WorldKey":cut["world"], "Generation":key[17:]}
        need(root.tag=="ResidentState" and all(len(root.findall(k))==1 and root.findtext(k)==v
             for k,v in identity.items()), "profile-identity")
        seen[key] = digest
    need(sorted(seen)==[r[0] for r in cut["marks"][-8:]], "profile-chain")


def lineage(cut):
    """Require an unambiguous latest committed cut. Never guess after a lost pointer."""
    ordered = sorted(p.name for p in ROOT.glob("cut-*.json"))
    if cut is None:
        need(not ordered,"missing-current")
        return
    while True:
        need(ordered and ordered.pop()==name(cut), "unresolved-checkpoint")
        if not ordered:
            need(cut["parent"] is None,"missing-checkpoint")
            return
        key = ordered[-1]
        need(key==cut["parent"] and re.fullmatch(r"cut-\d{16}-[a-f0-9]{64}\.json",key),"lineage")
        checked(ROOT/key)
        data = (ROOT/key).read_bytes()
        parent = json.loads(data)
        need(name(parent)==key and data==encode(parent),"historical-cut")
        successor(parent,cut)
        cut = parent


def current(full=False):
    if not present(ACTIVE):
        need(not list(ROOT.glob("cut-*.json")), "missing-current")
        return None
    pointer = json.loads(observe(ACTIVE))
    key = pointer["key"]
    need(bool(re.fullmatch(r"cut-\d{16}-[a-f0-9]{64}\.json",key)), "cut-name")
    path = ROOT/key
    checked(path)
    data = path.read_bytes()
    cut = json.loads(data)
    need(key==name(cut) and encode(cut)==data and pointer==dict(key=key), "cut-pin")
    validate(cut)
    if full:
        lineage(cut)
        verify_all(cut)
    return cut


def verify_all(cut):
    for digest in set(cut["files"].values()):
        unpack(digest)
    profiles(cut)


def name(cut):
    return "cut-%016d-%s.json"%(cut["number"],sha(encode(cut)))


def successor(previous,cut):
    if previous is not None:
        def unpaired(record):
            return {k:v for k,v in record["files"].items() if k.startswith("Backups/Unpaired-")}
        need(unpaired(cut)==unpaired(previous),"changed-legacy")
        n = previous["number"]
        need(len(cut["marks"])==cut["number"]>n and cut["parent"]==name(previous) and cut["world"]==previous["world"]
             and previous["marks"]==cut["marks"][:n] and cut["legacy"]==previous["legacy"], "divergence")
    else:
        need(cut["parent"] is None, "wrong-parent")


def publish(cut, previous):
    validate(cut)
    need(previous==current(), "pointer-moved")
    lineage(previous)
    successor(previous,cut)
    verify_all(cut)
    key = name(cut)
    fresh(ROOT/key,encode(cut))
    fresh(ACTIVE,encode(dict(key=key)),replace=True)
    need(current()==cut, "readback")


def describe(cut):
    active = validate(cut)
    return dict(generation=cut["number"], files=len(cut["files"]), canonical=len(active),
                distinct=len(set(cut["files"].values())), backups=6,
                current=sha(encode(active)), checkpoint=sha(encode(cut)))
