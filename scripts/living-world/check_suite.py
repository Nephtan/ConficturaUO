"""Recompute individual results, or check one frozen suite set with --candidate FULL_COMMIT.

For release review, supply --approved-inputs JSON from the independently frozen build.
Use commit (full Git ID), archive (suite.snapshot ZIP), driver (suite.py), lab (lab.py),
fixtures (tests/ basenames after overlays), overlays (tests/... paths, {} if none),
runners (current suite names to original Test-*.ps1 hashes), and stabling (world projection and
copy helpers on current runs). Hash file bytes with SHA-256 and use world_digest on the projection. Never generate the approval file from the receipts under review.
Add --adaptations to reconstruct the staged runner hashes from local Git objects.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile
from check_scale import read
from suite import fixtures, names, modes, world, lab, runner, manifest, projected, projectors, world_digest


def legacy(record):
    # Closed cases only. New stabling receipts must use the same world as the scale checks.
    return (record["label"], record["commit"]) in {
        ("reg7", "8bedf69d891875a840aa79c5bccd6b88fd25384c"),
        ("reg13", "b3fa0fa97aab5cea602bbf0c3a2eb538a0b09120"),
        ("reg14", "b3fa0fa97aab5cea602bbf0c3a2eb538a0b09120"),
        ("reg15", "b3fa0fa97aab5cea602bbf0c3a2eb538a0b09120"),
        ("reg22", "078fafbb1eb9e6c36cff2ad9633489b6d23c8994")}


def stabling(record):
    if legacy(record):
        assert record["input"] == dict(included=19, originalAccounts=0, fixture=lab.fixture_pin)
        return None
    import world_fixture
    assert world_digest(record["input"]) == projected
    world_fixture.verify(record["label"],record["input"],record["checkpointUse"])
    assert record["originalVerified"] is True
    drivers = record["projectionDrivers"]
    assert set(drivers) == set(projectors) and all(re.fullmatch("[a-f0-9]{64}", d) for d in drivers.values())
    return dict(projection=projected, drivers=drivers)


def verify(record):
    r = record
    name = r["name"]
    assert name in names and r["cleaned"] and r["stageMiB"] + r["otherMiB"] < 4096
    assert r["historicalOnly"] == (name == "SkillCapInvestigation")
    digests = [r["archive"], r["driver"], r["lab"], r["runner"], *r["fixtures"].values(),
               *r["artifacts"].values(), *r["logs"].values(), *(s["digest"] for s in r["steps"])]
    assert re.fullmatch("[a-f0-9]{40}", r["commit"]) and all(re.fullmatch("[a-f0-9]{64}", x) for x in digests)
    assert all(r["fixtures"][k[6:]] == v for k, v in r["overlays"].items() if k.startswith("tests/"))
    stages = r["passedStages"]
    required = list(modes)
    if name == "Foundation":
        assert set(r["selected"]) == {"actions", "payments", "champion", "research", "food", "accounting", "bandages"}
        assert r["external"] == fixtures and "skill-investigation-historical" in r["historical"]
        required = modes[:2] + [case + "-" + kind for case in r["selected"] for kind in ("compile", "run")]
        outcomes = r["results"]
        good = len(r["negative"]) == 5 and all(outcomes.get(k) == [True, None, 0] for k in required)
        counts = sorted(k for k in r["selected"] if outcomes.get(k + "-run") == [True, None, 0])
    else:
        if name == "Stabling":
            required += world
            stabling(r)
        counts = r["assertions"].get("regression.log", [])
        good = all(stages.get(k) == 0 for k in required) and len(counts) == 1 and counts[0] > 0
        if name == "Stabling":
            good = good and r["smoke"] and r["hashGuard"] and r["ledgerReloaded"] and \
                set(r["stableBills"]) == {"adopted", "existing"} and min(r["stableBills"].values()) >= 0
        if r["compiled"]:
            assert stages.get("runtime-compile") == 0 and "runtime-compile.log" in r["logs"]
            files = r["artifacts"]
            if name == "Stabling" and "startup-smoke" in stages:
                assert files.get("before-smoke.bin") == files["Data.dll"] == files["private-world/Data.dll"], \
                    "Missing or disputed pre-smoke assembly"
                assert files["ConficturaServer.exe"] == files["private-world/ConficturaServer.exe"]
                assert files["Data/Scripts/StableStartupSmoke.cs"] and files["Data/Data.bin"] != files["Data.dll"]
            else:
                assert files["Data/Data.bin"] == files["Data.dll"]
    good = good and r["compiled"] and len(r["steps"]) == 1 + int(name == "Foundation")
    good = good and all(v["code"] == 0 for v in r["steps"])
    assert good == r["passed"], r["label"]
    verdict = "historical" if r["historicalOnly"] else "pass" if good else "failed"
    print(r["label"], name, verdict, counts, r["errors"])
    return good and not r["historicalOnly"]


COMMON = ("archive", "fixtures", "overlays", "driver", "lab")


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate approved input key")
    return result


def adaptations(r):
    """Replay the reviewed edits without executing scripts or opening external inputs."""
    name = r["name"]
    ps = f"scripts/Test-{name}.ps1"
    paths = [ps, runner, manifest] if name == "Foundation" else [ps]
    archive = subprocess.check_output(["git", "archive", "--format=zip", "-0", r["commit"], *paths])
    with ZipFile(io.BytesIO(archive)) as z:
        original = {p: z.read(p) for p in paths}

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    def change(text, old, new):
        assert text.count(old) == 1, (name, "adapter source drift", old)
        return text.replace(old, new)

    assert digest(original[ps]) == r["runner"], (name, "runner")
    # suite.replace reads UTF-8 with universal newlines, then writes UTF-8 without BOM.
    text = original[runner if name == "Foundation" else ps].decode("utf-8-sig").replace("\r\n", "\n")
    if name == "Foundation":
        assert digest(original[runner]) == r["foundationDriver"], "Foundation driver"
        assert digest(original[manifest]) == r["fixtures"][Path(manifest).name], "Foundation fixture list"
        cases = json.loads(original[manifest], object_pairs_hook=unique_keys)
        assert [k for k, v in cases.items() if v["classification"] == "current-regression"] == r["selected"]
        external = []
        for key in r["selected"]:
            sources = cases[key]["sources"]
            for i, src in enumerate(sources):
                if Path(src).is_absolute():
                    external.append(Path(src).name)
                    sources[i] = "tests/" + Path(src).name
        assert sorted(external) == sorted(fixtures), "Foundation external sources"
        assert digest(json.dumps(cases, indent=2).encode()) == r["adaptedManifest"], "adaptedManifest"
        text = change(text, '"D:/ConficturaUOTestTools/shard/Data/Files"', 'repo / "Data/Files"')
        text = change(text, 'subprocess.check_output(\n        ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()',
                      repr(r["commit"]))
        assert digest(text.encode()) == r["adaptedDriver"], "adaptedDriver"
    else:
        text = change(text, '([Guid]::NewGuid().ToString("N"))', '"p"')
        if name == "Stabling":
            marker = '$testSource = Join-Path $RepositoryRoot "tests/StableRegression.cs"'
            text = change(text, marker, 'Copy-Item -LiteralPath $scriptAssembly -Destination '
                          '(Join-Path $runDirectory "before-smoke.bin")\n' + marker)
            smoke, = re.findall(r"(?s)\$overlay = @'\n(.*?)\n'@", text)
            assert digest(smoke.encode()) == r["artifacts"]["Data/Scripts/StableStartupSmoke.cs"], "stable smoke"
        assert digest(text.encode()) == r["shortRunner"], (name, "shortRunner")
    print(r["label"], name, "adapter hashes matched")


def set_errors(commit, rows, approved=None):
    """Compare suite.snapshot inputs. Runner and compiled outputs vary by suite."""
    required = Counter(n for n in names if n != "SkillCapInvestigation")
    counts = Counter(r["name"] for r in rows)
    errors = []
    for name in sorted(required.keys() | counts.keys()):
        if counts[name] != required[name]:
            errors.append(f"{name} expected {required[name]}, received {counts[name]}")
    if len({r["label"] for r in rows}) != len(rows):
        errors.append("duplicate receipt label")
    for r in rows:
        if r["commit"] != commit:
            errors.append(f"{r['label']} used {r['commit']}, expected {commit}")
        if not r["fixtures"]:
            errors.append(f"{r['label']} missing fixture hashes")
    for key in COMMON:
        if any(r[key] != rows[0][key] for r in rows[1:]):
            errors.append(f"mixed {key}")
    if approved is not None and rows:
        # Common fields already have to match across every receipt. Compare entire
        # maps so an omitted fixture or a newly added overlay cannot pass.
        actual = {key: rows[0][key] for key in ("commit", *COMMON)}
        actual["runners"] = {r["name"]: r["runner"] for r in rows}
        for r in rows:
            if r["name"] == "Stabling" and "input" in r and not legacy(r):
                actual["stabling"] = stabling(r)
        for key in sorted(actual.keys() | approved.keys()):
            if key not in actual or key not in approved or actual[key] != approved[key]:
                errors.append(f"approved input mismatch: {key}")
    return errors


def controls():
    # Synthetic identity fields only. These cannot pass verify or earn regression credit.
    commit = "a" * 40
    rows = [dict(name=n, label=f"reg{i}", commit=commit, archive="b" * 64, driver="c" * 64,
                 lab="d" * 64, fixtures={"Example.cs": "e" * 64}, overlays={}, runner=f"{i:064x}")
            for i, n in enumerate(names) if n != "SkillCapInvestigation"]
    assert not set_errors(commit, rows)
    assert set_errors(commit, rows[:-1]) and set_errors(commit, rows + rows[:1])
    assert set_errors("f" * 40, rows)
    for change in (dict(name="SkillCapInvestigation"), dict(label=rows[1]["label"]),
                   dict(commit="f" * 40), dict(fixtures={}), dict(fixtures={"Example.cs": "a" * 64}),
                   dict(overlays={"tests/Example.cs": "e" * 64}), dict(archive="f" * 64),
                   dict(driver="f" * 64), dict(lab="f" * 64)):
        assert set_errors(commit, [dict(rows[0], **change), *rows[1:]]), change
    pins = dict(commit=commit, archive="b" * 64, driver="c" * 64, lab="d" * 64,
                fixtures={"Example.cs": "e" * 64}, overlays={},
                runners={r["name"]: r["runner"] for r in rows})
    assert not set_errors(commit, rows, pins)
    for change in (dict(archive="f" * 64), dict(driver="f" * 64), dict(lab="f" * 64),
                   dict(fixtures={"Example.cs": "f" * 64}), dict(overlays={"tests/Example.cs": "e" * 64})):
        stale = [dict(r, **change) for r in rows]
        assert not set_errors(commit, stale) and set_errors(commit, stale, pins), change
    for key in pins:
        assert set_errors(commit, rows, {k: v for k, v in pins.items() if k != key})
    for change in (dict(extra={}), dict(commit="f" * 40), dict(fixtures={}),
                   dict(fixtures={**pins["fixtures"], "Extra.cs": "f" * 64}),
                   dict(overlays={"tests/Example.cs": "e" * 64}),
                   dict(runners={**pins["runners"], rows[0]["name"]: "f" * 64}),
                   dict(runners={}), dict(runners={**pins["runners"], "Other": "f" * 64})):
        assert set_errors(commit, rows, dict(pins, **change)), change
    # Only the public hash inventory is reused. No access to native save material.
    folder = Path(__file__).resolve().parents[2]/"docs/living-world/evidence"
    snapshot = read(folder/"lw432.json.gz")["input"]
    assert all(read(folder/("lw%d.json.gz" % n))["input"] == snapshot for n in (427,428,430))
    drivers = {name: "d"*64 for name in projectors}
    row, = [r for r in rows if r["name"] == "Stabling"]
    row.update(label="reg29",input=snapshot, originalVerified=True, projectionDrivers=drivers,
               checkpointUse=dict(usage="stable-upgrade",generation=31,checkpoint="c"*64))
    assert set_errors(commit, rows, pins)
    current = dict(pins, stabling=dict(projection=projected, drivers=drivers))
    assert not set_errors(commit, rows, current)
    assert set_errors(commit, rows, dict(current, stabling=dict(current["stabling"], drivers={})))
    assert set_errors(commit, rows, dict(current, stabling=dict(current["stabling"], projection="c"*64)))
    invalid = [dict(originalVerified=False), dict(projectionDrivers={}), dict(input=dict(included=19,
               originalAccounts=0, fixture=lab.fixture_pin)), dict(input=dict(snapshot, chat=1)),
               dict(input=dict(snapshot, accounts=1)), dict(input=dict(snapshot, projection={})),
               dict(input=dict(snapshot, files=10)), dict(input=dict(snapshot, bytes=1))]
    for edit in invalid:
        try:
            stabling(dict(row, **edit))
        except AssertionError:
            continue
        raise AssertionError("Unrecognized stabling change")
    print("Synthetic suite identity controls and", len(invalid), "stabling exclusions passed. No regression results.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--candidate", metavar="FULL_COMMIT", help="require one pass per current suite on matched inputs")
    mode.add_argument("--self-test", action="store_true", help="exercise synthetic receipt identity controls")
    parser.add_argument("--approved-inputs", type=Path, help="independent JSON manifest for --candidate")
    parser.add_argument("--adaptations", action="store_true", help="check runner edits against each receipt's Git commit")
    parser.add_argument("receipts", nargs="*")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if args.approved_inputs and not args.candidate:
        parser.error("--approved-inputs requires --candidate")
    if args.self_test:
        if args.receipts or args.adaptations:
            parser.error("--self-test takes no receipts or adaptations")
        controls()
        sys.exit(0)
    if not args.receipts:
        parser.error("Supply at least one receipt")
    if args.candidate is not None and not re.fullmatch("[a-f0-9]{40}", args.candidate):
        parser.error("Use a full lowercase commit hash")
    approved = None
    if args.approved_inputs:
        try:
            raw = args.approved_inputs.read_bytes()
            approved = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        if not isinstance(approved, dict):
            parser.error("Expected an approved input object")
        print("Approved input manifest SHA-256", hashlib.sha256(raw).hexdigest())
    rows = [read(path) for path in args.receipts]
    passed = [verify(r) for r in rows]
    errors = set_errors(args.candidate, rows, approved) if args.candidate else []
    for error in errors:
        print(error, file=sys.stderr)
    if errors or not all(passed):
        sys.exit(1)
    if args.adaptations:
        for row in rows:
            adaptations(row)
    if args.candidate:
        print("Matched regression receipts", args.candidate, rows[0]["archive"], "overlays", rows[0]["overlays"])
