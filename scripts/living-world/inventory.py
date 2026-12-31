"""Phase 01. Rebuild source and upstream joins in one disposable non-running Roslyn stage."""
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import sys
from urllib.parse import unquote
from xml.etree import ElementTree
import zipfile

import lab

roslyn = lab.MSBUILD.parent / "Roslyn"
framework = Path(r"C:\Program Files (x86)\Reference Assemblies\Microsoft\Framework\.NETFramework\v4.8")
driver = lab.research / "Lab/Discover.cs"
contracts = lab.research / "Evidence/01/reference-contracts-s2.json"
historical = lab.research / "Evidence/01/reference-sites-s2.tsv"
require = lab.require


def check_reference(meta):
    require(lab.sha(driver) == "2a510fdbb429a3f161dc18ef4a0eb41ec81a91c4872f3408f28535abd77db208",
            "Scanner changed")
    labels = lab.research / "Lab/parity.py"
    require(lab.sha(labels) == "44ae6840c798478f1de83aa0b76fb8defc90b9274b27562d522a5abf37ce9ffb",
            "Review classification rules")
    rows = json.loads(contracts.read_text(encoding="utf-8-sig"))
    reference = {p.relative_to(lab.research).as_posix(): lab.sha(p)
                 for p in (lab.research / "Reference").rglob("*") if p.is_file()}
    require(len(rows) == len(reference) == len({r["id"] for r in rows}) == 52 and
            all(reference.get(r["source"]) == r["sha"] for r in rows), "Reference inputs changed")
    meta["reference"] = dict(root=hashlib.sha256(json.dumps(reference, sort_keys=True).encode()).hexdigest(),
                             contracts=lab.sha(contracts), sites=lab.sha(historical),
                             inputs=len(rows), phases=Counter(r["phase"] for r in rows), labels=lab.sha(labels))
    return sorted(k for k in reference if k.endswith(".cs"))


def build(folder, meta, actors=False, vendors=False):
    package = folder / "source.zip"
    lab.git("archive", "--format=zip", "-0", "-o", str(package), meta["source"], "Data", "*.dll")
    with zipfile.ZipFile(package) as z:
        for name in z.namelist():
            require(not Path(name).anchor and ".." not in Path(name).parts and
                    not set(name.lower().split("/")).intersection({"saves", "accounts.xml", "logs", "backups"}),
                    "Unexpected input")
        z.extractall(folder)
    package.unlink()
    env = lab.environment(folder)
    core = folder / "Data/System/Source"
    project = core / "Server.csproj"
    lab.command([str(lab.MSBUILD), str(project), "/nologo", "/v:minimal", "/nr:false", "/t:Rebuild",
                 "/p:Configuration=Release", "/p:Platform=x86", "/p:UseSharedCompilation=false",
                 "/p:ImportDirectoryBuildProps=false", "/p:ImportDirectoryBuildTargets=false"], "build.log", env)
    exe = core / "bin/Release/ConficturaServer.exe"
    scan(folder, meta, exe, env, actors, vendors)


def scan(folder, meta, exe, env, actors, vendors):
    """Read a prepared input tree with the exact matching core as the script reference."""
    core = folder / "Data/System/Source"
    project = core / "Server.csproj"
    meta.update(exe=lab.sha(exe), truth=lab.truth(folder), driver=lab.sha(driver),
                compiler=lab.sha(roslyn / "csc.exe"))
    for dll in roslyn.glob("*.dll"):
        shutil.copyfile(dll, folder / dll.name)
    shutil.copyfile(roslyn / "csc.exe.config", folder / "Discover.exe.config")
    refs = ["Microsoft.CodeAnalysis", "Microsoft.CodeAnalysis.CSharp", "System.Collections.Immutable",
            "System.Reflection.Metadata", "System.Memory", "System.Runtime.CompilerServices.Unsafe"]
    sources = [str(driver)]
    if actors or vendors:
        # Both read-only extensions run on the same immutable script compilation.
        check_reference(meta)
        extensions = (["AISurvey"] if actors else []) + (["VendorSurvey"] if vendors else [])
        text = driver.read_text("utf-8-sig")
        anchor = "                    Inspect(tree,comp.GetSemanticModel(tree),layer);"
        require(text.count(anchor) == 1, "Semantic scanner hook drift")
        calls = "".join('\n                if (layer=="script") ' + name + '.Save(comp);' for name in extensions)
        (folder / "Discover.cs").write_text(text.replace(anchor, anchor + calls), encoding="utf8", newline="\n")
        sources = ["Discover.cs"]
        for name in extensions:
            shutil.copyfile(lab.here / (name + ".cs.txt"), folder / (name + ".cs"))
            sources.append(name + ".cs")
        for name in extensions:
            meta["actorDriver" if name == "AISurvey" else "vendorDriver"] = {
                key: lab.sha(folder / key) for key in ("Discover.cs", name + ".cs")}
    lab.command([str(roslyn / "csc.exe"), "/nologo", "/platform:x64", "/optimize+", "/out:Discover.exe",
                 "/langversion:latest", "/reference:" + str(framework / "Facades/netstandard.dll")] +
                ["/reference:" + r + ".dll" for r in refs] + sources, "scanner.log", env)
    xml = ElementTree.parse(project)
    names = {n.attrib["Include"].split(",")[0] + ".dll" for n in xml.findall(".//{*}Reference")}
    names.add("mscorlib.dll")
    names.update(s.strip() for s in (folder / "Data/System/CFG/Assemblies.cfg").read_text().splitlines()
                 if s.strip().endswith(".dll") and not s.startswith("#"))
    inputs = []
    for name in sorted(names):
        path = framework / name if (framework / name).exists() else folder / name
        require(path.is_file(), "Missing assembly")
        inputs.append("ref\t" + str(path))
    corefiles = [core / unquote(n.attrib["Include"]) for n in xml.findall(".//{*}Compile")]
    scripts = sorted((folder / lab.SCRIPT).rglob("*.cs"))
    upstream = [lab.research / k for k in check_reference(meta)]
    manifest = []
    for layer, base, files in (("core", folder, corefiles), ("script", folder, scripts),
                               ("upstream", lab.research, upstream)):
        for p in files:
            rel = p.relative_to(base)
            if set(rel.parts) & {"obj", "bin"}:
                continue
            inputs.append("\t".join((layer, rel.as_posix(), str(p))))
            manifest.append("\t".join((layer, rel.as_posix(), lab.sha(p))))
    require(len(set(manifest)) == len(manifest), "Duplicate inputs")
    meta["files"] = dict(Counter(x.split("\t")[0] for x in manifest))
    meta["manifest"] = hashlib.sha256("\n".join(manifest).encode()).hexdigest()
    (folder / "inputs.tsv").write_text("\n".join(inputs) + "\n", encoding="utf8")
    print("Scanning", meta["files"], flush=True)
    lab.command([str(folder / "Discover.exe"), "inputs.tsv", str(exe)], "scan.log", env)
    require((folder / "problems.tsv").stat().st_size == 0, "Semantic diagnostics")
    print((folder / "scan.log").read_text(), flush=True)


def reference_row(fields, mapping):
    # Reproduce parity.py's published taxonomy. Do not collapse distinct source positions.
    layer, file, line, column, kind, owner, member, name, related, detail = fields
    group = Path(file).stem
    descriptor = mapping[file]
    phase, target = descriptor["phase"], descriptor["target"]
    if group in ("BotConfig", "PartyConfig") and kind == "field":
        kind = "option"
        detail = (lab.research / file).read_text(encoding="utf-8-sig").splitlines()[int(line)-1].strip()
        detail = detail.replace("\t", " ")
        if name.startswith("Llm"):
            phase, target = "10", "DialogueProvider"
    elif kind == "call" and name.startswith("Register"):
        kind = "registration"
    elif group.startswith("BotsPanel") and kind in ("field", "case", "enum", "call", "method", "override", "hook"):
        kind = "panel-" + kind
    identity = "-".join(["UP", group, kind, line, column])
    return identity, file, line, column, kind, owner, member, name, target, phase, identity + "-check", detail


def reduce(folder, meta, label):
    refs, sites = Counter(), Counter()
    mapping = {r["source"]: r for r in json.loads(contracts.read_text(encoding="utf-8-sig"))}
    changes = Counter()
    with historical.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
        require(len(rows) == len({r["id"] for r in rows}) == len({r["check"] for r in rows}), "Multiple tests")
        for r in rows:
            refs[tuple(r.values())] += 1
    kinds = {layer: Counter() for layer in ("core", "upstream", "script")}
    files = Counter()
    calls = Counter()
    for name in ("sites", "calls"):
        path = folder / (name + ".tsv")
        target = lab.scratch / (label + "-" + name + ".tsv.gz")
        require(not target.exists(), "Existing index")
        lines = 0
        with path.open(encoding="utf-8-sig") as f, gzip.open(target, "xt", encoding="utf8", compresslevel=2) as out:
            for line in f:
                fields = line.rstrip("\n").split("\t")
                if name == "sites":
                    layer, file, line_num, column, kind, owner, member, method, target_symbol, detail = fields
                    kinds[layer][kind] += 1
                    files[(layer, file)] += 1
                    if layer == "upstream":
                        published = reference_row(fields, mapping)
                        if published[4] != kind:
                            changes[published[4]] += 1
                        sites[published] += 1
                else:
                    file, line_num, owner, member, reference, signature = fields
                    calls["Shardfolk" if "/Shardfolk/" in file else "other"] += 1
                lines += 1
                out.write(line)
        meta[name] = {"entries": lines, "sha256": lab.sha(path)}
    meta.update(kinds=kinds, callers=calls, representedFiles=Counter(k[0] for k in files),
                referenceJoin=dict(original=sum(refs.values()), rebuilt=sum(sites.values()), classified=changes,
                                   missing=sum((refs-sites).values()), added=sum((sites-refs).values())))
    print(meta["referenceJoin"], meta["sites"]["entries"], meta["calls"]["entries"])
    if refs != sites:
        print("Missing and new IDs", [row[0] for row in (refs-sites)][:2], [row[0] for row in (sites-refs)][:2])


def main():
    actors = sys.argv[1:2] == ["--actors"]
    vendors = sys.argv[1:2] == ["--vendors"]
    label, = sys.argv[2 if actors or vendors else 1:]
    lab.preflight()
    require(re.fullmatch("inv[0-9]{1,4}", label), "Fresh inventory label")
    output = lab.scratch / (label + ".json")
    require(not output.exists(), "Existing run")
    meta = dict(source=lab.git("rev-parse", "HEAD"), started=lab.utc(), runner=lab.sha(Path(__file__)))
    check_reference(meta)
    with lab.exclusive() as other:
        build(lab.stage, meta, actors, vendors)
        reduce(lab.stage, meta, label)
        if actors or vendors:
            section = "actors" if actors else "vendors"
            source = lab.stage / (section + ".tsv")
            dest = lab.scratch / (label + "-" + section + ".tsv.gz")
            raw = source.read_bytes()
            require(not dest.exists() and raw.startswith(b"file\tline\tcolumn"), "Semantic survey output")
            with dest.open("xb") as out:
                out.write(gzip.compress(raw, mtime=0))
            meta[section] = dict(file=dest.name, sha256=lab.sha(source), rows=len(raw.splitlines())-1)
        meta["peakObservedMiB"] = round((other+lab.usage([lab.stage]))/lab.MiB, 1)
        meta["ended"] = lab.utc()
        output.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    require(meta["referenceJoin"]["missing"] == meta["referenceJoin"]["added"] == 0, "Review reference drift")


if __name__ == "__main__":
    main()
