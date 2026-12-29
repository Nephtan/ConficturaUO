"""Recompute individual results, or check one frozen suite set with --candidate FULL_COMMIT.

For release review, supply --approved-inputs JSON from the independently frozen build.
Use commit (full Git ID), archive (suite.snapshot ZIP), driver (suite.py), lab (lab.py),
fixtures (tests/ basenames after overlays), overlays (tests/... paths, {} if none)
and runners (current suite names to original Test-*.ps1 hashes). All hashes are SHA-256
of the exact bytes. Never generate the approval file from the receipts under review.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from check_scale import read
from suite import fixtures, names, modes, world, lab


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
            assert r["input"] == dict(included=19, originalAccounts=0, fixture=lab.fixture_pin)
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
    print("Synthetic suite identity controls passed. No regression results.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--candidate", metavar="FULL_COMMIT", help="require one pass per current suite on matched inputs")
    mode.add_argument("--self-test", action="store_true", help="exercise synthetic receipt identity controls")
    parser.add_argument("--approved-inputs", type=Path, help="independent JSON manifest for --candidate")
    parser.add_argument("receipts", nargs="*")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions must be enabled")
    if args.approved_inputs and not args.candidate:
        parser.error("--approved-inputs requires --candidate")
    if args.self_test:
        if args.receipts:
            parser.error("--self-test takes no receipts")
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
    if args.candidate:
        print("Matched regression receipts", args.candidate, rows[0]["archive"], "overlays", rows[0]["overlays"])
