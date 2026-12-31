"""Print proposed M4-23 inputs before collecting regression receipts.

Run from the nominated checkout with --candidate FULL_COMMIT and the same
--fixture tests/Name.cs options as suite.py. Review the JSON and record its
file SHA-256 independently before using check_suite.py --approved-inputs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import suite
from lab import git, require, root, sha


def manifest(args):
    require(root == Path(__file__).resolve().parents[2], "Run from the checkout root")
    source, fixed, keys = suite.source_inputs(args)
    require(re.fullmatch("[0-9a-f]{40}", args.candidate) and source == args.candidate,
            "Nominate the full checked-out commit")
    driver, lab = Path(suite.__file__), Path(suite.lab.__file__)
    tools = [p.relative_to(root).as_posix() for p in (driver, lab, Path(__file__))]
    tools += [driver.with_name(name).relative_to(root).as_posix() for name in suite.projectors]
    require(set(git("ls-tree", "--name-only", source, "--", *tools).splitlines()) == set(tools) and
            not git("diff", "--name-only", source, "--", *tools), "Modified regression tooling")
    helpers = {name: driver.with_name(name) for name in suite.projectors}
    pins = {name: sha(file) for name, file in helpers.items()}
    result = dict(commit=source, driver=sha(driver), lab=sha(lab), overlays={},
                  stabling=dict(projection=suite.projected, drivers=pins))
    # Hash ZIP members directly. Git checkout filters can change fixture and runner bytes.
    with TemporaryDirectory() as folder:
        archive = Path(folder) / "input.zip"
        suite.source_archive(archive, source, fixed)
        result["archive"] = sha(archive)
        with ZipFile(archive) as z:
            suite.validate_entries(z)
            files = {item.filename for item in z.infolist() if not item.is_dir()}
            runners = {Path(p).stem[5:]: p for p in files if re.fullmatch("scripts/Test-[^/]+[.]ps1", p)}
            require(set(runners) == set(suite.names), "Suite drift")
            result["runners"] = {n: hashlib.sha256(z.read(p)).hexdigest() for n, p in runners.items()
                                 if n != "SkillCapInvestigation"}
            fixtures = {p[6:]: hashlib.sha256(z.read(p)).hexdigest() for p in files
                        if re.fullmatch("tests/[^/]+", p)}
    for key in keys:
        origin = root / key
        require(re.fullmatch("tests/[A-Za-z]+[.]cs", key) and origin.resolve() == origin and
                origin.is_file() and key in files, "Only tracked fixture sources")
        result["overlays"][key] = fixtures[origin.name] = sha(origin)
    result["fixtures"] = fixtures
    require(fixtures and suite.source_inputs(args) == (source, fixed, keys) and
            sha(driver) == result["driver"] and sha(lab) == result["lab"] and
            all(sha(helpers[k]) == v for k, v in pins.items()) and
            all(sha(root / k) == v for k, v in result["overlays"].items()), "Input drift")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--fixture", action="append", default=[])
    try:
        print(json.dumps(manifest(parser.parse_args()), indent=2, sort_keys=True))
    except RuntimeError as exc:
        parser.error(str(exc))
