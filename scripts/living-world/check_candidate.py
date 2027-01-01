"""Account-free, server-free validation of the two retained architectures and runtime inventory."""
from collections import Counter
import csv
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from urllib.parse import unquote
import xml.etree.ElementTree as ET
import zipfile

import lab

ROOT = Path(__file__).resolve().parents[2]
CSV = "docs/turn-based-combat/compatibility-register.csv"
BEFORE = "08f3024bf4eebeaf43e868caf3623d15278a181c"
DATA = "40fbd254817d7fb5995b321db7fb27cfc9452566"
ARTIFACTS = {425:"189d11ff5588346969a18faeac58815e9386824e1768bcb7e709daeea7d17e69",
             429:"7bd26c83bdf1167ad31b6eb5eca766654f599b9775eff73d171087ef0c92d215",
             432:"aa70a855f888593fb0b576b8568c297a0dc6bba36314a33c6ee0e84e803e3be2"}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, timeout=90)


def evidence(number):
    raw = gzip.decompress((ROOT/"docs/living-world/evidence"/("lw%d.json.gz" % number)).read_bytes())
    assert sha256(raw).hexdigest() == ARTIFACTS[number]
    record = json.loads(raw)
    assert record["success"] and record["args"]["label"] == "lw%d" % number
    profile = record["hostProfile"]
    assert len(record["boots"]) == 3 and all(b["forceCompile"] and b["audited"] and
        b["runtime"][0] == profile["arch"] and b["exe"] == record["exe"] and not b.get("forced")
        for b in record["boots"])
    return record


def image(data, arch):
    offset = struct.unpack_from("<I", data, 60)[0]
    assert data[offset:offset+4] == b"PE\0\0"
    cpu, flags, magic = struct.unpack_from("<H16xHH", data, offset+4)
    assert (cpu,magic) == {"x64":(0x8664,0x20b), "x86":(0x14c,0x10b)}[arch]
    return bool(flags & 32)


def canonical(data):
    for bom, encoding in ((b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"), (b"", "utf-8-sig")):
        if data.startswith(bom):
            return data.decode(encoding, errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def catalogue(blob):
    rows = list(csv.DictReader(io.StringIO(canonical(blob))))
    hashes, uses = {}, {}
    for row in rows:
        f, h, kind = row["File"], row["SourceHash"], row["Surface"]
        assert hashes.setdefault(f,h) == h and (f,kind) not in uses
        assert row["Disposition"] and row["Disposition"] != "Unknown"
        uses[f,kind] = row["Disposition"]
    return hashes, uses


def analyze(files, data, *, replaced=108, retired_timer=False):
    rows, uses = catalogue(data)
    previous, formerly = catalogue(git("show", BEFORE+":"+CSV))
    hashes = {path:sha256(canonical(blob).encode("utf-8")).hexdigest().upper()
              for path,blob in files.items() if path.startswith("Data/Scripts/") and path.endswith(".cs")}
    assert rows == hashes and len(rows) == 6770
    # Match recursive script discovery independently of the tracked archive and project.
    found = {p.relative_to(ROOT).as_posix() for p in (ROOT/"Data/Scripts").rglob("*.cs")
             if not {"bin","obj"}.intersection(part.lower() for part in p.relative_to(ROOT).parts)}
    assert set(rows) == found
    assert len(uses) == (9868 if retired_timer else 9869) and len(formerly) == 9857
    assert not previous.keys()-rows.keys() and len(rows)-len(previous) == 9
    assert sum(hashes[k]!=v for k,v in previous.items()) == replaced
    assert not any(formerly[k]!=uses[k] for k in uses.keys() & formerly.keys())
    assert len(uses.keys()-formerly.keys()) == (14 if retired_timer else 15) and len(formerly.keys()-uses.keys()) == 3
    blocked = lambda x: {k for k,v in x.items() if v == "BlockedInCombat"}
    assert len(blocked(uses))==6 and blocked(uses)==blocked(formerly)
    print("register", len(hashes), "paths", len(uses), "rows", dict(Counter(uses.values())))
    for name, project, n in (("Data/System/Source/", "Server", 120), ("Data/Scripts/", "Scripts", 6770)):
        root = ET.fromstring(files[name+project+".csproj"])
        paths = [name+unquote(i.attrib["Include"]).replace("\\","/") for i in root.findall(".//{*}Compile")]
        sources = {key for key in files if key.startswith(name) and key.endswith(".cs")}
        assert len(paths) == len(sources) == n and set(paths) == sources
        print(project, n, "project entries matched")


def material(expected=DATA):
    assert git("rev-parse","HEAD:Data").decode().strip() == expected
    assert not git("status","--porcelain","--untracked-files=all","--","Data","ConficturaServer.exe")
    stems = ("Data/Scripts", "Data/System/Source", "Data/System/CFG/Assemblies.cfg", "Data/TurnBasedCombat")
    raw = git("archive","--format=zip","-0","HEAD",*stems)
    with zipfile.ZipFile(io.BytesIO(raw)) as snapshots:
        data = {f:snapshots.read(f) for f in snapshots.namelist() if
                f.endswith((".cs",".csproj",".config",".ico")) or f in stems or f.startswith("Data/TurnBasedCombat/")}
    return {k:v for k,v in data.items() if not k.endswith("/")}


def compare(files):
    tracked, client, linked = [evidence(n) for n in ARTIFACTS]
    assert client["dataTree"] == linked["dataTree"] == DATA
    assert not client["edits"] and not linked["edits"] and client["coreInputs"] == linked["coreInputs"]
    assert linked["dependencies"] == client["dependencies"] == tracked["dependencies"]
    for file, h in linked["dependencies"].items():
        assert Path(file).name == file and file.endswith(".dll") and lab.sha(ROOT/file) == h
    assert linked["buildTool"] == tracked["buildTool"] == client["buildTool"]
    folder = "Data/System/Source/"
    inputs = {name[len(folder):]:content for name, content in files.items() if name.startswith(folder)}
    assert len(inputs)==123 and set(inputs)==set(linked["coreInputs"])==set(tracked["coreInputs"])
    different = []
    for file,content in inputs.items():
        digest = sha256(content).hexdigest()
        assert linked["coreInputs"][file] == digest
        if digest != tracked["coreInputs"][file]:
            assert file.endswith(".cs") and sha256(content.replace(b"\r\n", b"\n")).hexdigest() == tracked["coreInputs"][file]
            different.append(file)
    assert sorted(different) == ["Main.cs","Persistence/ParallelSaveStrategy.cs",
                                 "Persistence/SequentialFileWriter.cs","World.cs"]
    for item, arch, file in ((tracked,"x86",ROOT/"ConficturaServer.exe"),
                             (linked,"x64",ROOT/"output/lw/lw432.exe")):
        assert file.resolve() == file and lab.sha(file) == item["exe"]
        assert image(file.read_bytes(),arch) == item["hostProfile"]["largeAddressAware"]
        image((ROOT/("zlib%s.dll" % ("32" if arch=="x86" else "64"))).read_bytes(), arch)
        print(arch, item["exe"], "verified against", item["args"]["label"])
    assert git("show","HEAD:ConficturaServer.exe") == (ROOT/"ConficturaServer.exe").read_bytes()
    print(len(inputs), "core inputs, line-ending differences only on", ", ".join(different))
    return linked

CHECK = """
using System;
using System.IO;
using System.Reflection;
using Server.Custom.Confictura;

public static class ReadCompatibility
{
    public static int Main(string[] args)
    {
        Server.Core.Assembly = Assembly.GetEntryAssembly();
        if (IntPtr.Size != 8 || Server.Core.BaseDirectory != Environment.CurrentDirectory)
            return 3;
        TurnBasedCombatConfiguration cfg = TurnBasedCombatConfiguration.Load();
        if (cfg.Enabled || !cfg.RequireCompatibilityGate)
            return 4;
        string reason;
        bool ok = cfg.CheckCompatibilityGate(out reason);
        if (args[0] == "current")
            return ok && reason == null ? 0 : 5;
        return !ok && reason != null && reason.StartsWith(args[0], StringComparison.Ordinal) ? 0 : 6;
    }
}
"""


def component(files, linked, csv_bytes, *, hearing=False, roster=None):
    # Build only the stock script library and a reader entry point. No Core.Main, Initialize or world.
    compiler = Path(os.environ["SystemRoot"])/"Microsoft.NET/Framework/v4.0.30319/csc.exe"
    base = ROOT/"output"
    assert base.resolve()==base and __debug__ and compiler.is_file()
    lab.helpers()
    lab.space()
    with tempfile.TemporaryDirectory(prefix="register-read-", dir=base) as tmp:
        stage = lab.stage = Path(tmp)
        env = lab.environment(stage)
        for key, value in files.items():
            if key.startswith("Data/System/Source/"):
                continue
            p = stage/key
            assert p.resolve()==p and p.is_relative_to(stage)
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(value)
        for name in linked["dependencies"]:
            (stage/name).write_bytes((ROOT/name).read_bytes())
            assert lab.sha(stage/name) == linked["dependencies"][name]
        (stage/"ConficturaServer.exe").write_bytes((ROOT/"output/lw/lw432.exe").read_bytes())
        assert lab.sha(stage/"ConficturaServer.exe") == linked["exe"]
        (stage/"Read.cs").write_text(CHECK, encoding="utf-8")
        refs = ["ConficturaServer.exe","System.Core.dll"]+[x.strip() for x in
            files["Data/System/CFG/Assemblies.cfg"].decode("utf-8-sig").splitlines() if x.strip().endswith(".dll")]
        sources = sorted(name for name in files if name.startswith("Data/Scripts/") and name.endswith(".cs"))
        tasks = [("Scripts.dll", sources, ["/target:library", "/define:Framework_2_0"], refs),
                 ("Read.exe", ["Read.cs"], ["/target:exe"], refs+["Scripts.dll"])]
        if hearing or roster:
            (stage/"Data/System/CFG/body.cfg").write_bytes(git("show","HEAD:Data/System/CFG/body.cfg"))
        if roster:
            assert roster in ("old","fixed") and not hearing
            (stage/"Roster.cs").write_bytes((lab.here/"CheckRoster.cs.txt").read_bytes())
            tasks.append(("Roster.exe", ["Roster.cs"], ["/target:exe"], refs+["Scripts.dll"]))
        if hearing:
            (stage/"Hearing.cs").write_bytes((lab.here/"CheckHearing.cs.txt").read_bytes())
            tasks.append(("Hearing.exe", ["Hearing.cs"], ["/target:exe"], refs+["Scripts.dll"]))
        for target, source, options, libraries in tasks:
            rsp = ["/platform:x64","/nologo","/unsafe","/optimize+","/warn:4","/out:"+target]+options
            rsp += ['/reference:"'+name+'"' for name in libraries]+['"'+str(Path(name))+'"' for name in source]
            (stage/"verify.rsp").write_text("\n".join(rsp),encoding="utf-8-sig")
            result = subprocess.run([str(compiler),"/noconfig","@verify.rsp"], cwd=stage, env=env,
                        creationflags=subprocess.CREATE_NO_WINDOW, stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, timeout=180)
            log = result.stdout.decode("utf-8","replace")
            print("offline",target, len(source), "files", log.count("warning CS"), "warnings",
                  log.count("error CS"), "errors", flush=True)
            if result.returncode:
                raise ValueError([x[:150] for x in log.splitlines() if "error CS" in x][:3])
        if hearing or roster:
            command = [str(stage/"Roster.exe"),roster] if roster else [str(stage/"Hearing.exe")]
            result = subprocess.run(command, cwd=stage, env=env,
                        creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=30)
            print(result.stdout.decode("utf-8","replace").strip(),flush=True)
            assert result.returncode == 0, result.stderr.decode("utf-8","replace")[:1200]
        register = stage/CSV
        register.parent.mkdir(parents=True)
        old = git("show",BEFORE+":"+CSV)
        assert old != csv_bytes
        for content, expected in ((old, "Compatibility drift:"), (csv_bytes.replace(
                b'"NotCombatRelevant"',b'"Unknown"',1), "The compatibility register still contains Unknown"),
                (csv_bytes, "current")):
            register.write_bytes(content)
            result = subprocess.run([str(stage/"Read.exe"),expected], cwd=stage, env=env,
                            creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=90)
            assert not result.returncode, (expected, result.returncode)
            print("gate",expected,"as expected",flush=True)
        assert not any((stage/name).exists() for name in ("Saves","Backups","Logs","ShardfolkState"))


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in (["--check"], ["--component"]):
        raise SystemExit("--check or --component (requires the independently retained local lw432 executable)")
    files = material()
    assert not git("diff","--name-only","HEAD","--","scripts/Generate-TurnBasedCombatCompatibility.ps1",
                   "docs/codebase-audit/outputs/cross-tree-runtime-inventory.csv")
    csv_bytes = (ROOT/CSV).read_bytes()
    analyze(files,csv_bytes)
    reference = compare(files)
    if sys.argv[1:]==["--component"]:
        component(files,reference,csv_bytes)
