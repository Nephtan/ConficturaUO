"""Keep the permanent Git archive and a small, verifiable receipt in place of a lab duplicate."""
import gzip
from hashlib import sha256
import json
import msvcrt
from pathlib import Path
import re
import stat
import subprocess
import sys

import lab

ARCHIVES = lab.root / "docs/living-world/evidence"


def verify_path(file, parent):
    info = file.lstat()
    lab.require(file.is_file() and file.parent == parent and file.resolve() == file and
                info.st_nlink == 1 and not info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, "Unexpected link")


def representation(path, saved):
    # Require the published blob in both Git and the clean checkout, not just an adjacent file.
    verify_path(saved,ARCHIVES)
    archive = saved.read_bytes()
    key = "HEAD:" + saved.relative_to(lab.root).as_posix()
    obj = subprocess.check_output(["git","cat-file","blob",key],cwd=lab.root)
    lab.require(obj == archive, "Uncommitted evidence")
    return (archive if path.suffix == ".gz" else gzip.decompress(archive)), sha256(archive).hexdigest()


def candidates():
    total = 0
    selected = []
    for path in sorted(lab.scratch.iterdir(),key=lambda p:p.name):
        match = re.fullmatch(r"(lw[0-9]{2,3})\.json(?:\.gz)?",path.name)
        if not match or path.lstat().st_size < 128*1024:
            continue
        saved = ARCHIVES/(match[1]+".json.gz")
        if not saved.is_file():
            continue
        verify_path(path,lab.scratch)
        buf = path.read_bytes()
        capture = saved.read_bytes()
        if buf == (capture if path.suffix == ".gz" else gzip.decompress(capture)):
            selected.append((len(buf),path,saved,sha256(buf).hexdigest()))
    found = []
    for size,path,saved,digest in sorted(selected,reverse=True):
        buf,pin = representation(path,saved)
        lab.require(len(buf) == size and sha256(buf).hexdigest() == digest,"Cannot reconstruct")
        found.append(dict(path=path.name,bytes=size,sha256=digest,archive=saved.name,archiveSHA256=pin))
        total += size
        if total >= 120*lab.MiB or len(found) == 60:
            break
    lab.require(found and len(found) <= 60, "Unexpected receipt count")
    return found


def main():
    lab.preflight()
    lab.require(__debug__ and (sys.argv[1:] == ["--plan"] or len(sys.argv)==3 and sys.argv[1]=="--compact"),
                "Use --plan or --compact with the exact plan digest")
    with (lab.scratch / "guard").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        lab.available(lab.port)
        lab.require(not list(lab.scratch.glob("run-*")) and not list(lab.root.glob("lwtmp*")), "Active trial")
        selected = candidates()
        pin = sha256(json.dumps(selected,sort_keys=True).encode()).hexdigest()
        print(pin,len(selected),sum(r["bytes"] for r in selected))
        print(" ".join(r["path"] for r in selected))
        if sys.argv[1:] == ["--plan"]:
            return
        lab.require(sys.argv[2] == pin and not lab.git("status","--porcelain"),"Unreviewed plan")
        for entry in selected:
            path = lab.scratch/entry["path"]
            saved = ARCHIVES/entry["archive"]
            original, digest = representation(path,saved)
            verify_path(path,lab.scratch)
            lab.require(digest == entry["archiveSHA256"] and sha256(original).hexdigest() == entry["sha256"] and
                        original == path.read_bytes(), "Changed duplicate")
            # Retain the consumed name and exact reconstruction recipe. Partial results never look like test data.
            encoded = (json.dumps(dict(retained=entry,plan=pin),sort_keys=True)+"\n").encode()
            pending = path.with_suffix(path.suffix+".retaining")
            with pending.open("xb") as stream:
                stream.write(gzip.compress(encoded,mtime=0) if path.suffix == ".gz" else encoded)
            verify_path(pending,lab.scratch)
            verify_path(path,lab.scratch)
            lab.require(original == path.read_bytes() and lab.sha(saved) == digest, "Changed during publication")
            pending.replace(path)
            proof = path.read_bytes()
            lab.require((gzip.decompress(proof) if path.suffix==".gz" else proof) == encoded and
                        sha256(representation(path,saved)[0]).hexdigest() == entry["sha256"], "Receipt failed")
        print("Verified all original bytes after compaction. Archive and slot names unchanged.")


if __name__ == "__main__":
    main()
