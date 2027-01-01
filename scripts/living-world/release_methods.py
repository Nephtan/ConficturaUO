"""Reproduce the earlier inv07 audit and compare the selected M4-205 package to both trees."""
from collections import Counter, defaultdict
import gzip
import io
from pathlib import Path
import re
import shutil
import subprocess
import sys

import candidate_image as image
import inventory
import lab

EVIDENCE = lab.root/"docs/living-world/evidence"
EARLIER = "228b56bbe0e53e76e81c854c56cf327ebd0a339c"
CURRENT = image.RECOVERY.commit
NAME = "inv08-methods.tsv.gz"


def inputs(revision):
    diff = image.source.git("diff", "--raw", "-z", "--no-abbrev", "--no-renames", image.BASE,
                            revision, "--", "Data").decode().split("\0")
    assert diff.pop() == "" and len(diff) % 2 == 0
    result = []
    for stat, path in zip(diff[::2], diff[1::2], strict=True):
        if not path.lower().endswith(".cs"):
            continue
        assert path.startswith(("Data/Scripts/", "Data/System/Source/")) and not re.search(r"[\r\n\t]", path)
        _, _, before, after, status = stat.split()
        assert status in ("A", "M") and after.strip("0")
        if status == "M":
            result.append((image.BASE[:8], path, before))
        result.append((revision[:8], path, after))
    return result


def rebuild():
    lab.preflight()
    data = inputs(EARLIER) + inputs(CURRENT)
    rows = sorted(set(data))
    blobs = sorted({r[2] for r in rows})
    assert all(re.fullmatch("[0-9a-f]{40}", b) for b in blobs)
    with lab.exclusive():
        directory = lab.stage
        env = lab.environment(directory)
        batch = io.BytesIO(subprocess.check_output(["git","cat-file","--batch"], cwd=lab.root,
                           input=("".join(b+"\n" for b in blobs)).encode(), timeout=120))
        for name in blobs:
            actual, kind, n = batch.readline().split()
            assert actual.decode() == name and kind == b"blob"
            raw = batch.read(int(n))
            assert len(raw) == int(n) and batch.read(1) == b"\n"
            (directory/name).write_bytes(raw)
        assert not batch.read()
        (directory/"inputs.tsv").write_bytes("".join("\t".join(r)+"\n" for r in rows).encode())
        for dll in inventory.roslyn.glob("*.dll"):
            shutil.copyfile(dll, directory/dll.name)
        shutil.copyfile(inventory.roslyn/"csc.exe.config", directory/"MethodSites.exe.config")
        refs = ("Microsoft.CodeAnalysis","Microsoft.CodeAnalysis.CSharp","System.Collections.Immutable",
                "System.Reflection.Metadata","System.Memory","System.Runtime.CompilerServices.Unsafe")
        lab.command([str(inventory.roslyn/"csc.exe"), "/nologo", "/platform:x64", "/optimize+",
                     "/out:MethodSites.exe", "/reference:"+str(inventory.framework/"Facades/netstandard.dll")]
                    + ["/reference:"+r+".dll" for r in refs] + [str(lab.here/"MethodSites.cs.txt")], "build.log", env)
        lab.command([str(directory/"MethodSites.exe")], "methods.log", env)
        result = (directory/"methods.tsv").read_text(encoding="utf8").splitlines()
    grouped = defaultdict(list)
    for row in result:
        grouped[tuple(row.split("\t")[:3])].append(row)
    assert set(grouped) == set(rows)
    prior = gzip.decompress((EVIDENCE/"inv07-methods.tsv.gz").read_bytes())
    assert image.digest(prior) == "d64242f44d7d114bc12abd0c123a991155fd9a339fa2a487a4b6d8068d0e77c9"
    expected = Counter(prior.decode().splitlines())
    seen = Counter(line for key in inputs(EARLIER) for line in grouped[key])
    assert expected == seen, ((expected-seen).most_common(2), (seen-expected).most_common(2))
    print("Reproduced inv07", len(expected), "unique rows", expected.total(), "positions")
    return "".join(line+"\n" for key in inputs(CURRENT) for line in grouped[key]).encode()


def read(data, revision):
    methods = defaultdict(Counter)
    trees = []
    current = None
    for line in data.decode().splitlines():
        r = line.split("\t")
        if len(r) == 4 and r[3] == "tree":
            current = tuple(r[:3])
            trees.append(current)
        else:
            assert tuple(r[:3]) == current and len(r) == 8 and re.fullmatch("[0-9a-f]{64}",r[7])
            assert int(r[6]) >= int(r[5]) > 0
            methods[(r[1],r[4])][r[0],r[7]] += 1
    assert Counter(trees) == Counter(inputs(revision))
    def side(key, tag):
        return Counter({h:n for (s,h),n in methods[key].items() if s == tag[:8]})
    changed = {k:(side(k,image.BASE),side(k,revision)) for k in methods
               if side(k,image.BASE) != side(k,revision)}
    print(revision[:8], len(trees), "file cuts", len(methods), "method keys", len(changed), "different")
    return changed


def summary(raw):
    earlier = read(gzip.decompress((EVIDENCE/"inv07-methods.tsv.gz").read_bytes()), EARLIER)
    later = read(raw, CURRENT)
    assert len(earlier) == 139
    updates = []
    for path, signature in sorted(set(earlier) | set(later)):
        key = path, signature
        if earlier.get(key) != later.get(key):
            updates.append((path,signature))
    print("Changed differences since inv07",len(updates), Counter(sig.split("::")[1].split("(")[0] for _,sig in updates))
    return dict(sha256=image.digest(raw), rows=raw.count(b"\n"), different=len(later),
                relativeToEarlier=updates)


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] in ([],["--emit"],["--rebuild"])
    if sys.argv[1:]:
        data = rebuild()
        summary(data)
        if sys.argv[1] == "--emit":
            with (lab.scratch/NAME).open("xb") as stream:
                stream.write(gzip.compress(data, mtime=0))
        else:
            assert gzip.decompress((EVIDENCE/NAME).read_bytes()) == data
    else:
        summary(gzip.decompress((EVIDENCE/NAME).read_bytes()))
