"""Release discovery against the selected candidate package, never a server launch.

The pinned Roslyn scanner sees all three input layers. References are syntax-only.
Retain multiplicity when comparing sites. A matching registration does not establish
that the callback body, callers or eligibility rules remained the same.
"""
from collections import Counter, defaultdict
import gzip
import io
import json
from pathlib import Path
import re
import sys
import zipfile

import candidate_image as image
import check_actors
import inventory
import lab
import vendor_sources

EVIDENCE = lab.root/"docs/living-world/evidence"
HEADER = "side\tcategory\tlayer\tfile\tline\tcolumn\tkind\towner\tmethod\tname\tbinding\tinfo\n"
BUILD = image.SPEECH


def native(row):
    layer, _, _, _, kind, _, signature, name, _, _ = row
    if layer == "upstream":
        return None
    if kind in ("subscription", "type"):
        return kind
    if kind == "ctor" and "Server.Serial" in signature:
        return "serialCtor"
    if kind == "call" and name.startswith("Register"):
        return "register"
    if kind in ("hook", "override", "method") and name in (
            "Initialize", "Configure", "Serialize", "Deserialize", "OnResponse"):
        return name


def expand(label, meta, section):
    payload = gzip.decompress((lab.scratch/(label+"-"+section+".tsv.gz")).read_bytes())
    proof = meta[section]
    assert image.digest(payload) == proof["sha256"] and payload.count(b"\n") == proof["entries"]
    return payload


def sites(label, meta):
    found = defaultdict(list)
    for line in io.TextIOWrapper(io.BytesIO(expand(label, meta, "sites")), encoding="utf-8-sig"):
        row = line.rstrip("\n").split("\t")
        category = native(row)
        if category:
            found[(category, *row[:2], *row[4:])].append((category, *row))
    return found


def compare(before, after):
    changes = []
    for side, left, right in (("removed", before, after), ("added", after, before)):
        for key in sorted(left):
            for occurrence in left[key][len(right.get(key, ())):]:
                changes.append((side, *occurrence))
    return changes


def history():
    def old(label):
        return json.loads((EVIDENCE/(label+".json")).read_bytes())
    original = old("inv07")
    assert original["source"] == image.BASE
    base = sites("inv07", original)
    mid = sites("inv06", old("inv06"))
    archived = gzip.decompress((EVIDENCE/"inv07-sites-delta.tsv.gz").read_bytes()).decode().splitlines()
    assert archived[0] == HEADER.rstrip("\n")
    assert sum(map(len, base.values())) == 46288 and sum(map(len, mid.values())) == 46685
    old_changes = compare(base, mid)
    assert Counter("\t".join(row) for row in old_changes) == Counter(archived[1:])
    print("Reconciled", len(old_changes), "historical site differences")
    return base, mid


def emit(path, raw):
    with path.open("xb") as sink:
        sink.write(gzip.compress(raw, compresslevel=6, mtime=0))
    assert gzip.decompress(path.read_bytes()) == raw
    return dict(file=path.name, sha256=image.digest(raw), rows=raw.count(b"\n")-1)


def discovery(label):
    lab.preflight()
    assert re.fullmatch("inv[0-9]{2,4}", label) and not lab.git("status", "--porcelain")
    assert lab.git("rev-parse","HEAD:Data") == BUILD.tree
    output = lab.scratch/(label+".json")
    assert not list(lab.scratch.glob(label+"-*")) and not output.exists()
    assert not list(EVIDENCE.glob(label+"-*")) and not (EVIDENCE/output.name).exists()
    meta = dict(source=BUILD.commit, data=BUILD.tree, package=BUILD.archive, started=lab.utc(),
                revision=lab.git("rev-parse","HEAD"), runner=lab.sha(Path(__file__)),
                scanner=lab.sha(Path(inventory.__file__)))
    with lab.exclusive() as other:
        files, _ = image.assemble(BUILD)
        record, _, _ = image.inputs(BUILD)
        image.matches(BUILD.local.read_bytes(), files)
        stock = image.tree(image.BASE)
        # Re-stage from the delivery members after exact archive readback.
        with zipfile.ZipFile(BUILD.local) as archive:
            stock.update({name:archive.read(name) for name in archive.namelist()})
        assert image.inventory(stock) == record["candidate"]
        folder = lab.stage
        env = lab.environment(folder)
        for name, data in stock.items():
            dest = lab.safe(folder/name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
        assert other + lab.usage([folder]) + 600*lab.MiB < 4*lab.GiB
        inventory.check_reference(meta)
        inventory.scan(folder, meta, folder/image.PROGRAM, env, True, True)
        assert meta["exe"] == record["exe"] and meta["files"] == dict(core=120, script=6770, upstream=45)
        assert meta["truth"] == dict(runtime=6770, project=6770, duplicates=0, missing=[], unlisted=[])
        assert all(lab.sha(folder/name) == image.digest(data) for name,data in stock.items())
        inventory.reduce(folder, meta, label)
        assert meta["referenceJoin"]["missing"] == meta["referenceJoin"]["added"] == 0
        for key in ("actors", "vendors"):
            raw = (folder/(key+".tsv")).read_bytes()
            assert raw.startswith(b"file\tline\tcolumn")
            meta[key] = emit(lab.scratch/(label+"-"+key+".tsv.gz"), raw)
        meta["peakObservedMiB"] = round((other+lab.usage([folder]))/lab.MiB, 1)
        meta["ended"] = lab.utc()
        with output.open("xb") as stream:
            stream.write(image.encoded(meta))
    summarize(label, True)


def same_driver(meta, old, field, name):
    raw = (lab.here/(name+".txt")).read_bytes()
    assert image.digest(raw) == meta[field][name]
    lf = raw.replace(b"\r\n", b"\n")
    assert raw in (lf,lf.replace(b"\n",b"\r\n"))
    assert old[field][name] in (image.digest(lf),image.digest(lf.replace(b"\n",b"\r\n")))


def summarize(label, write):
    assert re.fullmatch("inv[0-9]{2,4}", label)
    path = lab.scratch/(label+".json")
    meta, rows = check_actors.read(path)
    assert meta["source"] == BUILD.commit and meta["data"] == BUILD.tree and meta["package"] == BUILD.archive
    assert meta["exe"] == image.SHA and meta["files"] == meta["representedFiles"]
    before, mid = history()
    current = sites(label, meta)
    expand(label, meta, "calls")
    print("Selected native sites", sum(map(len, current.values())))
    delta = compare(before, current)
    print("Changes vs main", Counter((r[0],r[1]) for r in delta))
    print("Changes vs inv06", Counter((r[0],r[1]) for r in compare(mid, current)))
    out = (HEADER+"".join("\t".join(r)+"\n" for r in delta)).encode()
    target = lab.scratch/(label+"-sites-delta.tsv.gz")
    if write:
        emit(target, out)
    assert gzip.decompress(target.read_bytes()) == out
    print("Native site delta",len(delta),image.digest(out))
    decisions = check_actors.analyze(meta, rows, source_check=True)
    previous, old = check_actors.read(EVIDENCE/"inv06.json")
    same_driver(meta,previous,"actorDriver","AISurvey.cs")
    def diff(key, old_rows, new_rows, ignore):
        def project(row):
            return tuple((k,v) for k,v in row.items() if k not in ignore)
        a,b = [Counter(project(x) for x in seq) for seq in (old_rows, new_rows)]
        print(key, "matched", (a&b).total(), "removed", (a-b).total(), "added", (b-a).total())
    diff("Actor sites",old,rows,("line","column"))
    old_decisions = check_actors.analyze(previous, old)
    diff("AI decisions",old_decisions,decisions,("sites",))
    vendor = json.loads((EVIDENCE/"inv04.json").read_bytes())
    same_driver(meta,vendor,"vendorDriver","VendorSurvey.cs")
    past = vendor_sources.table(EVIDENCE/"inv04.json")
    shops = vendor_sources.table(path)
    diff("Vendor sites",past,shops,("line","column"))
    vendor_sources.describe(shops, vendor_sources.compiled(shops))


if __name__ == "__main__":
    if sys.argv[3:] == ["--recovery"]:
        BUILD = image.RECOVERY
        sys.argv.pop()
    if __debug__ and sys.argv[1:] == ["--history"]:
        history()
    elif __debug__ and len(sys.argv) == 3 and sys.argv[1] == "--scan":
        discovery(sys.argv[2])
    elif __debug__ and len(sys.argv) == 3 and sys.argv[1] == "--read":
        summarize(sys.argv[2], False)
    else:
        raise SystemExit("--history or --scan/--read invNN [--recovery]")
