"""Only the isolated server's existing process handle and system-wide commit counters."""
import ctypes as ct
from ctypes import wintypes
from pathlib import Path
import re
import struct
import sys
import zlib

size = ct.c_size_t


class Process(ct.Structure):
    _fields_ = [("cb",wintypes.DWORD),("faults",wintypes.DWORD)] + [
        (name,size) for name in ("peakWorking","working","peakPaged","paged","peakPool","pool",
                                  "page","peakPage","private")]


class System(ct.Structure):
    _fields_ = [("cb",wintypes.DWORD)] + [
        (name,size) for name in ("used","limit","peak","ram","available","cache","kernel",
                                  "paged","pool","pageSize")] + [
        (name,wintypes.DWORD) for name in ("handles","processes","threads")]


def sample(proc):
    api = ct.windll.psapi
    own, host = Process(), System()
    own.cb, host.cb = ct.sizeof(own), ct.sizeof(host)
    ok = api.GetProcessMemoryInfo(wintypes.HANDLE(int(proc._handle)),ct.byref(own),own.cb)
    if not ok:
        if proc.poll() is not None:
            return None
        raise ct.WinError()
    if not api.GetPerformanceInfo(ct.byref(host),host.cb):
        raise ct.WinError()
    tick = ct.c_longlong()
    if not ct.windll.kernel32.QueryPerformanceCounter(ct.byref(tick)):
        raise ct.WinError()
    return [tick.value, own.private, own.page, own.peakPage, own.working, own.peakWorking,
            host.used*host.pageSize,host.limit*host.pageSize,host.available*host.pageSize]


def unpack(data):
    assert re.fullmatch("[A-F0-9]{40,362}", data)
    raw = bytes.fromhex(data)
    offset = 0
    def part(plain):
        nonlocal offset
        length, size = struct.unpack_from(">II", raw, offset)
        offset += 8
        assert length > 4 and size == len(plain)
        block = raw[offset:offset + length - 4]
        assert len(block) == length - 4
        decoder = zlib.decompressobj()
        assert decoder.decompress(block, size + 1) == plain
        assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
        offset += length - 4
    part(b"{ page 0 }{ text 16 16 0 0 }\0")
    assert raw[offset:offset + 4] == b"\0\0\0\1"
    offset += 4
    part(b"\0\6"+"Market".encode("utf-16-be"))
    assert offset == len(raw)


def collect(lab, event, folder):
    proof = lab.safe(folder/"packed.tsv")
    if proof.is_file() and 0 < proof.stat().st_size < 400:
        packed = proof.read_text("ascii")
        unpack(packed)
        event["publicGump"] = packed
    day = lab.safe(folder/"day.tsv")
    if day.is_file() and 0 < day.stat().st_size < 1024:
        lines = day.read_text("utf-8-sig").splitlines()
        if all(re.fullmatch(r"[012]\t[01](?:\t[0-9]{1,8}){11}", x) for x in lines):
            event["daylight"] = lines


def check(arm):
    profile = arm["hostProfile"]
    assert arm["args"]["arch"]==profile["arch"]=="x64" and arm["addressLimit"] is None
    assert (profile["magic"],profile["machine"],profile["platformTarget"]) == (0x20b,0x8664,"x64")
    assert profile["largeAddressAware"] and profile["cpu"]=="six" and len(profile["logical"])==6
    assert profile["build"] == "Release|x64" and profile["selector"] == "native"
    assert arm["dependencies"]["zlib64.dll"] == "1231361c822e0ca31d51fb16f07035fc134eb7cebfbbb420c120a7109ebf5556"
    warm,cold=arm["boots"]
    for boot in (warm,cold):
        assert boot["arch"]=="x64" and boot["addressLimit"] is None
        assert boot["rows"] and all(r["word"]==8 and r["virtual"]>0 and r["private"]>0 for r in boot["rows"])
        assert boot["exe"]==arm["images"]["x64"]["exe"]
        unpack(boot["publicGump"])
        points=boot["commitSamples"]
        # A just-created process can precede its first committed page or working set.
        assert points and all(len(p)==9 and min(p)>=0 and min(p[6:])>0 for p in points)
        assert any(min(p[1:6])>0 for p in points)
        assert all(p[2]<=p[3] and p[4]<=p[5] and p[6]<p[7] for p in points)
        assert all(p[0]<q[0] and p[3]<=q[3] and p[5]<=q[5] for p,q in zip(points,points[1:]))
        assert min(min(r[1],r[3])for r in boot["host"]) >= 2*1024**3
    assert warm["publicGump"]==cold["publicGump"]


def choices(boot, trace):
    # Separately count opportunities and outcomes. A second approach can follow a failed one.
    rows = [list(map(int, line.split("\t"))) for line in boot["daylight"]]
    assert [r[:2] for r in rows] == [[k,i] for k in trace["phases"] for i in (0,1)]
    for k, group, opening, closing, away, dark, day, scan, cap, found, attempts, expired, lost in rows:
        assert 0 <= opening < 1440 and 0 <= closing < 1440
        assert rows[2*k][2:4] == [opening,closing]
        if k:
            assert rows[2*k-1][3] == opening
        granted, steps, visits, quiet = trace["totals"][k,group][4:8]
        assert away + dark + day == granted == steps + visits + quiet
        assert away + dark <= quiet and cap <= scan <= day
        assert found <= min(scan,attempts) and expired + lost + visits <= attempts
        assert attempts - expired - lost - visits <= steps
    return rows


def footprint(rows):
    def mib(value):
        return round(value / (1024**2), 2)
    return dict(samples=len(rows), private=mib(max(p[1] for p in rows)), commit=mib(max(p[2] for p in rows)),
                working=mib(max(p[4] for p in rows)), hostCommit=mib(max(p[6] for p in rows)),
                leastHeadroom=mib(min(p[7]-p[6] for p in rows)), leastFreeRam=mib(min(p[8] for p in rows)))


def measure(arm):
    import crowd
    import launch_activity
    timeline, saves, main, opened = crowd.verify(arm)
    warm, cold = arm["boots"]
    launch_activity.reconcile_rounds(main)
    launch_activity.reconcile_rounds(opened)
    decisions = choices(warm,main)
    choices(cold,opened)
    points = warm["commitSamples"]
    during = [[p for p in points if record["start"] <= p[0] <= record["idle"]] for record in saves]
    assert points[0][0] <= saves[0]["start"] and points[-1][0] >= saves[-1]["idle"]
    assert any(during) and len(saves)==31
    print("Grant categories, scans, caps, hosts selected, attempts, expired, other failures", decisions)
    for label, rows in (("Warm",points),("Cold",cold["commitSamples"])):
        print(label,"MiB",footprint(rows),"OS peak commit/working MiB",
              [round(max(p[i] for p in rows)/2**20,2) for i in (3,5)])
    print("Durable writes",sum(map(bool,during)), "sampled, MiB",footprint([p for group in during for p in group]))
    print("First generation samples",len(during[0]),"warm saves sampled",sum(map(bool,during[1:])))
    print("Longest sampling interval ms",max(b[0]-a[0] for a,b in zip(points,points[1:]))*1000/timeline["hz"])
    print("Callbacks ms",launch_activity.ranks([r["callback"] for r in saves[1:]]))


def controls():
    from types import SimpleNamespace
    own = sample(SimpleNamespace(_handle=ct.windll.kernel32.GetCurrentProcess(),poll=lambda:None))
    assert min(own)>0 and own[2]<=own[3] and own[4]<=own[5] and own[6]<own[7]
    def part(plain):
        data = zlib.compress(plain)
        return struct.pack(">II",len(data)+4,len(plain))+data
    left = part(b"{ page 0 }{ text 16 16 0 0 }\0")
    right = part(b"\0\6"+"Market".encode("utf-16-be"))
    raw = left + struct.pack(">I",1) + right
    unpack(raw.hex().upper())
    for changed in (raw[:-1],raw+b"\0",raw[1:],left+struct.pack(">I",2)+right,raw[:-2]+b"\x01\x09"):
        try:
            unpack(changed.hex().upper())
        except (AssertionError,struct.error,zlib.error):
            continue
        raise AssertionError("invalid packed network payload accepted")
    trace = dict(phases={0:None}, totals={(0,0):[0]*4+[10,2,1,7],(0,1):[0]*8})
    def row(data):
        return {"daylight":["0\t0\t420\t421\t"+data.replace(" ","\t"), "0\t1\t420\t421"+"\t0"*9]}
    choices(row("2 1 7 4 2 3 4 1 1"),trace)
    for case in ("2 1 6 4 2 3 4 1 1","2 1 7 4 5 3 4 1 1","2 1 7 4 2 5 4 1 1",
                 "2 1 7 4 2 3 4 2 2","2 1 7 4 2 3 5 0 0"):
        try:
            choices(row(case),trace)
        except AssertionError:
            continue
        raise AssertionError("invalid choice breakdown accepted")
    print("Observer self-measurement, packed gump and daylight checks passed, 10 negatives")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    import save_town
    if sys.argv[1:] == ["--prepare"]:
        import check_save_town
        check_save_town.preflight(save_town.WIDE_ARGS)
    elif sys.argv[1:] == ["--controls"]:
        controls()
    elif sys.argv[1:] == ["--closed"]:
        import gzip
        import json
        path = Path(__file__).resolve().parents[2]/"docs/living-world/evidence/lw430.json.gz"
        data = json.loads(gzip.decompress(path.read_bytes()))
        assert data["success"] and data["args"]["label"] == save_town.WIDE_LABEL
        measure(data)
    else:
        raise SystemExit("--prepare, --controls or --closed")
