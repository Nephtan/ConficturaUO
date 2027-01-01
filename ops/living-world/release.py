"""Offline Windows release audit, deterministic delta and isolated script compiler.

No Git, historical workspace, service account, customer files or network required.
An ordinary audit only reads inputs. Packaging and compilation are explicit.
"""
import argparse
import csv
from functools import lru_cache
import hashlib
import io
import json
import os
import re
import stat
from pathlib import Path, PurePosixPath
import struct
import subprocess
import tempfile
from urllib.parse import unquote
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = HERE / "manifests"
PROGRAM = "ConficturaServer.exe"
CONFIG = PROGRAM + ".config"
REGISTER = "docs/turn-based-combat/compatibility-register.csv"
PROVIDER = "Data/Scripts/Custom/Shardfolk/DialogueProvider.cs"
HELPER = "ops/living-world/WorkersAI.py"
ASSEMBLIES = "Data/System/CFG/Assemblies.cfg"
SCRIPTS = "Data/Scripts/"
CORE = "Data/System/Source/"


def require(condition, error):
    if not condition:
        raise SystemExit(error)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inventory(files):
    values = {name: sha(content) for name, content in files.items()}
    return sha((json.dumps(values, indent=2, sort_keys=True) + "\n").encode("ascii"))


@lru_cache(None)
def check_parent(folder):
    if folder == ROOT:
        return
    require(ROOT in folder.parents, "Outside release tree")
    check_parent(folder.parent)
    require(folder.is_dir() and folder.resolve() == folder, "Linked directory")


def read(name):
    path = ROOT / name
    check_parent(path.parent)
    entry = path.lstat()
    require(stat.S_ISREG(entry.st_mode) and not (entry.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            f"Missing or linked input: {name}")
    return path.read_bytes()


def check_registry(scripts, data):
    files = {}
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        name = row["File"].replace("\\", "/")
        require(row["Disposition"] and files.setdefault(name, row["SourceHash"]) == row["SourceHash"],
                "Disagreeing register entries for " + name)
    require(set(files) == set(scripts), "Runtime script set differs from register")
    for name, raw in scripts.items():
        encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = raw.decode(encoding, errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        require(sha(text.encode("utf-8")).upper() == files[name], "Stale register entry: " + name)
    paths = [SCRIPTS + unquote(e.attrib["Include"]).replace("\\", "/")
             for e in ET.fromstring(read(SCRIPTS + "Scripts.csproj")).iterfind(".//{*}Compile")]
    require(sorted(paths) == sorted(scripts), "Scripts.csproj differs from runtime scripts")


def inputs():
    accepted = json.loads((PINS / "m4-242-x64.json").read_bytes())
    members = (PINS / "accepted.json").read_bytes()
    require(sha(members) == accepted["package"]["sha256"], "Invalid accepted manifest")
    expected = json.loads(members)
    require(len(expected) == 611 and len(set(k.casefold() for k in expected)) == 611, "Bad base paths")
    change = json.loads((PINS / "selected.json").read_bytes())
    if change["members"]:
        require(set(change["members"]) == {PROVIDER, REGISTER, HELPER}, "Unreviewed delta")
        expected.update(change["members"])
    payload = {}
    for name, digest in expected.items():
        parts = PurePosixPath(name).parts
        require((name in (PROGRAM, CONFIG, REGISTER, HELPER) or
                 name.startswith((SCRIPTS, CORE, "Data/Shardfolk/"))) and
                not set(p.lower() for p in parts).intersection(
                    ("saves", "backups", "info", "shardfolkstate", "accounts", "logs", "bin", "obj", ".."))
                and "\\" not in name and ":" not in name, "Unexpected archive path")
        payload[name] = read(name)
        require(sha(payload[name]) == digest, "Wrong release bytes: " + name)
    require(inventory(payload) == change["payload"], "Wrong release inventory")
    exe = payload[PROGRAM]
    pe = struct.unpack_from("<I", exe, 60)[0]
    require(exe[pe:pe+6] == b"PE\0\0\x64\x86" and exe[pe+24:pe+26] == b"\x0b\x02" and
            sha(exe) == accepted["exe"], "Expected the accepted AMD64 PE32+ image")
    require(payload[CONFIG] == read(CORE + "app.config") and sha(payload[CONFIG]) == accepted["config"],
            "Application configuration mismatch")
    core = {file.relative_to(ROOT / CORE).as_posix(): sha(read(file.relative_to(ROOT).as_posix()))
            for file in (ROOT / CORE).rglob("*") if file.suffix in (".cs", ".csproj", ".ico", ".config")
            and not {"bin", "obj"}.intersection(file.relative_to(ROOT / CORE).parts)}
    require(core == accepted["core"], "Core source mismatch")
    scripts = {file.relative_to(ROOT).as_posix(): read(file.relative_to(ROOT).as_posix())
               for file in (ROOT / SCRIPTS).rglob("*.cs")}
    require(len(scripts) == 6770 and inventory(scripts) == change["scripts"],
            "Unexpected runtime scripts, generated files or line endings")
    check_registry(scripts, payload[REGISTER])
    stage = dict(scripts)
    for name, digest in accepted["dependencies"].items():
        stage[name] = read(name)
        require(sha(stage[name]) == digest, "Base library mismatch: " + name)
    stage.update({PROGRAM: exe, CONFIG: payload[CONFIG], ASSEMBLIES: read(ASSEMBLIES)})
    require(len(stage) == 6777 and inventory(stage) == change["compile"], "Compiler inputs changed")
    print(f"Verified {len(payload)} payload files, {len(core)} core files, {len(scripts)} scripts, "
          f"{len(stage)} compiler inputs and the register")
    return payload, stage, change


COMPONENTS = {
    "payments": ("FoundationPaymentRegression", r"PASS current payments: (\d+) assertions; no saves or listener\."),
    "stabling": ("StableRegression", r"PASS: (\d+) production component assertions; no saves loaded, timer thread or listeners started\."),
    "townhouse": ("TownHouseRegionRegression", r"PASS: (\d+) assertions; no saves loaded or listeners started\."),
    "champion": ("ChampionRewardRegression", r"PASS: (\d+) assertions; no world saves loaded or listeners started\."),
}


def components(root, names, env):
    # These four standalone entry points only need scripts, the core and read-only map data.
    # Deliberately exclude the independent StableWorldRoundtrip world loader.
    compiler = Path(env["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    assembly = (root / "Data/Data.bin").read_bytes()
    (root / "Data.dll").write_bytes(assembly)
    for rel in ("Data/System/CFG/body.cfg", "Data/Bounds.bin"):
        (root / rel).write_bytes(read(rel))
    assets = ROOT / "Data/Files"
    check_parent(assets)
    require((assets / "tiledata.mul").is_file(), "Missing stock map assets")

    def run(args):
        job = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL, timeout=120,
                             creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
        output = (job.stdout + job.stderr).decode("utf8", errors="replace")
        require(job.returncode == 0, "Component check failed\n" + output[-1500:])
        return output

    for name in dict.fromkeys(names):
        fixture, marker = COMPONENTS[name]
        source = read("tests/" + fixture + ".cs")
        (root / (fixture + ".cs")).write_bytes(source)
        run([compiler, "/nologo", "/codepage:65001", "/target:exe", "/platform:x64",
             "/out:" + fixture + ".exe", "/reference:" + PROGRAM, "/reference:Data.dll", fixture + ".cs"])
        output = run([root / (fixture + ".exe"), assets])
        hits = re.findall("^" + marker + "$", output.replace("\r\n", "\n"), re.MULTILINE)
        require(len(hits) == 1 and int(hits[0]) > 0 and (root/"Data.dll").read_bytes() == assembly and
                (root/PROGRAM).read_bytes() == read(PROGRAM) and
                not any((root/k).exists() for k in ("Saves", "ShardfolkState", "Backups")),
                "Missing component proof or changed inputs for " + name)
        print(f"{name} passed {hits[0]} assertions. Fixture SHA-256 {sha(source)}")


def compile_only(stage, cases):
    (ROOT / "output").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lw-compile-", dir=ROOT / "output") as folder:
        root = Path(folder)
        for key, data in stage.items():
            path = root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        env = {k: v for k, v in os.environ.items() if k.upper() in
               ("WINDIR", "SYSTEMROOT", "TEMP", "TMP", "NUMBER_OF_PROCESSORS", "COMSPEC", "PATH")}
        args = [str(root / PROGRAM), "-service", "-nocache", "-compileonly"]
        result = subprocess.run(args, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=180)
        log = (root / "Data/Logs/Console.log").read_text("utf-8-sig", errors="replace")
        require(result.returncode == 0 and "64-bit processor" in log and
                log.count("Scripts: Compile-only verification completed successfully.") == 1 and
                all((root / k).read_bytes() == v for k, v in stage.items()) and
                not any((root / k).exists() for k in ("Info","Saves","ShardfolkState","Backups")),
                "Isolated compile-only failed\n" + log[-2000:])
        print("Compile-only passed. No world loaded. Script assembly", sha((root / "Data/Data.bin").read_bytes()))
        if cases:
            components(root, cases, env)


def pack(payload, expected):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name in sorted(payload):
            archive.writestr(zipfile.ZipInfo(name), payload[name], compress_type=zipfile.ZIP_DEFLATED,
                             compresslevel=9)
    data = buf.getvalue()
    require(sha(data) == expected, "ZIP digest differs. Check Python version and compression settings.")
    dest = ROOT / "output/living-world" / ("delta-" + expected[:12] + ".zip")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        with dest.open("xb") as file:
            file.write(data)
    require(dest.read_bytes() == data, "Different existing output")
    with zipfile.ZipFile(dest) as archive:
        require(archive.namelist() == sorted(payload) and
                all(archive.read(k) == v for k,v in payload.items()), "Archive readback mismatch")
    print(dest.name, expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compile", action="store_true")
    parser.add_argument("--zip", action="store_true")
    parser.add_argument("--components", nargs="+", choices=sorted(COMPONENTS),
                        help="Compile once and run selected standalone x64 fixtures, without any save inputs")
    args = parser.parse_args()
    source, compiler, selected = inputs()
    if args.compile or args.components:
        compile_only(compiler, args.components)
    if args.zip:
        pack(source, selected["zip"])
