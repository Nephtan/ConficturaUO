"""Build and qualify the exact native page writer on a disposable world. No client."""
import argparse
import gzip
import json
from pathlib import Path
import sys
from unittest.mock import patch

import check_backup_package as package
import check_machine
import loop_town
from matched import stage_files
import save_town
import umbra

LABEL = "lw425"
TREE = "b2c567478a4cd66bf644f9c5efe11bc57ea6a6ad"
CORE = "Data/System/Source/"
INPUTS = {
    CORE+"Persistence/ParallelSaveStrategy.cs": "114008c63dd51d3454a964d0b085b882bbe8b80274818b62a973dbda483664ec",
    CORE+"Persistence/SequentialFileWriter.cs": "2afa02da5f6361d4adce63fc4b4a8e1d87bea308f796b0963b06ad6ecf495081"
}
REGISTRY = "3ad399597c32494ae7109251c57ef4e4a30191e1b84ef5e8d4f0e99fa2a7e3da"
ARGS = [LABEL, "--probe", "PageImage", "--world", "frozen", "--slots", "--cold", "--seconds", "8",
        "--periods", "2", "--arch", "x86", "--cpu", "six"]
for name in INPUTS:
    ARGS.extend(["--overlay", name])


def lock(lab):
    report = lab.root/"docs/living-world/evidence"/(LABEL+".json.gz")
    lab.require(__debug__ and sys.argv[1:] == ARGS and lab.git("rev-parse", "HEAD:Data") == TREE
                and all(lab.sha(lab.root/k) == v for k,v in INPUTS.items())
                and not report.exists() and not (lab.scratch/(LABEL+".exe")).exists()
                and not lab.git("diff", "--name-only", "HEAD", "--", "scripts/living-world")
                and not lab.git("ls-files", "--others", "--exclude-standard", "--", "scripts/living-world"),
                "Expected the pinned native page build")


def inventory(lab, root):
    return {p.relative_to(root).as_posix(): lab.sha(p) for p in root.rglob("*")
            if p.is_file() and p.suffix in (".cs", ".csproj", ".ico", ".config")
            and not {"bin", "obj"}.intersection(p.relative_to(root).parts)}


def bind(lab, meta):
    # git archive can choose CRLF where a just-edited working file is LF.
    # Only reconcile line endings after comparing the entire project.
    root, stage = lab.root/CORE, lab.safe(lab.stage/CORE)
    expected, actual = inventory(lab, root), inventory(lab, stage)
    assert meta["dataTree"] == TREE and meta["edits"] == INPUTS
    assert len(expected) == 123 and expected.keys() == actual.keys()
    meta["lineEndings"] = []
    for name,value in expected.items():
        if actual[name] != value:
            src, dest = root/name, lab.safe(stage/name)
            assert src.resolve() == src and src.suffix in (".cs", ".csproj", ".config")
            raw = src.read_bytes()
            assert raw.replace(b"\r\n", b"\n") == dest.read_bytes().replace(b"\r\n", b"\n")
            lab.atomic(dest, raw)
            meta["lineEndings"].append(name)
    assert inventory(lab, stage) == expected


def install(lab, meta):
    assert meta["coreInputs"] == inventory(lab, lab.root/CORE)
    path = lab.safe(lab.stage/lab.SCRIPT/"LWSession.cs")
    text = umbra.one(path.read_text("utf-8-sig"), "World.Save(false, false);",
                     'World.Save(false, Environment.GetEnvironmentVariable("LW_INDEX") == "0");')
    lab.atomic(path, text.encode("utf-8-sig"))
    meta["probes"]["Session"] = lab.sha(path)


def keys(meta, index):
    boots = meta["boots"]
    now = boots[index]["files"]
    current = boots[min(index, 1)]["pair"]["manifest"]
    prior = boots[0]["pair"]["manifest"] if index else None
    verified = package.verify(now, current, prior)
    if index:
        start = boots[0]["files"]
        prefix = package.STATE+verified[1]+"/"
        assert sum(k.startswith(prefix) for k in start) == 22
        assert all(now[k] == h for k,h in start.items() if k.startswith(prefix))
    if index == 2:
        assert now == boots[1]["files"]
    return verified


def verify(meta):
    assert meta["dataTree"] == TREE and meta["edits"] == INPUTS and meta["registryProof"]["inputs"] == REGISTRY
    assert len(meta["coreInputs"]) == 123 and meta["hostProfile"]["selector"] == "native"
    assert all(meta["coreInputs"][k[len(CORE):]] == v for k,v in INPUTS.items())
    assert meta["hostProfile"]["build"] == "Release|x86" and meta["images"]["x86"]["exe"] == meta["exe"]
    assert meta["input"]["originalAccounts"] == 0 and meta["input"]["included"] == len(meta["worldBefore"]) == 11
    assert meta["worldBefore"] == meta["legacy"] and len(meta["boots"]) == 3
    for i,boot in enumerate(meta["boots"]):
        assert boot["index"] == i and boot["save"] == (i < 2) and boot["locked"] == 1486
        assert boot["exe"] == meta["exe"] and boot["forceCompile"] and boot["audited"]
        assert all(row["bodies"] == row["residents"] == 0 for row in boot["rows"])
        assert boot["strategies"] == (["parallel"] if i < 2 else [])
        if i < 2:
            assert check_machine.published(boot) and boot["publication"]["sequence"] == i+1
        else:
            assert "publication" not in boot and "pair" not in boot
        assert len(boot["files"]) == (43 if i == 0 else 66)
        keys(meta,i)


def series(lab, args, meta, used):
    env = lab.prepare(meta, args)
    meta["worldBefore"] = loop_town.world(lab)
    meta["stageBytes"] = save_town.room(lab, used, (5*144+48)*lab.MiB)
    for i in range(3):
        assert meta["coreInputs"] == inventory(lab, lab.safe(lab.stage/CORE))
        lab.launch(meta, args, env, i, i < 2)
        lab.available(lab.port)
        b = meta["boots"][-1]
        b["files"] = {p.as_posix():h for p,h in stage_files(lab).items()}
        package.profiles(lab.stage, b["files"], keys(meta, i))
        if i:
            assert lab.verify_pair(previous=True) == meta["boots"][0]["pair"]
        b["stageBytes"] = save_town.room(lab, used, 156*lab.MiB if i == 0 else 0)
        legacy, = [lab.safe(p/"Saves") for p in (lab.stage/"Backups").glob("Unpaired-*")]
        meta["legacy"] = {p.relative_to(legacy.parent).as_posix():lab.sha(lab.safe(p))
                          for p in legacy.rglob("*") if p.is_file()}
        assert meta["worldBefore"] == meta["legacy"]


def retain(lab, meta, out):
    verify(meta)
    src, dest = lab.safe(lab.stage/"ConficturaServer.exe"), out.with_suffix(".exe")
    assert lab.sha(src) == meta["exe"] and dest.resolve() == dest
    assert meta["coreInputs"] == inventory(lab, lab.root/CORE) == inventory(lab, lab.stage/CORE)
    with dest.open("xb") as output:
        output.write(src.read_bytes())
    assert lab.sha(dest) == meta["exe"]
    meta["retained"] = lab.sha(dest)


def preflight(lab):
    from check_native_town import sources
    from check_seller_inputs import StopSource, no_io
    from check_tool_town import compile_stage
    import machine
    import register
    lab.preflight()
    parse = argparse.ArgumentParser.parse_args
    options = []

    def select(parser):
        options.append(parse(parser, ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", select), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass

    args, = options
    assert args.cold and args.slots and args.periods == 2 and args.overlay == list(INPUTS)
    meta = dict(args=vars(args), boots=[])

    def inspect(lab, args, meta, env):
        assert env["LW_LOCKED"] == env["LW_WRITER"] == "1" and env["LW_STERILE"] == "0"
        assert not (lab.stage/"Saves").exists() and meta["hostProfile"]["selector"] == "native"
        result = register.proof(lab)["inputs"]
        print("Registry",result,"normalized",meta["lineEndings"],flush=True)
        compile_stage(lab,env)
        if REGISTRY:
            assert result == REGISTRY
        raise StopSource()

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(register, "install", inspect), \
            patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise AssertionError("Missing registration")


if __name__ == "__main__":
    import lab
    assert __debug__
    if sys.argv[1:] == ["--preflight"]:
        preflight(lab)
    elif sys.argv[1:] == ["--closed"]:
        path = lab.root/"docs/living-world/evidence"/(LABEL+".json.gz")
        data = json.loads(gzip.decompress(path.read_bytes()))
        verify(data)
        assert data["success"] and check_machine.check(data)
        assert data["retained"] == data["exe"]
        print("Release x86", data["exe"], "G1, G2 and cold fingerprints verified")
    else:
        raise SystemExit("Expected --preflight or --closed")
