"""Select a local execution profile without changing any checkout or machine configuration."""
import copy
import re
import shutil
import struct
from pathlib import Path


def profile(lab, args, meta):
    groups = lab.topology()
    logical = ([g[0] for g in groups[:6]] if args.cpu != "host"
               else sorted(i for group in groups for i in group))
    meta["hostProfile"] = dict(driver=lab.sha(Path(__file__)), cores=groups, arch=args.arch, cpu=args.cpu,
                               logical=logical, mask=sum(1 << i for i in logical),
                               selector="native", build="Release|x86", platformTarget=args.arch)
    # Comparison-only input to the same Acquire() method. Never report a simulated count as native.
    if args.cpu == "dual":
        key = "Data/System/Source/Persistence/SaveStrategy.cs"
        f = lab.safe(lab.stage / key)
        data = f.read_bytes()
        anchor = b"int processorCount = Core.ProcessorCount;"
        lab.require(len(logical) == 6 and data.count(anchor) == 1, "Unexpected strategy selector")
        old = lab.sha(f)
        lab.atomic(f, data.replace(anchor, b"int processorCount = 6; // Local six-CPU Dual approximation"))
        meta["hostProfile"].update(selector="six-CPU Dual approximation", delta=[key, old, lab.sha(f)])
    return logical


def image(lab, args, meta, exe):
    raw = exe.read_bytes()
    pos = struct.unpack_from("<I", raw, 60)[0]
    lab.require(raw[pos:pos+4] == b"PE\0\0", "Invalid build image")
    machine, flags, magic = struct.unpack_from("<H16xHH", raw, pos+4)
    expected = (0x14c, 0x10b) if args.arch == "x86" else (0x8664, 0x20b)
    lab.require((machine, magic) == expected, "Unexpected target machine")
    meta["addressLimit"] = (4 if flags & 32 else 2)*lab.GiB if args.arch == "x86" else None
    meta["hostProfile"].update(machine=machine, magic=magic, largeAddressAware=bool(flags & 32))
    meta["exe"] = lab.sha(exe)


def build(lab, args, meta, env):
    stage = lab.stage
    core = stage / "Data/System/Source"
    meta["coreInputs"] = {p.relative_to(core).as_posix(): lab.sha(lab.safe(p))
                          for p in core.rglob("*") if p.is_file() and p.suffix in (".cs", ".csproj", ".ico", ".config")
                          and not {"bin", "obj"}.intersection(p.relative_to(core).parts)}
    meta["buildTool"] = lab.sha(lab.MSBUILD)
    meta["dependencies"] = {p.name: lab.sha(lab.safe(p)) for p in stage.glob("*.dll")}
    meta["images"] = {}
    targets = [args.arch]
    if args.other_reader:
        targets.append("x64" if args.arch == "x86" else "x86")
    for target in targets:
        dest = lab.safe(stage / ("_image" + target))
        dest.mkdir()
        cmd = [str(lab.MSBUILD), str(core / "Server.csproj"), "/nologo", "/v:minimal", "/noAutoResponse", "/nr:false",
               "/t:Rebuild", "/p:Configuration=Release", "/p:Platform=x86", "/p:PlatformTarget=" + target,
               "/p:Prefer32Bit=false", "/p:UseSharedCompilation=false", "/p:ImportDirectoryBuildProps=false",
               "/p:ImportDirectoryBuildTargets=false"]
        lab.command(cmd, "build-" + target + ".log", env)
        fields = copy.copy(args)
        fields.arch = target
        info = dict(hostProfile=dict(meta["hostProfile"], arch=target, platformTarget=target), flags=cmd[2:])
        for name in ("ConficturaServer.exe", "ConficturaServer.exe.config"):
            shutil.copyfile(lab.safe(core / "bin/Release" / name), dest / name)
        image(lab, fields, info, dest / "ConficturaServer.exe")
        info["config"] = lab.sha(dest / "ConficturaServer.exe.config")
        meta["images"][target] = info
    select(lab, meta, args.arch)


def select(lab, meta, target):
    profile = meta["images"][target]
    for name, key in (("ConficturaServer.exe", "exe"), ("ConficturaServer.exe.config", "config")):
        src = lab.safe(lab.stage / ("_image" + target) / name)
        dst = lab.safe(lab.stage / name)
        lab.require(lab.sha(src) == profile[key] and (not dst.exists() or
                    (dst.stat().st_nlink == 1 and lab.sha(dst) == meta[key])), "Unexpected swapped artifact")
        if not dst.exists() or lab.sha(dst) != profile[key]:
            shutil.copyfile(src, dst)
        lab.require(lab.sha(dst) == profile[key], "Image copy changed")
    for key in ("hostProfile", "addressLimit", "exe", "config"):
        meta[key] = profile[key]
    lab.require(all(lab.sha(lab.safe(lab.stage / k)) == v for k, v in meta["dependencies"].items()),
                "Unexpected dependency change")


def verify(lab, event, meta):
    profile = meta["hostProfile"]
    runtime = (lab.stage / "_lw/runtime.tsv").read_text().split("\t")
    lab.require(len(runtime) == 5 and runtime[0] == profile["arch"] and
                all(re.fullmatch(r"[a-zA-Z0-9.]+", x) for x in runtime), "CLR evidence")
    event["runtime"] = runtime
    rows = event["rows"]
    lab.require(event.get("environment") and len(rows) > 0 and lab.topology() == profile["cores"],
                "Host or boot evidence changed")
    core, clr, mask = map(int, event["environment"][:3])
    word = 4 if profile["arch"] == "x86" else 8
    lab.require(mask == profile["mask"] and all(r["cpu"] == core and r["word"] == word for r in rows),
                "Unexpected affinity or word size")
    if event["save"]:
        actual = 6 if profile["cpu"] == "dual" else core
        selected = "parallel" if actual > 16 else "dual" if actual > 1 else "standard"
        lab.require(event["strategies"] and all(s == selected for s in event["strategies"]),
                    "Unexpected active save strategy")
    event["nativeSix"] = core == clr == 6 and profile["cpu"] == "six"
