"""Reconcile the M4-220 package with the fixed M4-212 review and subsequent cases.

Read-only inputs. No server, world, account, client, provider or network access.
The local reader presents observations. It cannot certify a release.
"""
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import re
import sys
import tempfile

import release_review as prior
from release_review import check, digest, encoded, git, read
from handoff_page import page, validate_page


SOURCE = "d74f80293c4bab9fa9587391c23c3c63d275e988"
BUILD = prior.image.ROSTER
EXE = prior.image.SHA
POINTER = "079619f1d7590bf1ae717486f95400dd974c1964020ac3e1d73548cd43822218"
BASE = "15ebd3af9794512b26a0d5905e03927995ab5ad7a6b4b3a74c50a15796e924ed"
ACTIONS = "m4-235-interactions.tsv"
OUTPUT = "m4-235-review.json"
ADVERSE = {457, 459, 460, 461, 462, 463, 464, 468}
GROUPS = dict(checks=34, additional=16, stories=6, phases=13, world=4, interactions=91)
OPEN = {"blindedObservation", "independentTesters", "cloudflareFreeLive"}
PARTY = {
    "Arrival": ("road.join",), "AskForRoom": ("road.room",),
    "JoinedFight": ("road.before", "road.warn", "road.confirm", "road.contest"),
    "Approach": ("night.exit",), "TravelTogether": ("night.exit",)
}


def document(name):
    return git("show", SOURCE+":docs/living-world/"+name)


def artifact(name):
    return json.loads(read(prior.SEALED/name))


def files_at_cut():
    result = {}
    for line in git("ls-tree", "-z", SOURCE+":docs/living-world/evidence").split(b"\0"):
        if line:
            info, name = line.decode().split("\t", 1)
            result[name] = info.split()[-1]
    return result


def catalog(state, needed):
    # Keep the full historical index. Only parse run summaries for the cited cases.
    subjects = {}
    blobs = files_at_cut()
    for ident, item in state["studies"].items():
        subjects[ident] = dict(title=item["summary"], studied=item["utc"], files=item["receipts"])
    named = {f for ident in needed for f in subjects[ident]["files"]}
    names = {f for s in subjects.values() for f in s["files"]}
    check((len(subjects), len(names)) == (654, 598), "chronology at cutoff")
    result = {}
    for name in sorted(names):
        if name in named or not name.endswith(".gz"):
            item = prior.receipt(name, blobs)
            if "dataTree" in item:
                item["sameData"] = item["dataTree"] == BUILD.tree
        else:
            # Older files can expand to hundreds of MB. Stream without loading the JSON.
            path = prior.SEALED/name
            check(path.resolve() == path and path.is_file() and path.name == name, name)
            check(git_blob(path) == blobs[name], name)
            with gzip.open(path, "rb") as raw:
                h = sha256()
                for block in iter(lambda: raw.read(1024*1024), b""):
                    h.update(block)
                size = raw.tell()
            item = dict(gitBlob=blobs[name], file=path.relative_to(prior.ROOT).as_posix(),
                        raw=h.hexdigest(), bytes=size, stored=digest(path.read_bytes()))
        item["cited"] = name in named
        result[name] = item
    for n in range(455, 472):
        name = "lw%d.json.gz" % n
        item = result[name]
        selected = BUILD if n >= 461 else prior.BUILD
        item["archive"] = artifact(name)["candidate"]
        check(item["archive"] == selected.archive and item["dataTree"] == selected.tree
              and item["exe"] == EXE and item["success"] is (n not in ADVERSE), name)
        check(git("rev-parse", item["source"]+":Data").decode().strip() == selected.tree, name)
    return dict(studies=subjects, receipts=result, base=SOURCE, cited=sorted(needed),
                meaning="Paths are relative to the private repository at base. Raw means decompressed SHA-256. "
                "Text follows Git newlines. An uncited hash is provenance only. Empty studies provide no run.")


def git_blob(path):
    from hashlib import sha1
    data = path.read_bytes()
    return sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()


def cases_for(actions, baseline, rows, catalog, target, earlier, old_paths):
    result = {}
    for case in actions:
        ident = case["id"]
        check(ident not in result and case["check"] in rows and all(case.values()), ident)
        study = "M4-"+case["study"]
        name = "lw"+case["trial"]+".json.gz"
        check(name in catalog["studies"][study]["files"], ident)
        rec = catalog["receipts"][name]
        path = prior.find_source(target, case["source"])
        check(case["method"] in ("ClassicUO", "Protocol", "Server") and
              (case["method"] != "ClassicUO" or rec["clientBoots"] > 0), ident)
        if ident in baseline["interactions"]:
            before = earlier(baseline["interactions"][ident])
            check(before["source"] == path and before["receipt"] == name, ident)
            tested = before["testedBlob"]
        else:
            tested = (target if rec["sameData"] else old_paths)[path]
        selected = rec.get("archive") == BUILD.archive and rec.get("sameExe") and rec.get("sameData")
        status = "Earlier" if not selected else "Partial" if not rec["success"] else (
            "Passed" if case["method"] == "ClassicUO" else "Observed")
        check(not selected or target[path] == tested, ident)
        result[ident] = dict(case, study=study, receipt=name, source=path, status=status,
            raw=rec["raw"], runSuccess=rec["success"], testedSource=rec["source"], testedBlob=tested,
            sameFile=target[path] == tested, sameBuild=selected, candidateBlob=target[path],
            started=rec["start"], ended=rec["end"], evidence="Evidence/receipts.json")
    check(len(result) == GROUPS["interactions"], "action count")
    return result


def join_studies(state, guide, records, actions):
    gaps = prior.notes(guide, records)
    for key, row in records.items():
        row["baseline"] = dict(actual=row["actual"], state=row["state"], source=prior.CUTOFF)
        row["actual"] = gaps[key]["notes"].replace("**", "")
        row["scope"] = gaps[key]["scope"]
        links = re.findall(r"\bM4-\d+\b", row["actual"]+" "+row["scope"])
        links.extend("M4-"+a["study"] for a in actions if a["check"] == key)
        if key == "economyAndHousing":
            links.extend("HE1a HE1b HE2b HE2e Iron-43 Iron-44 Iron-47".split())
        if key == "P1":
            links.append("Iron-78")
        if key == "allHenchmen":
            links.extend(["C1", "C2"])
        row["studies"] = list(dict.fromkeys(row["studies"]+links))
        check((not row["studies"]) == (key in OPEN), key)
        if key == "regressionSuites":
            row["state"] = "Partial"  # carried forward with a source comparison, not a rerun
    needed = {k for row in records.values() for k in row["studies"]}
    needed.update("M4-"+str(n) for n in range(212,235))
    check(needed.issubset(state["studies"]), "unknown study")
    return needed


def package():
    old = prior.package()
    base = prior.verify(old)
    check(base["bundle"] == artifact(prior.RESULTS)["bundle"] == BASE, "earlier review")
    def earlier(path):
        return json.loads(old[path])

    baseline = earlier("Evidence/final.json")
    record, _, _ = prior.image.inputs(BUILD)
    manifest = document("evidence/m4-220-x64.json")
    key = digest(manifest)
    check(record == json.loads(manifest) and record["zip"] == BUILD.archive and
          git("rev-parse", SOURCE+":Data").decode().strip() == BUILD.tree, "release source")
    state = json.loads(document("Progress.json"))
    guide = document("M4-STATUS.md").decode()
    prior.crosswalk.check_ledger(state)
    prior.crosswalk.crosswalk(state, guide)
    actions = prior.table(prior.COMPONENTS) + prior.table(ACTIONS)
    records = prior.requests(state)
    catalogued = catalog(state, join_studies(state, guide, records, actions))
    target = prior.source_listing(BUILD.commit)
    previous = prior.source_listing(prior.BUILD.commit)
    cases = cases_for(actions, baseline, records, catalogued, target, earlier, previous)

    result = {"Manifest.json":manifest}
    def add(name, value):
        path = "Evidence/"+name
        check(prior.relative(path) and path not in result, path)
        result[path] = value if isinstance(value, bytes) else encoded(dict(value, candidate=key))
        return path

    refs = {"catalog":add("receipts.json", catalogued), "previous":add("previous.json", dict(
            bundle=BASE, manifest=base["manifest"], source=base["source"], package=base["archive"],
            snapshot=base["cutoff"], counts=base["counts"], scope="M4-212 at its own candidate."))}
    for field, name in (("operations","OPERATIONS.md"), ("coveragePolicy","COVERAGE.md"),
                        ("checklist","M4-STATUS.md")):
        # Relative links lead back to the working copy. SOURCE fixes the reviewed text.
        content = document(name).decode()
        def link(match):
            url = match.group(1)
            file, _, anchor = url.partition("#")
            file = file or name
            if url.startswith(("https://","http://")):
                return match.group()
            resolved = (prior.DOC/file).resolve()
            check(resolved.is_relative_to(prior.ROOT) and resolved.is_file(), url)
            return "](../../../../"+resolved.relative_to(prior.ROOT).as_posix()+("#"+anchor if anchor else "")+")"
        refs[field] = add(name, re.sub(r"\]\(([^)]+)\)", link, content).encode())

    stock = artifact("m4-220-stock.json")
    awards = artifact("m4-232-awards.json")
    basis = artifact("m4-234-basis.json")
    delta = artifact("m4-231-delta.json")
    route = artifact("m4-217-history.json")
    check(stock["archive"] == awards["archive"] == basis["package"] == BUILD.archive and
          stock["data"] == awards["data"] == basis["data"] == BUILD.tree and
          stock["program"] == awards["exe"] == basis["program"] == EXE and
          stock["exit"] == stock["diagnostics"] == 0 and stock["scripts"] == 6770, "compiler or build")
    check(set(target) == set(previous) and len(target) == 6890 and
          {p for p in target if target[p] != previous[p]} == set(delta["party"]) == set(record["updatedScripts"])
          and delta["toRevision"] == BUILD.commit and delta["identity"]["selected"] == BUILD.archive
          and delta["identity"]["first"] == prior.BUILD.archive and delta["identity"]["unchangedEntries"] == 605,
          "changed inputs")
    changed = earlier(baseline["changed"])
    routes = document("evidence/m4-217-routes.tsv")
    check(prior.commands(target) == changed["commands"] and route["routes"] == digest(routes)
          and delta["census"] == route["methods"] and len(routes.splitlines()) == 148, "discovery")
    refs.update(discovery=add("native.tsv.gz", old[baseline["discovery"]]), routes=add("routes.tsv", routes),
                stock=add("compiler.json", dict(record=stock)), basis=add("basis.json", dict(record=basis)),
                changed=add("changed.json", dict(previous=changed, comparison=delta,
                    controls=artifact("m4-220-controls.json"), awards=awards,
                    meaning="The discovery list and routes describe inv08. Read with M4-231 and the five corrected methods.")))
    decisions = earlier(baseline["decisions"])
    check(decisions["requirements"] == state["requirements"] and len(decisions["owner"]["status"]) == 49, "decisions")
    decisions["precedence"] = ["M4-95", "M4-107", "M4-198", "M4-220", "M4-234"]
    decisions["timing"] = "The 10% elapsed loop miss remains diagnostic. See service and the revised coverage policy."
    refs["decisions"] = add("decisions.json", decisions)
    live = artifact("lw467.json.gz")
    world = artifact("m4-227-roles.json")
    older = earlier(baseline["population"])
    check(world["checkpoint"] == live["checkpoint"]["checkpoint"] == POINTER and
          live["identities"] == older["identities"] and len(older["byAdmission"]) == 34, "forward world")
    totals = {k:sum(r.get(k,0) for r in world["lifetime"].values()) for k in ("members","Sale","SaleGold","sellers")}
    check(totals == dict(members=400, Sale=2405, SaleGold=19019, sellers=83), "cumulative totals")
    refs["population"] = add("population.json", dict(earlier=older, g36=world, totals=totals,
        identities=live["identities"], checkpoint=live["checkpoint"],
        meaning="Travel grouped by admission is historical. G36 is a subsequent ledger and closed checkpoint."))
    service = artifact("m4-211-response.json")
    check(service["package"] == prior.BUILD.archive and service["program"] == EXE, "earlier connected results")
    refs["service"] = add("service.json", dict(earlier=service, connectedOnSelectedBuild=False,
        meaning="G35 comparison copy on M4-205. G36 on M4-220 had zero clients and only a first save."))

    indexes = {k:{} for k in GROUPS}
    entries, coverage = [], []
    def include(code, source, reason, status, method, facing, evidence):
        item = dict(id=code, source=source, playerFacing=facing)
        entries.append(dict(item, scope="Exempt" if status == "Exempt" else "Applicable"))
        coverage.append(dict(item, reason=reason, status=status, method=method, candidate=key, evidence=evidence))

    for code, case in cases.items():
        ref = add("actions/"+code+".json", case)
        indexes["interactions"][code] = ref
        include(code, case["source"], case["actual"], case["status"], case["method"],
                case["method"] != "Server", [ref, refs["catalog"]])
    for row in earlier(baseline["coverage"]):
        if row["method"] != "Source":
            continue
        origin = row["source"].split("#L")[0].split(".cs ")[0]
        path = origin if origin.endswith(".cs") else origin+".cs"
        parts = [indexes["interactions"][k] for k, case in cases.items() if case["source"] == path]
        include(row["id"], row["source"], row["reason"], row["status"], "Source",
                row["playerFacing"], list(dict.fromkeys(row["evidence"]+parts)))
    for path, change in delta["party"].items():
        name = change["signature"].split("::")[1].split("(")[0]
        links = [indexes["interactions"][case] for case in PARTY[name]]
        include("party."+name, path+" "+change["signature"],
                "See the component controls and related observations. No exact race or movement attribution.",
                "Partial", "Source", True, [refs["changed"], refs["catalog"]]+links)
    for name, item in records.items():
        group = "checks" if name in state["checks"] else "additional" if name in state["additional"] else "stories"
        linked = [indexes["interactions"][code] for code,case in cases.items() if case["check"] == name]
        files = sorted({f for k in item["studies"] for f in catalogued["studies"][k]["files"]})
        data = dict(item, origin=SOURCE, interactions=linked, references=refs, receipts=files)
        if name == "inhabitedRegions":
            data.update(historicalByAdmission=older["byAdmission"], generation=36, identities=live["identities"])
        elif name == "humanCountContinuity":
            data.update(g35CopyClients=3, g36Clients=0, identities=live["identities"])
        elif name in prior.SCOPE:
            data.update(through=36, gross=totals, lifetimeByRole=world["lifetime"])
        ref = add(group+"/"+name+".json", data)
        indexes[group][name] = ref
        if name in prior.SCOPE:
            indexes["world"][name] = ref
        status = "Exempt" if item["state"] == "Superseded" else item["state"]
        include(name, "M4-STATUS.md / "+name, item["actual"], status, "Reconciliation",
                group == "stories", [ref, refs["catalog"]]+linked)
    for phase in state["phases"]:
        names = phase["checks"]
        code = phase["id"]
        indexes["phases"][code] = add("phases/"+code+".json", dict(title=phase["title"], certified=False,
            checks={n:indexes["checks"][n] for n in names}, actual={n:records[n]["actual"] for n in names},
            limits={n:records[n]["scope"] for n in names}, earlierCriterion=phase["criterion"]))
    refs["inventory"] = add("inventory.json", dict(entries=entries, scope=
        "Release requirements, observed actions, located commands, responses and five corrections. "
        "Related cases in the same file are navigation links only. Native discovery remains a separate inventory."))
    refs["coverage"] = add("coverage.json", encoded(coverage))
    add("final.json", dict(**indexes, **refs, base=prior.image.BASE, snapshot=SOURCE,
        manifest="Manifest.json", source=BUILD.commit, data=BUILD.tree, program=EXE, package=BUILD.archive,
        approved=False, complete=False, releaseReady=False, providerEnabled=False,
        limits=["Development review only. Passed applies to the listed interaction on the stated fixture.",
                "Independent and blinded play, external dialogue and any scope changes require a decision.",
                "Use M4-231 for the seven earlier suites. M4-211 retains its missed elapsed target.",
                "Steep follower crossing and IronCounter load immobilization have no new behavior credit here.",
                "No blanket path, phase, later cold read or release approval."],
        reproduction="Run release_handoff.py --check in the private checkout. For individual cases consult the named M4 entry and frozen runner revision."))
    result["index.html"] = page(records, cases, indexes, refs, service, live["identities"], totals)
    return result


def verify(files):
    def lookup(ref):
        check(prior.relative(ref) and files.get(ref), ref)
        return json.loads(files[ref])

    key = digest(files["Manifest.json"])
    final = lookup("Evidence/final.json")
    check((key, BUILD.archive, BUILD.commit, BUILD.tree, SOURCE, EXE) ==
          tuple(final[k] for k in ("candidate","package","source","data","snapshot","program")), "identity")
    check(final["manifest"] == "Manifest.json" and all(final[k] is False for k in
          ("approved","complete","releaseReady","providerEnabled")), "release flags")
    for name,count in GROUPS.items():
        refs = final[name]
        check(len(refs) == len(set(refs.values())) == count, name)
        for ident, path in refs.items():
            report = lookup(path)
            check(report["candidate"] == key and report.get("id", ident) == ident, path)
            if name == "phases":
                check(report["certified"] is False and report["actual"].keys() == report["checks"].keys()
                      and all(final["checks"][k] == v for k,v in report["checks"].items()), path)
    check(all(final["checks"][k] == final["world"][k] for k in prior.SCOPE), "world references")
    check(lookup(final["previous"])["bundle"] == BASE, "earlier review")
    inventory = lookup(final["inventory"])
    coverage = lookup(final["coverage"])
    left = {r["id"]:r for r in inventory["entries"]}
    rows = {r["id"]:r for r in coverage}
    check(inventory["candidate"] == key and left.keys() == rows.keys() and
          len(rows) == len(coverage) == len(inventory["entries"]) == 216, "coverage")
    check({k for k,r in rows.items() if r["status"] == "Open"} == OPEN and
          {k for k,r in rows.items() if r["status"] == "Exempt"} ==
          {"earnedPrivateHomes","command.GoBot","command.BotLootTest","command.BotChatTest"}, "dispositions")
    catalog = lookup(final["catalog"])
    raw = catalog["receipts"]
    check(len(raw) == 598 and len(catalog["studies"]) == 654, "catalog")
    check(all(raw["lw%d.json.gz"%k]["success"] is False for k in {353,355,419,444,452}|ADVERSE),
          "preserve failed records")
    for code, row in rows.items():
        entry = left[code]
        check(all(row[k] == entry[k] for k in ("id","source","playerFacing")) and
              type(row["playerFacing"]) == bool and row["reason"] and row["candidate"] == key
              and entry["scope"] == ("Exempt" if row["status"] == "Exempt" else "Applicable"), code)
        check(row["evidence"] and all(prior.relative(p) and files.get(p) for p in row["evidence"]), code)
        if code not in final["interactions"]:
            check(row["status"] != "Passed", code)
            continue
        case = lookup(final["interactions"][code])
        src = raw[case["receipt"]]
        current = src.get("archive") == BUILD.archive and src.get("dataTree") == BUILD.tree and src.get("exe") == EXE
        check(src["raw"] == case["raw"] and src["success"] == case["runSuccess"] and
              case["method"] == row["method"] and case["source"] == row["source"] and
              case["sameBuild"] == current and case["actual"] == row["reason"] and
              case["started"] == src["start"] and case["ended"] == src["end"] and
              case["expected"] and case["role"] and case["check"] in rows and
              case["receipt"] in catalog["studies"][case["study"]]["files"], code)
        expected = "Earlier" if not current else "Partial" if not src["success"] else (
            "Passed" if case["method"] == "ClassicUO" else "Observed")
        check(case["status"] == row["status"] == expected and (expected != "Passed" or
              (case["sameFile"] and src["clientBoots"] > 0 and row["playerFacing"])), code)
    for k in ("checks","additional","stories"):
        for code, path in final[k].items():
            item = lookup(path)
            check(item["actual"] == rows[code]["reason"] and item["scope"] and
                  all(raw[f]["cited"] for f in item["receipts"]) and
                  all(lookup(p)["check"] == code for p in item["interactions"]), code)
    world = lookup(final["population"])
    cp = world["checkpoint"]
    check((cp["generation"],cp["checkpoint"],cp["files"],cp["canonical"],cp["backups"]) ==
          (36,POINTER,440,66,6) and world["g36"]["checkpoint"] == POINTER, "generation")
    check(lookup(final["service"])["earlier"]["package"] == prior.BUILD.archive, "connected scope")
    check(set("party."+n for n in PARTY) <= rows.keys(), "current methods")
    validate_page(files)
    return dict(manifest=key, source=BUILD.commit, data=BUILD.tree, archive=BUILD.archive, program=EXE,
        snapshot=SOURCE, previous=BASE, world=cp, totals=world["totals"], eligible=False, files=len(files),
        counts=GROUPS, rows=len(rows), states=Counter(r["status"] for r in coverage),
        actions=Counter(rows[k]["status"] for k in final["interactions"]),
        studies=len(catalog["studies"]), cited=len(catalog["cited"]), receipts=len(raw),
        bundle=digest(encoded({p:digest(gzip.decompress(v) if p.endswith(".gz") else v) for p,v in files.items()})))


def exercise(files):
    report = verify(files)
    tests = []
    def reject(label, name, edit):
        path = "Evidence/"+name+".json"
        value = json.loads(files[path])
        edit(value)
        try:
            verify({**files, path:encoded(value)})
        except (ValueError,KeyError):
            tests.append(label)
            return
        raise ValueError("accepted "+label)
    reject("certification", "final", lambda v:v.update(releaseReady=True))
    reject("different package", "final", lambda v:v.update(package=prior.BUILD.archive))
    reject("missing check", "final", lambda v:v["checks"].pop("combatAndConsent"))
    reject("duplicate", "coverage", lambda v:v.append(v[0]))
    reject("stale generation", "population", lambda v:v["checkpoint"].update(generation=35))
    reject("changed failure", "receipts", lambda v:v["receipts"]["lw464.json.gz"].update(success=True))
    reject("current client", "actions/supply.kit", lambda v:v.update(method="Protocol"))
    reject("external reference", "coverage", lambda v:v[0].update(evidence=["Evidence/../Manifest.json"]))
    for code in ("night.exit","memory.return","road.contest","cloudflareFreeLive"):
        reject("promoted "+code, "coverage", lambda v:next(r for r in v if r["id"] == code).update(status="Passed"))
    return dict(report, negativeChecks=tests, actionsFile=digest(read(prior.SEALED/ACTIONS).replace(b"\r\n",b"\n")))


def compare(folder, files):
    check(folder.is_dir() and folder.resolve() == folder, "output folder")
    found = set()
    for path in folder.rglob("*"):
        check(path.resolve() == path, "redirected output")
        if not path.is_dir():
            key = path.relative_to(folder).as_posix()
            check(path.is_file() and path.stat().st_nlink == 1 and path.read_bytes() == files[key], key)
            found.add(key)
    check(found == files.keys(), "missing output")


def export(files, report):
    check(prior.OUT.is_dir() and prior.OUT.resolve() == prior.OUT, "local output")
    target = prior.OUT/("review-"+BUILD.tree[:8]+"-"+report["bundle"][:12])
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=prior.OUT, prefix="review-") as tmp:
            stage = Path(tmp)/"ready"
            for name,value in files.items():
                check(name in ("Manifest.json","index.html") or prior.relative(name), "output path")
                path = stage/name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as out:
                    out.write(value)
            compare(stage, files)
            check(not target.exists(), "existing review")
            stage.rename(target)
    compare(target, files)
    print(target/"index.html")


def main(option):
    check(option in ("--check", "--record", "--export"), "use --check, --record or --export")
    files = package()
    report = exercise(files)
    path = prior.SEALED/OUTPUT
    if option == "--record":
        with path.open("xb") as out:
            out.write(encoded(report))
    check(read(path).replace(b"\r\n", b"\n") == encoded(report), "review digest")
    if option == "--export":
        export(files, report)
    print("For independent review", report["counts"], report["actions"], report["rows"], "rows")
    print(report["receipts"], "receipts", len(report["negativeChecks"]), "negative checks", report["bundle"])


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else None)
