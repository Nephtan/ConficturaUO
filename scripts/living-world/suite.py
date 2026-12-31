"""Run one inherited PowerShell suite in a fresh LivingWorld stage. Never import account files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

import lab
from lab import git, sha, require, safe, atomic, utc

names = "ChampionRewards DropReagent ResearchLogout TownHouseRegions WyrmDamage SkillCapInvestigation Stabling Foundation".split()
runner = "scripts/foundation_fixture_runner.py"
manifest = "tests/foundation-fixtures.json"
modes = ["server-build", "runtime-compile", "fixture-build", "regression"]
fixtures = {
    "SkillAccountingRegression.cs": "b270d1e8d2dd7cfee95a6026c01478d1b75cfa8bd651a4263c8431f57d24eb42",
    "CreateFoodRegression.cs": "e524914a58e1680e5dba5800fb59ac0c8e2bfac390715eeef1203924858c06c2",
}
world = ["world-fixture-build", "world-write", "world-read", "startup-smoke"]


# Same December 23 native projection independently retained in lw427/428/430/432.
projected = "6c7b8217afb1a04a9cd3ca00bfe312dfc8b21f39457201be4f7c7f0fcb1f2460"
projectors = ("world_fixture.py", "world_store.py", "check_backup_package.py", "check_backup_slot.py",
              "owner_world.py", "observer_records.py")


def world_digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def source_inputs(args):
    source = git("rev-parse", "HEAD")
    fixed = "Data", "tests", "Spawns", "Info/settings.xml", "Info/colors.set", "*.dll", "scripts/Test-*.ps1", runner
    keys = set(filter(None, git("diff", "--name-only", "HEAD", "--", *fixed).splitlines()))
    keys.update(git("ls-files", "--others", "--exclude-standard", "--", *fixed).splitlines())
    require(keys == set(args.fixture), "Declare each modified test")
    return source, fixed, keys


def source_archive(path, source, fixed):
    git("archive", "--format=zip", "-0", "-o", str(path), source, *fixed)


def validate_entries(z):
    for entry in z.namelist():
        require(not Path(entry).anchor and ".." not in Path(entry).parts and
                not set(entry.lower().split("/")).intersection({"saves", "logs", "backups", "accounts.xml"}),
                "Unexpected source file")


def snapshot(meta, args):
    base = lab.stage
    source, fixed, keys = source_inputs(args)
    archive = safe(base / "input.zip")
    source_archive(archive, source, fixed)
    meta.update(commit=source, archive=sha(archive), overlays={})
    with zipfile.ZipFile(archive) as z:
        validate_entries(z)
        z.extractall(base)
    archive.unlink()
    for key in keys:
        origin = lab.root / key
        require(re.fullmatch("tests/[A-Za-z]+[.]cs", key) and origin.resolve() == origin and
                (base / key).is_file(), "Only tracked fixture sources")
        atomic(base / key, origin.read_bytes())
        meta["overlays"][key] = sha(base / key)
    meta["fixtures"] = {p.name: sha(p) for p in sorted((base / "tests").glob("*")) if p.is_file()}
    require(set(p.stem[5:] for p in (base / "scripts").glob("Test-*.ps1")) == set(names), "Suite drift")
    require(not (base / "Saves").exists(), "Unexpected input world")


def replace(path, old, new):
    current = path.read_text("utf-8-sig")
    require(current.count(old) == 1, "Adapter drift " + path.name)
    atomic(path, current.replace(old, new).encode("utf-8"))


def foundation(meta):
    base = lab.stage
    script = base / runner
    cases = json.loads((base / manifest).read_bytes())
    meta.update(foundationDriver=sha(script), selected=[], historical=[], external={})
    for label, entry in cases.items():
        if entry["classification"] == "historical-characterization":
            meta["historical"].append(label)
            continue
        require(entry["classification"] == "current-regression" and re.fullmatch("[a-z]+", label), "Fixture label")
        meta["selected"].append(label)
        for index, name in enumerate(entry["sources"]):
            src = Path(name)
            if not src.is_absolute():
                require(safe(base / src).parent == base / "tests", "Unknown relative fixture")
                continue
            allowed = Path(r"D:\ConficturaUOTestTools\ordered-repairs-20261018")
            require(src.is_relative_to(allowed) and src.resolve() == src and src.name in fixtures, "Unexpected external source")
            dest = safe(base / "tests" / src.name)
            require(not dest.exists(), "Fixture collision")
            before = sha(src)
            shutil.copyfile(src, dest)
            require(before == fixtures[src.name] == sha(src) == sha(dest), "Unstable external source")
            meta["external"][src.name] = before
            entry["sources"][index] = dest.relative_to(base).as_posix()
    atomic(base / manifest, json.dumps(cases, indent=2).encode())
    replace(script, '"D:/ConficturaUOTestTools/shard/Data/Files"', 'repo / "Data/Files"')
    replace(script, 'subprocess.check_output(\n        ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()',
            repr(meta["commit"]))
    meta.update(adaptedDriver=sha(script), adaptedManifest=sha(base / manifest))
    return [
        ["-File", "scripts/Test-Foundation.ps1", "-Snapshot", str(base / "negative"), "-SelfTest"],
        ["-Command", "& './scripts/Test-Foundation.ps1' -Snapshot '" + str(base / "case") + "' -Prepare -Fixtures @('" +
         "','".join(meta["selected"]) + "'); exit $LASTEXITCODE"]]


def prepare(meta, args):
    base = lab.stage
    ps = base / "scripts" / ("Test-" + args.name + ".ps1")
    meta["runner"] = sha(ps)
    if args.name == "Foundation":
        return base / "case", foundation(meta)
    target = base / ("stabling-verification" if args.name == "Stabling" else "verification")
    # The stage is already unique. A second GUID can push compiled .cs files past MAX_PATH.
    replace(ps, '([Guid]::NewGuid().ToString("N"))', '"p"')
    if args.name == "Stabling":
        # The smoke recompiles after adding StableStartupSmoke.cs. Preserve the first compile independently.
        marker = '$testSource = Join-Path $RepositoryRoot "tests/StableRegression.cs"'
        replace(ps, marker, 'Copy-Item -LiteralPath $scriptAssembly -Destination ' +
                '(Join-Path $runDirectory "before-smoke.bin")\n' + marker)
        logs = base / lab.SCRIPT / "System/Misc/Logs.cs"
        atomic(logs, logs.read_bytes().replace(b"\r\n", b"\n"))
        meta["isolation"] = lab.isolate(base, lab.port)
        import world_fixture
        meta["projectionDrivers"] = {name: sha(lab.here/name) for name in projectors}
        meta["input"] = world_fixture.stage(lab,meta,args.label)
        require(world_digest(meta["input"]) == projected, "Stabling world projection")
    meta["shortRunner"] = sha(ps)
    return target / "p", [["-File", str(ps), "-RepositoryRoot", str(base), "-OutputDirectory", str(target),
                            "-MSBuildPath", str(lab.MSBUILD)]]


def read(path):
    return path.read_text("utf-8-sig", errors="replace") if path.is_file() else ""


def evidence(meta, folder):
    files = dict()
    for key in ("ConficturaServer.exe", "Data/Data.bin", "Data.dll", "before-smoke.bin",
                "private-world/ConficturaServer.exe", "private-world/Data.dll", "Data/Scripts/StableStartupSmoke.cs"):
        if (folder / key).is_file():
            files[key] = sha(folder / key)
    meta["artifacts"] = files
    meta["logs"] = {f.name: sha(f) for f in sorted(folder.glob("*.log")) if f.is_file()}
    meta["assertions"] = {}
    meta["errors"] = {}
    for name in meta["logs"]:
        output = read(folder / name)
        counts = re.findall(r"(\d+) (?:production component )?assertions", output)
        if counts:
            meta["assertions"][name] = [int(n) for n in counts]
        errors = set(re.findall(r"\b(?:[A-Za-z]*Exception|CS\d{4}|MSB\d{4})\b", output))
        if errors:
            meta["errors"][name] = sorted(errors)
    if meta["name"] == "Stabling":
        text = read(lab.stage / "tests/StableWorldRoundtrip.cs")
        counts = re.findall(r"PASS: adopted (\d+) retained (\d+) stable bills", read(folder / "world-write.log"))
        if counts:
            require(len(counts) == 1, "Ambiguous stable comparison")
            meta["stableBills"] = dict(zip(("adopted", "existing"), map(int, counts[0])))
        meta["ledgerReloaded"] = "PASS: independent world reload preserved" in read(folder / "world-read.log")
        messages = re.findall(r'[, ]"([A-Za-z0-9/ -]+)"\);', text)
        meta["worldAssertions"] = [msg for msg in messages if len(msg) > 9 and any(
            ("Exception: " + msg) in read(folder / ("world-" + mode + ".stderr.log")) for mode in ("write", "read"))]
    meta["compiled"] = "Scripts: Compile-only verification completed successfully." in read(folder / "runtime-compile.log")
    if meta["name"] == "Foundation":
        meta["negative"] = json.loads(read(lab.stage / "negative/selftest.json") or "{}").get("passed", [])
        meta["results"] = {}
        for path in folder.glob("*.result.json"):
            result = json.loads(read(path))
            key = result["stage"]
            meta["results"][key] = [result[k] for k in ("passed", "reason", "exit_code")]
            # Only these synthetic cases run without a save. Keep assertion text and method names.
            if not result["passed"] and key.endswith("-run") and key[:-4] in meta["selected"]:
                lines = read(folder / (key + ".log"))
                failed = re.findall(r"(?m)^.*?FAILED: ([-a-zA-Z0-9_ +.,:()/=]{1,160})$", lines)
                methods = re.findall(r"(?m)^\s+at ([A-Za-z0-9_.]+)\(", lines)
                meta["diagnostic"] = dict(stage=key, failed=failed[:3], methods=methods[:8])
                print(meta["diagnostic"], flush=True)
        return (len(meta["negative"]) == 5 and all(
            meta["results"].get(key) == [True, None, 0] for key in modes[:2] +
            [case + "-" + step for case in meta["selected"] for step in ("compile", "run")]))
    required = list(modes)
    if meta["name"] == "Stabling":
        required += world
        if not meta["hashGuard"] or not meta["smoke"] or "stableBills" not in meta or not meta["ledgerReloaded"]:
            return False
        if not (files["before-smoke.bin"] == files["Data.dll"] == files["private-world/Data.dll"] and
                files["ConficturaServer.exe"] == files["private-world/ConficturaServer.exe"] and
                files["Data/Data.bin"] != files["before-smoke.bin"] and files["Data/Scripts/StableStartupSmoke.cs"]):
            return False
    return all(meta["passedStages"].get(k) == 0 for k in required) and bool(meta["assertions"].get("regression.log"))


def run(meta, args):
    base = lab.stage
    snapshot(meta, args)
    folder, commands = prepare(meta, args)
    env = lab.environment(base)
    env.update(PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"],
               PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1", POWERSHELL_TELEMETRY_OPTOUT="1",
               UseSharedCompilation="false", NO_COLOR="1")
    for index, options in enumerate(commands):
        log = base / ("result%d.log" % index)
        with log.open("xb") as stream:
            proc = subprocess.run([lab.pwsh, "-NoLogo", "-NoProfile", "-NonInteractive"] + options,
                                  cwd=base, env=env, stdin=subprocess.DEVNULL, stdout=stream,
                                  stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        output = read(log)
        # Keep the invoked command separate from the original and adapted file hashes.
        # Only the unique disposable path changes between invocations.
        argv = [str(value).replace(str(base), "@stage") for value in proc.args]
        meta["steps"].append(dict(code=proc.returncode, digest=sha(log), argv=argv))
        meta["passedStages"].update({key: int(code) for key, code in
            re.findall(r"(?m)^([a-z-]+) passed \(exit (\d+)\)\.", output)})
        meta.update(hashGuard="Original save hashes unchanged." in output, smoke="Startup smoke passed" in output)
        if proc.returncode:
            # Never echo copied-world output. Retain stage names, source line references and hashes.
            if args.name == "Foundation":
                print("Foundation failed at step", index, flush=True)
            elif args.name != "Stabling":
                for line in output.splitlines()[-20:]:
                    print(line.replace(str(base), "@stage"), flush=True)
            else:
                print("Copied-world failure after", list(meta["passedStages"]), flush=True)
            break
    meta["stageMiB"] = round(lab.usage([base])/lab.MiB, 3)
    require(meta["otherMiB"] + meta["stageMiB"] < 4096, "Scratch cap")
    meta["passed"] = (evidence(meta, folder) and meta["compiled"] and len(meta["steps"]) == len(commands)
                      and not any(x["code"] for x in meta["steps"]))
    lab.available(lab.port)
    lab.space()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("name", choices=names)
    parser.add_argument("--fixture", action="append", default=[])
    args = parser.parse_args()
    require(re.fullmatch("reg[0-9]{1,4}", args.label), "Receipt label")
    lab.preflight()
    receipt = lab.scratch / (args.label + ".json")
    meta = dict(start=utc(), label=args.label, name=args.name, driver=sha(Path(__file__)), lab=sha(Path(lab.__file__)),
                historicalOnly=args.name == "SkillCapInvestigation", steps=[], passedStages={}, passed=False)
    with receipt.open("x", encoding="utf-8") as stream:
        try:
            with lab.exclusive() as other:
                meta["otherMiB"] = round(other/lab.MiB, 3)
                run(meta, args)
            meta["cleaned"] = not lab.stage.exists()
        finally:
            try:
                if args.name == "Stabling" and "input" in meta:
                    import owner_world
                    meta["originalVerified"] = False
                    owner_world.inventory(owner_world.SOURCE, True)
                    meta["originalVerified"] = True
            finally:
                meta["end"] = utc()
                json.dump(meta, stream, indent=2, sort_keys=True)
                stream.write("\n")
    print(args.label, args.name, meta["passed"], meta["passedStages"], meta["assertions"], meta["stageMiB"])
    return 0 if meta["passed"] and meta["cleaned"] else 1


if __name__ == "__main__":
    sys.exit(main())
