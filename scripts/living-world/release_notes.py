"""Rebuild the Living World release registers from fixed cuts. No network or shard access."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs/living-world"
HERE = DOCS / "release"
BASE = "4a549cf5dc08db817eb39f424c0ec8e9baabe149"
EARLY = "d08944ac2e3d2f0b1bafed9b5de2268011b17077"
GAME = "d369748630fc65a3006fe3bda5d52aa14bc304a0"
CUT = "53e4672b7e036e35acc4a43fe32efc8238aa64c4"
TREE = "7412ece4039017f70e2c70c456f16ce851addcca"
ZIP = "1cd7421bcf41e7824b2006678888780b939ff34f94079085d1178a0b2690717c"
ARCHIVE = ROOT / "output/lw/candidate-7412ece4-x64.zip"
PROGRAM = "ConficturaServer.exe"
CONFIG = PROGRAM + ".config"
REGISTER = "docs/turn-based-combat/compatibility-register.csv"
ARCHITECT = "Data/Scripts/Mobiles/Civilized/Vendors/Architect.cs"
EVIDENCE = "docs/living-world/evidence/"
EXISTING = {
    "d9b4703f": "R06", "7f146df6": "R07 R13 R15", "143e9fb3": "R13 R14", "b55c6f13": "R21",
    "fc7f145d4ab4d656a7b29b026809f83b8f7d2753": "R06 R07 R13 R14 R15 R21",
}


def require(ok, context):
    if not ok:
        raise ValueError(context)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args]).decode("utf-8")


def read_at_cut(path):
    return git("show", CUT + ":docs/living-world/" + path)


def tree(rev):
    result = {}
    for row in git("ls-tree", "-r", "-z", rev).rstrip("\0").split("\0"):
        header, name = row.split("\t", 1)
        mode, kind, blob = header.split()
        require(kind == "blob" and mode != "160000", name)
        result[name] = blob
    return result


def stats(a, b):
    return {name: (adds, deletes)
            for row in git("diff", "--no-renames", "--numstat", "-z", a, b).rstrip("\0").split("\0")
            for adds, deletes, name in [row.split("\t", 2)]}


def rows(path):
    for line in (HERE / path).read_text(encoding="utf-8").splitlines():
        if line.startswith("| "):
            yield [col.strip() for col in line.split("|")[1:-1]]


def numbers(field):
    if field == "—":
        return
    for part in field.split(", "):
        require(re.fullmatch(r"\d{3}(-\d{3})?", part), part)
        ends = part.split("-")
        require(int(ends[0]) <= int(ends[-1]) < 608, field)
        yield from range(int(ends[0]), int(ends[-1]) + 1)


def topics(paths):
    # The printed file numbers are stable only for this exact ordered set.
    digest = sha256(("\n".join(paths) + "\n").encode()).hexdigest()
    require(digest == "f8c8834e729e0f6d885ffad474804d6f4d406489b787f36e59c5e6e7754b4ad0", digest)
    primary, findings, seen, names = {}, defaultdict(list), [], {}
    for row in rows("Technical-appendix.md"):
        if not re.fullmatch(r"R\d\d", row[0]):
            continue
        entry, name, field, symbols, evidence = row
        require(entry not in names and symbols and evidence, entry)
        names[entry] = name
        for i in numbers(field):
            require(paths[i] not in primary, i)
            primary[paths[i]] = entry
    require(set(primary) == set(paths) and list(names) == ["R%02d" % j for j in range(1, 28)], "topics")
    outcomes = Counter()
    for row in rows("Fix-register.md"):
        if not row[0].startswith("CF-"):
            continue
        key, status, summary, field = row
        seen.append(key)
        outcomes[status] += 1
        require(summary and status in {"Changed", "Replaced", "Limited", "Retained", "Build"}, row)
        for i in numbers(field):
            findings[paths[i]].append(key)
    require(seen == ["CF-%03d" % j for j in range(1, 236)], "CF reports")
    require(outcomes == {"Changed": 204, "Build": 2, "Replaced": 12, "Retained": 10, "Limited": 7},
            outcomes)
    print("Inherited reports:", dict(outcomes))
    return primary, findings, names


def validate_notes(names, game):
    # GitHub removes punctuation but retains spaces on both sides of a middle dot.
    documents, anchors = {}, {}
    total = 0
    for path in sorted(HERE.glob("*.md")):
        doc = path.read_text(encoding="utf-8")
        documents[path.name] = doc
        count = 0
        for line in doc.splitlines():
            if line.startswith("|"):
                count = count or line.count("|")
                require(line.endswith("|") and count == line.count("|"), (path.name, line))
            else:
                count = 0
        for href in re.findall(r"\]\(([^)]+)\)", doc):
            name, _, fragment = unquote(href).partition("#")
            target = (path.parent / name).resolve() if name else path
            require(target.is_relative_to(ROOT) and target.is_file(), (path.name, href))
            if fragment:
                if target not in anchors:
                    contents = target.read_text(encoding="utf-8")
                    terms = re.findall(r"^#+ (.*)$", contents, re.M)
                    anchors[target] = set(re.findall(r'<a id="([^"]+)">', contents))
                    anchors[target].update(re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in terms)
                require(fragment in anchors[target], (path.name, href))
            total += 1
    notes = documents["Expansion-notes.md"]
    require(re.findall(r"^### (R\d+) · ", notes, re.M) == list(names), "section order")
    require(re.findall(r'<a id="([^"]+)">', notes) == [i.lower() for i in names], "anchors")
    manifest = json.loads(read_at_cut("evidence/m4-242-x64.json"))
    for identifier in (BASE, GAME, TREE, ZIP, manifest["exe"], manifest["config"], manifest["register"]):
        require(identifier in documents["Handoff.md"], identifier)
    for code in (EARLY, GAME, BASE, CUT, TREE):
        require(code in documents["Technical-appendix.md"], code)
    sites = "Data/Scripts/Custom/Invasion System/InvasionSites.cs"
    towns = "Data/Shardfolk/Settlements.cfg"
    require(sites in game and towns in game and
            git("show", GAME + ":" + sites).count("new InvasionSite(") == 30 and
            len(re.findall(r"^town\|", git("show", GAME + ":" + towns), re.M)) == 34, "location counts")
    print("Documents", len(documents), "links", total, "sections", len(names))


def classify(path, primary):
    if path in primary:
        role = ("IDE only" if path.endswith(".csproj") else
                "Maintainer note" if path.endswith(".md") else
                "Core input" if "/System/Source/" in path else
                "Synthetic test hook only" if path.endswith("/ResidentLootTest.cs") else
                "Game script" if path.endswith(".cs") else "Game settings or content")
        return primary[path], role
    if path == ARCHITECT:
        return "R15", "Intermediate work restored to base"
    if path in (REGISTER, PROGRAM, CONFIG):
        return "R27", "Package component"
    if path.startswith("docs/wiki/"):
        return "GUIDE", "Player or maintainer documentation"
    if path.startswith(EVIDENCE):
        return "PROOF", "Retained test or manifest"
    if path.startswith("docs/"):
        return "DOC", "Planning, reference or verification record"
    if path.startswith("scripts/living-world/"):
        if path.endswith(("/free_component.py", "/word_choices.py.txt")):
            return "R09", "Separate lab tooling for optional worker"
        return "LAB", "Fixture, instrumentation, verification or packaging"
    if path.startswith("tests/"):
        return "TEST", "Regression source"
    raise ValueError(path)


def history():
    visits = []
    prior = BASE
    data = git("log", "--reverse", "--no-renames", "--format=%x1e%H%x1f%P%x1f%s%x00",
               "--name-only", "-z", BASE + ".." + CUT)
    for record in data.split("\x1e")[1:]:
        head, *files = record.split("\0")
        revision, parent, title = head.split("\x1f")
        files = [k.lstrip("\n") for k in files if k.strip()]
        require(parent == prior and files, revision)
        prior = revision
        visits.append((revision, title, files))
    require(len(visits) == 1232 and visits[439][0] == EARLY and visits[1228][0] == GAME
            and prior == CUT, "history")
    return visits


def origins(path, trees):
    a, b, c, d = [t.get(path) for t in trees]
    if path == ARCHITECT:
        return "Reverted before delivery"
    if a == d:
        return "Unchanged prerequisite"
    if a == c:
        return "After selection"
    if a == b:
        return "Living World"
    return "Earlier Shardfolk" if b == c else "Revised in Living World"


def changes_and_commits(files, orders, primary, findings, names, visits, trees, changes, net, payload):
    commits = []
    hits = defaultdict(list)
    for ref, topics in EXISTING.items():
        rev, subject = git("show", "-s", "--format=%H%x1f%s", ref).strip().split("\x1f")
        subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", rev, BASE], check=True)
        commits.append(("Prior", "Already in base", rev, subject, topics, "See October 27 notice", "Excluded"))
    for n, (rev, subject, paths) in enumerate(visits, 1):
        tags = sorted({classify(p, primary)[0] for p in paths})
        stage = "Earlier Shardfolk" if n <= 440 else "Living World" if n <= 1229 else "Evidence after selection"
        for p in paths:
            hits[p].append(rev)
        if any(p in primary or p in (PROGRAM, REGISTER) for p in paths):
            scope = "Package path history"
        elif ARCHITECT in paths:
            scope = "Restored path"
        elif "R09" in tags:
            scope = "Optional component tooling"
        else:
            scope = "Outside game payload"
        commits.append((str(n), stage, rev, subject, " ".join(tags),
                        " ".join(sorted(orders[p] for p in paths)), scope))
    require(set(hits).difference(changes) == {ARCHITECT}, "restored paths")
    changes_out = []
    for p in files:
        tag, why = classify(p, primary)
        kind = origins(p, trees)
        base, early, game, cut = [t.get(p, "") for t in trees]
        a, b = net.get(p, ("", ""))
        kind_game = ("A" if not base else "M") if p in net else "Same" if base else "Absent"
        if p == PROGRAM:
            why = "Tracked program replaced by validated x64 program in package"
        delivered, compare = payload.get(p, ("", "Excluded"))
        history_rows = hits[p]
        changes_out.append((orders[p], tag, names.get(tag, why), p, why, kind, kind_game, a, b,
                            " ".join(findings[p]), base, early, game, cut, compare, delivered, len(history_rows),
                            history_rows[0] if history_rows else "", history_rows[-1] if history_rows else ""))
    return {"Changes": (["ID", "Section", "Subject", "Path", "Purpose", "Origin through selected game",
                         "Base to game", "Lines added", "Lines removed", "Inherited reports", "Base Git blob",
                         "Previous Shardfolk Git blob", "Game Git blob", "Evidence cut Git blob",
                         "Delivery vs game blob", "ZIP member SHA256", "Commits in range", "First commit", "Last commit"],
                        changes_out),
            "Commits": (["Order", "Stage", "Revision", "Subject", "Sections or exclusions", "File IDs", "Scope"], commits)}


# In the order of the pinned verification document. Line numbers prevent drift.
HEADINGS = {
    3: "01 03", 7: "05", 14: "03", 31: "06 07", 37: "01 05", 41: "05 07", 45: "03 04",
    49: "03 08", 55: "01 05 20", 67: "27", 80: "03 05", 84: "05 07", 92: "06 07",
    106: "02 12", 123: "01", 127: "04 05 15", 134: "04 05", 138: "07 15", 147: "04",
    163: "04 15", 170: "12", 178: "01 05", 187: "25 27", 197: "27", 203: "26 27",
    213: "27", 221: "27", 237: "05 07", 243: "03 06 07", 267: "27", 275: "01 04 05",
    281: "03 05", 297: "07 10 12 17 26", 308: "15", 324: "03 08", 332: "07",
    337: "15", 344: "08 27", 348: "03", 360: "03 27", 372: "03 27", 376: "27",
    389: "21 27", 397: "27", 401: "27", 419: "27", 431: "27", 435: "26 27", 441: "27",
    450: "27", 457: "27", 463: "27", 471: "26 27", 481: "09", 494: "27", 504: "05 06",
    512: "05 26", 516: "05 07", 523: "05 27",
}
ROUTES = {
    "isolation": "26 27", "cleanBuild": "27", "runtimeCompile": "27", "projectTruth": "27",
    "upstreamParity": "27", "registryReconciliation": "01 26", "baseAndOmniAI": "21",
    "spawnsAndFacets": "01 04 19", "nativeNPCs": "16 21", "inhabitedRegions": "01 04",
    "humanCountContinuity": "01 03 27", "socialiteActivities": "03 08 22",
    "sixJobsAndFiveCrafts": "01 05", "earnedPrivateHomes": "15",
    "legacyBuilderRecovery": "15", "housingBufferAndCitizenship": "15",
    "economyAndHousing": "06 07 15", "economicAgency": "02 06 07", "professionLivelihoods": "03 05",
    "residentExchange": "07", "residentHomeVendors": "07 15", "combatAndConsent": "12 21",
    "realHuntParity": "12", "offlineClones": "10 13", "allHenchmen": "14",
    "realParties": "11 12", "cloudflareFreeLive": "09", "offlineAndFailure": "08 09",
    "normalClassicUO": "08 11 13 25", "regressionSuites": "27", "connectedStories": "07 10 12 17 26",
    "scaleAndSoak": "27", "restoreRollback": "26", "cleanShutdown": "26",
    "AIOverhaul5": "21", "AIOverhaul6": "21", "originalEleven": "05 07 10 11 13 15 17 22 25",
    "P1": "03 05", "P2": "06 07", "P3": "01 05", "P4": "05 07", "P5": "03 04",
    "P6": "03 08", "P7": "02 05 20", "ownerIndexH1-H49": "01 04 05 07 12 15 20",
    "blindedObservation": "27", "independentTesters": "27", "recoveryMigration": "13 15 26",
    "coverageReconciliation": "27", "sourceFreeze": "27",
    "A working town": "03 05 06 07", "A night away": "10 11 14", "A dangerous road": "11 12 13",
    "A town under pressure": "16 17", "The quiet service failure": "08 09",
    "A world that remembers": "13 15 26",
}
DECISIONS = {
    "presenceAndHunts": ("12", "Earlier research question. Preserve witnessed and unwitnessed distinctions."),
    "tradeOpportunities": ("06 07", "Actual transactions, subject to availability and price."),
    "livelihoods": ("01 03 05", "Self-sufficiency superseded by basic residents."),
    "civicDebt": ("15", "Keep the original creditor for resident debt."),
    "H47": ("07", "Study only"), "H48": ("05 06", "Withheld"), "H49": ("05 07", "Withheld"),
    "H33": ("01 18", "Comparison only"), "fixture": ("26", "Keep newest valid isolated generation."),
    "provider": ("09", "Synthetic Free check. No activation."),
    "P14": ("27", "Historical test stop. See disposableTesting."),
    "milestones": ("27", "M1 to M4 accepted at revised scope."),
    "hybridEconomy": ("05 06 07", "Incremental named changes only."),
    "mining": ("05", "Two ordinary mining histories"),
    "startingSkills": ("01", "Two starting skills, preserve existing higher values."),
    "communityTools": ("02 06", "Real costs and finite tools"),
    "residents": ("01 02 03 15", "Role-ready residents. Keep old property."),
    "disposableTesting": ("27", "M4-95 retired experimental stop heuristics. Preserve actual failures."),
    "residentRelease": ("09 26 27", "Representative release accepted. Production remains separate."),
}


def sections(codes):
    return " ".join("R" + key for key in codes.split())


def plain(value):
    return re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", value).replace("`", "").replace("**", "")


def requirement_index(ledger, names):
    out, covered, reverse = [], set(), defaultdict(list)
    studies = ledger["studies"]

    def add(family, key, status, refs, pointer, label, limit, links=()):
        require(set(refs.split()) <= set(names) and refs, (key, refs))
        require(set(links) <= set(studies), key)
        out.append((family, key, status, refs, pointer, plain(label), plain(limit), " ".join(links)))
        for case in links:
            reverse[case].append(key)

    for i, line in enumerate(read_at_cut("M4-STATUS.md").splitlines(), 1):
        if not line.startswith("| "):
            continue
        key, evidence, limit = [v.strip() for v in line.split("|")[1:-1]]
        if key in {"Phase and check", "Story", "Obligation"}:
            continue
        key = key.split(" · ")[-1].strip("`")
        family = "checks" if key in ledger["checks"] else "additional" if key in ledger["additional"] else "story"
        record = ledger.get(family, {}).get(key, {})
        links = record.get("results", [])
        if family == "story":
            links = [a for a in dict.fromkeys(re.findall(r"\[([\w-]+)\]", evidence)) if a in studies]
        add(family, key, record.get("status", "Representative evidence"), sections(ROUTES[key]),
            "M4-STATUS.md L%d" % i, evidence, limit, links)
        require(key not in covered, key)
        covered.add(key)
    require(set(ROUTES) == covered and len(out) == 56, "release rows")
    for p in ledger["phases"]:
        refs = sorted({r for k in p["checks"] for r in ROUTES[k].split()})
        add("phase", "Phase " + p["id"], p["status"], sections(" ".join(refs)), "Progress.json phases",
            p["title"], p["criterion"], p["reports"])
    for key, codes in (("M1", "05 06"), ("M2", "05 06 07"), ("M3", "11 12"), ("M4", "09 13 26 27")):
        add("milestone", key, "Accepted in scope", sections(codes), "Progress.json decisions.milestones",
            "Milestone evidence", "M3 combines two failed raw cases by scope decision." if key == "M3"
            else "See M4-STATUS.md for the actual evidence boundary.",
            ledger["decisions"]["milestones"]["completed"][key])
    require(set(ledger["decisions"]) == set(DECISIONS), "decision keys")
    for k, (refs, limit) in DECISIONS.items():
        add("decision", k, "See scope", sections(refs), "Progress.json decisions." + k,
            "Current disposition of the original entry", limit)
    require([r["first"] for r in ledger["requirements"]] == list(HEADINGS), "old requirements")
    for item in ledger["requirements"]:
        line = item["first"]
        add("source heading", "V%03d" % line, "Index only", sections(HEADINGS[line]),
            "VERIFICATION.md L%d" % line, item["section"],
            "Locate the subject in the current scope. No independent pass inferred.")
    policy = set()
    for row in rows("Policy-index.md"):
        key = row[0]
        if not re.fullmatch(r"[OPH]\d+", key):
            continue
        mark = "owner-choices.md L" + row[1] if key.startswith("H") else "owner-choices.md " + key
        refs, text = row[-2:]
        add("earlier decision", key, "See treatment", refs, mark, "Policy-index.md", text)
        policy.add(key)
    require(len(out) == 218 and
            policy == {p+str(i) for p, count in [("H", 49), ("P", 7), ("O", 11)] for i in range(1, count+1)},
            "policy IDs")
    return out, reverse



def hash_objects(blobs):
    # Stream the explicitly selected Git objects in one batch, including compressed receipts.
    answer = {}
    with subprocess.Popen(["git", "-C", str(ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        for oid in sorted(set(blobs)):
            proc.stdin.write((oid + "\n").encode("ascii"))
            proc.stdin.flush()
            item, kind, length = proc.stdout.readline().split()
            require(kind == b"blob" and item.decode("ascii") == oid, oid)
            data = proc.stdout.read(int(length))
            require(len(data) == int(length) and proc.stdout.read(1) == b"\n", oid)
            answer[oid] = (len(data), sha256(data).hexdigest())
        proc.stdin.close()
        require(proc.wait() == 0, "cat-file")
    return answer


def evidence(ledger, tree, names):
    reqs, reverse = requirement_index(ledger, names)
    studies, index = [], defaultdict(list)
    for key, item in ledger["studies"].items():
        refs = item["receipts"]
        result = item.get("success")
        require(type(result) in (bool, type(None)), (key, result))
        studies.append((key, item["summary"], str(result) if result is not None else "Unrecorded",
                        " ".join(reverse[key]), " ".join(refs)))
        for ref in refs:
            index[ref].append(key)
    require(len(index) == 610 and len(studies) == 662, "evidence counts")
    hashes = hash_objects(tree[EVIDENCE + name] for name in index)
    receipts = [(ref, " ".join(keys), tree[EVIDENCE + ref], *hashes[tree[EVIDENCE + ref]])
                for ref, keys in sorted(index.items())]
    return {
        "Requirements": (["Family", "Key", "Disposition", "Sections", "Source at cut", "Evidence or heading",
                          "Limits or treatment", "Study IDs"], reqs),
        "Studies": (["Study", "Summary at cut", "Study success field", "Direct checklist references",
                     "Receipt names"], studies),
        "Receipts": (["Name under docs/living-world/evidence", "Studies", "Git blob", "Bytes", "Stored SHA256"],
                     receipts),
    }


def delivery(archive, game, paths):
    manifest = json.loads(read_at_cut("evidence/m4-242-x64.json"))
    require(manifest["commit"] == GAME and manifest["data"] == TREE and manifest["base"] == BASE
            and manifest["zip"] == ZIP and sha256(archive.read_bytes()).hexdigest() == ZIP, "ZIP identity")
    result, expected = {}, {}
    with zipfile.ZipFile(archive) as package:
        require(len(package.namelist()) == 611 and
                set(package.namelist()) == set(paths) | {REGISTER, PROGRAM, CONFIG}, "ZIP members")
        for path in package.namelist():
            data = package.read(path)
            sha = sha256(data).hexdigest()
            result[path] = sha, "x64 program" if path == PROGRAM else "Exact"
            if path == PROGRAM:
                require(sha == manifest["exe"], path)
                continue
            if path in (REGISTER, CONFIG):
                require(sha == manifest["register" if path == REGISTER else "config"], path)
            expected[path] = sha, sha256(data.replace(b"\r\n", b"\n")).hexdigest()
    hashes = hash_objects(game[p] for p in expected)
    for path, (sha, lf) in expected.items():
        if hashes[game[path]][1] != sha:
            if hashes[game[path]][1] != lf:
                raw = subprocess.check_output(["git","-C",str(ROOT),"cat-file","blob",game[path]])
                require(sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == lf, path)
            result[path] = sha, "Line endings"
    require(hashes.get(game[CONFIG]) and sha256(subprocess.check_output(
        ["git", "-C", str(ROOT), "cat-file", "blob", game[PROGRAM]])).hexdigest()
        == "7bf24b5c43f6696eef4d6a95c81e38c7997f49d87d8e248d1f70944aa5ead1d3", "tracked executable")
    print("ZIP", ZIP, dict(Counter(reason for _, reason in result.values())))
    return result


def emit(name, header, data, write):
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(header)
    for row in data:
        require(len(row) == len(header), row[0])
        # Keep labels literal if imported into a spreadsheet.
        writer.writerow(["'" + str(v) if str(v).lstrip().startswith(("=", "@", "+", "-"))
                         and str(v) != "-" else str(v) for v in row])
    path = HERE / (name + ".csv")
    if write:
        path.write_text(text.getvalue(), encoding="utf-8-sig", newline="\n")
    require(path.read_text(encoding="utf-8-sig") == text.getvalue(), path)
    print(name, len(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace only the five derived registers")
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    args = parser.parse_args()
    require(git("rev-parse", GAME+":Data").strip() == TREE, "game tree")
    trees = [tree(rev) for rev in [BASE, EARLY, GAME, CUT]]
    net = stats(BASE, GAME)
    changes = stats(BASE, CUT)
    paths = [p for p in net if p.startswith("Data/")]
    primary, findings, names = topics(paths)
    require(len(net) == 1988 and sum(k not in trees[0] for k in net) == 1508
            and set(net) <= set(changes) and all(k in trees[-1] for k in changes), "net diff")
    require(trees[0][CONFIG] == trees[2][CONFIG] and trees[0][ARCHITECT] == trees[2][ARCHITECT],
            "unchanged paths")
    require(not {p for p in stats(GAME, CUT) if p in primary or p in [PROGRAM, CONFIG, REGISTER]},
            "post-game payload edits")
    payload = delivery(args.archive, trees[2], paths)
    files = paths + sorted((set(changes) | {ARCHITECT,CONFIG}) - set(paths))
    orders = {p: ("D%03d" % n if n < len(paths) else "X%04d" % (n-len(paths)+1))
              for n,p in enumerate(files)}
    print("Data history", dict(Counter(origins(p, trees) for p in paths)))
    outputs = changes_and_commits(files, orders, primary, findings, names, history(), trees, changes, net, payload)
    ledger = json.loads(read_at_cut("Progress.json"))
    outputs.update(evidence(ledger, trees[-1], names))
    for key, (header, data) in outputs.items():
        emit(key, header, data, args.write)
    validate_notes(names, trees[2])


if __name__ == "__main__":
    main()
