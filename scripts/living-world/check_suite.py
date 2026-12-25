"""Recompute stage outcomes from sanitized receipts. Historical characterization never earns candidate credit."""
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


if __name__ == "__main__":
    if not all([verify(read(p)) for p in sys.argv[1:]]):
        sys.exit(1)
