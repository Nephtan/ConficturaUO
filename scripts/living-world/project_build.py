"""Run VS project hygiene in an isolated copy. A successful result is not a runtime compile."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
import zipfile

import lab


def write(meta, file):
    with file.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(meta, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def main(label, intended):
    lab.preflight()
    lab.require(re.fullmatch("ide[0-9]{2,4}", label), "New hygiene ID")
    receipt = lab.scratch / (label + ".json")
    lab.require(not receipt.exists(), "Used hygiene ID")
    head = lab.git("rev-parse", "HEAD")
    paths = set(filter(None, lab.git("diff", "--name-only", "HEAD", "--", "Data").splitlines()))
    paths.update(lab.git("ls-files", "--others", "--exclude-standard", "--", "Data").splitlines())
    lab.require(paths == set(intended), "Unexpected Data changes")
    meta = dict(source=head, overlays={}, start=lab.utc(), driver=lab.sha(Path(__file__)), success=False)
    with lab.exclusive() as used:
        try:
            env = lab.environment(lab.stage)
            archive = lab.safe(lab.stage / "ide.zip")
            lab.git("archive", "--format=zip", "-0", "-o", str(archive), head, "Data/Scripts",
                    "Data/System/Source", "ConficturaUO.sln", "*.dll")
            with zipfile.ZipFile(archive) as files:
                for name in files.namelist():
                    lab.require(not Path(name).anchor and ".." not in Path(name).parts and
                                not {"saves", "logs", "accounts.xml"}.intersection(name.lower().split("/")),
                                "Unexpected archive path")
                files.extractall(lab.stage)
            archive.unlink()
            meta["before"] = lab.truth(lab.stage)
            for path in sorted(paths):
                src = lab.root / path
                lab.require(path.startswith(lab.SCRIPT) and path.endswith((".cs", ".csproj")) and
                            src.resolve() == src and src.is_file(), "Unreviewed project input")
                target = lab.safe(lab.stage / path)
                target.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(src, target)
                meta["overlays"][path] = lab.sha(target)
                lab.require(lab.sha(src) == meta["overlays"][path], "Project input drift")
            meta["after"] = lab.truth(lab.stage)
            lab.require(lab.git("rev-parse", "HEAD") == head and meta["after"] == lab.truth(lab.root) and
                        used + lab.usage([lab.stage]) + 600*lab.MiB < 4*lab.GiB, "Project mismatch or capacity")
            args = ["ConficturaUO.sln", "/t:Scripts", "/p:Platform=Any CPU", "/p:Configuration=Release",
                    "/p:UseSharedCompilation=false", "/nr:false", "/m:1", "/v:minimal", "/nologo"]
            meta.update(buildTool=lab.sha(lab.MSBUILD), args=args)
            lab.command([str(lab.MSBUILD)] + args, "project.log", env)
            for f in ("Data/System/Source/bin/Release/ConficturaServer.exe", "Data/Scripts/bin/Release/ClassLibrary.dll"):
                meta[f] = lab.sha(lab.safe(lab.stage / f))
            meta["success"] = True
        finally:
            log = lab.safe(lab.stage / "project.log")
            if log.exists():
                messages = log.read_bytes()
                meta["messages"] = hashlib.sha256(messages).hexdigest()
                meta["warnings"] = sorted(re.findall(r"warning ([A-Z]+[0-9]+):", messages.decode(errors="ignore")))
                meta["errors"] = sorted(re.findall(r"error ([A-Z]+[0-9]+):", messages.decode(errors="ignore")))
            meta["end"] = lab.utc()
            write(meta, receipt)
    print(label, meta["after"], len(meta["warnings"]), "warnings", meta["errors"], meta["success"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
