"""Check the selected Release program and stock scripts through Core.Main, with no world."""
from collections import Counter
import json
import re
import subprocess
import sys

import candidate_image as image
import lab

ARGS = ["-service", "-nocache", "-compileonly"]
MARKER = "Scripts: Compile-only verification completed successfully."


def inputs(build=image.SPEECH):
    assert lab.git("rev-parse","HEAD:Data")==build.tree
    payload, _ = image.assemble(build)
    receipt, exe, cfg = image.inputs(build)
    image.matches(build.local.read_bytes(), payload)
    files = image.tree(image.BASE)
    files.update(payload)
    scripts = {k:v for k,v in files.items() if k.startswith("Data/Scripts/") and k.lower().endswith(".cs")}
    assert len(scripts)==6770 and image.inventory(scripts)==receipt["scripts"]
    assert sorted(scripts)==sorted(lab.git("ls-files","-z","Data/Scripts/*.cs").strip("\0").split("\0"))
    staged = {image.PROGRAM:exe, image.CONFIG:cfg, **scripts}
    for name, digest in receipt["dependencies"].items():
        assert image.digest(files[name])==digest
        staged[name] = files[name]
    references = "Data/System/CFG/Assemblies.cfg"
    staged[references] = files[references]
    assert len(staged)==len({key.casefold() for key in staged})==6777
    return staged


def check(lines, exit_code):
    assert exit_code==0 and sum(MARKER in line for line in lines)==1
    assert any("64-bit processor" in line for line in lines)
    assert any("Core: Running with arguments:" in line and all(flag in line.split() for flag in ARGS)
               for line in lines)
    assert not any(word in line for word in ("no files found.", "Errors:", "failed to compile")
                   for line in lines)
    warnings = Counter(re.findall(r"\b(CS\d+): Line \d+:", "\n".join(lines)))
    return dict(exit=exit_code,marker=MARKER,compiler=dict(sorted(warnings.items())),
                diagnostics=sum(warnings.values()),serialization=sum("Warning: " in line for line in lines))


def run(build=image.SPEECH):
    lab.preflight()
    with lab.exclusive() as used:
        stage = lab.stage
        env = lab.environment(stage)
        files = inputs(build)
        for name, data in files.items():
            path = lab.safe(stage/name)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(data)
        before = {p.relative_to(stage).as_posix():lab.sha(p) for p in stage.rglob("*") if p.is_file()}
        assert before=={key:image.digest(data) for key,data in files.items()}
        assert used+lab.usage([stage])+600*lab.MiB < 4*lab.GiB
        result = subprocess.run([stage/image.PROGRAM,*ARGS],cwd=stage,env=env,stdin=subprocess.DEVNULL,
                                capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=180)
        lines = (stage/"Data/Logs/Console.log").read_text("utf-8-sig",errors="replace").splitlines()
        evidence = check(lines,result.returncode)
        assert all(lab.sha(stage/name)==value for name,value in before.items())
        assert all(not (stage/name).exists() for name in ("Saves","Backups","ShardfolkState","Info"))
        output = stage/"Data/Data.bin"
        assert image.regular(output)>0
        trace = dict(archive=build.archive,program=image.SHA,inputs=image.digest(image.encoded(before)),
                     data=build.tree,files=len(before),scripts=6770,command=ARGS,assembly=lab.sha(output),
                     **evidence)
    lab.available(lab.port)
    assert not stage.exists()
    print(json.dumps(trace,sort_keys=True))


if __name__=="__main__":
    versions = {"--guided":image.GUIDED, "--roster":image.ROSTER, "--recovery":image.RECOVERY}
    if not __debug__ or sys.argv[1:2] not in (["--inputs"],["--compile"]) or sys.argv[2:] not in ([], *([key] for key in versions)):
        raise SystemExit("--inputs or --compile followed by optional --recovery, --roster or --guided")
    build = versions.get(sys.argv[2] if sys.argv[2:] else "",image.SPEECH)
    if sys.argv[1]=="--inputs":
        print("Inputs only",len(inputs(build)))
    else:
        run(build)
