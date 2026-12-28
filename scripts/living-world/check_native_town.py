"""Offline composition of the native skill sources with the reviewed Umbra probes."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
import subprocess
import sys
from unittest.mock import patch

import lab
import machine
import seller_trial
import umbra
import umbra_life as life
import work_first_town
from check_seller_inputs import StopSource, diff, no_io
from opening_trial import build, hashes


def verify_native():
    targets = life.inputs(lab, lab.root)
    assert lab.git("rev-parse", "HEAD:Data") == "3bad5f0eac5bd64d15dd3901267e38f50805a8c8"
    assert set(lab.git("diff", "--name-only", "2eaa9cab", "HEAD", "--", "Data").splitlines()) == {
        p.relative_to(lab.root).as_posix() for p in targets.values()}
    old = {k: subprocess.check_output(["git", "show", "2eaa9cab:" + p.relative_to(lab.root).as_posix()],
                                      cwd=lab.root).decode("utf-8-sig").replace("\r\n", "\n")
           for k, p in targets.items()}
    current = {k: p.read_text("utf-8-sig") for k, p in targets.items()}
    assert current == build(old, False)
    base = lab.root / "docs/living-world/evidence"
    skills = (base / "starting-skills.json").read_bytes().replace(b"\r\n", b"\n")
    sales = (base / "seller-inputs.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(skills).hexdigest() == life.SKILLS and sha256(sales).hexdigest() == seller_trial.PIN
    pin, witness = json.loads(skills), json.loads(sales)
    assert hashes(old) == seller_trial.skill(witness, "canonical", pin["canonicalSHA256"])
    assert hashes(current) == seller_trial.skill(witness, "candidate", pin["candidateSHA256"])
    return witness, seller_trial.skill(witness, "composed", {**pin["candidateSHA256"], **life.COMPOSED})


def sources(lab, args, meta, env):
    base = lab.stage / "Data/System/Source"
    meta["coreInputs"] = {f.relative_to(base).as_posix(): lab.sha(lab.safe(f))
                          for f in base.rglob("*") if f.is_file() and f.suffix in (".cs", ".csproj", ".ico", ".config")
                          and not {"bin", "obj"}.intersection(f.relative_to(base).parts)}
    assert len(meta["coreInputs"]) == 123


def compose():
    assert __debug__
    lab.preflight()
    assert not lab.git("status", "--porcelain", "--", "Data")
    witness, composed = verify_native()
    ref = umbra.reference()
    args = life.options(ref, bounded=True, sale=True)
    meta = dict(args=args, boots=[], umbra={}, livelihood={}, workBoundary={})
    result = {}

    def work(lab, meta, env):
        work_first_town.materialize(lab, meta)
        env["LW_WORK_FIRST"] = "1"

    def stop(lab, meta, env):
        after = {k: lab.safe(p).read_text("utf-8-sig") for k, p in life.inputs(lab, lab.stage).items()}
        assert hashes(after) == composed, diff(composed, hashes(after))
        assert sha256(seller_trial.seller_edges(after["DailyLife.cs"]).encode()).hexdigest() == witness["recorded"]
        before = {k: deepcopy(umbra.expected(ref, k)) for k in umbra.LOCK if k != "addressLimit"}
        import work_boundary
        assert before["coreInputs"]["Timer.cs"] == work_boundary.BASE
        before["coreInputs"]["Timer.cs"] = work_boundary.PINS["Timer"]
        before["tradeAudit"]["ShopCatalog"] = life.CATALOG
        before["armorerCatalog"] = before["tinkerCatalog"] = life.CATALOG[0]
        prior = {k: seller_trial.expected(witness, k, v) for k, v in before.items()}
        now = json.loads(json.dumps({k: meta[k] for k in prior}))
        changes = diff(prior, now)
        assert all(k == "dataTree" or k.endswith((".DailyLife", ".ResidentRegistry")) for k in changes), list(changes)
        files = {p: lab.sha(lab.safe(lab.stage / p)) for p in witness["files"]}
        assert set(diff(witness["files"], files)) == {"Data/Scripts/Custom/Shardfolk/DailyLife.cs"}
        result.update(changes=changes, files=files, composed=composed)
        raise StopSource

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(life, "priced_work", work), \
            patch.object(umbra, "install", stop), patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            with redirect_stdout(StringIO()):
                lab.prepare(meta, argparse.Namespace(**args))
        except StopSource:
            assert not any((lab.stage / x).exists() for x in ("Saves", "ConficturaServer.exe", "_imagex86"))
        else:
            raise RuntimeError("Missed offline boundary")
    return result


def check():
    """Run the actual registration and preparation through the last source edit."""
    import work_boundary
    from check_life_cut import rejects
    assert __debug__
    lab.preflight()
    args, meta = umbra.enrollment(lab, life, bounded=True, sale=True, native=True)
    witness, combined = verify_native()
    assert args.label == "lw312" and args.roster == "umbra" and args.periods == 2
    assert not any((args.return_window, args.pair_work, args.prepared_window))
    ref = umbra.reference()
    install = umbra.install

    def stop(lab, meta, env):
        # Source checks have no exe. Supply only the expected address flag as a test vector.
        meta["addressLimit"] = ref["addressLimit"]
        assert life.registered_options(meta, ref)["native"]["composed"] == combined
        life.verify_inputs(meta, ref)
        paths = ("dataTree", "args.label", "args.periods", "args.seconds", "args.roster", "args.return_window",
                 "args.pair_work", "args.prepared_window", "nativeTown", "workBoundary.study", "workBoundary.attempt",
                 "saleWatch.input", "coreInputs.Timer.cs", "probes.Town", "workFirst.DailyLife",
                 "coldGap.ResidentRegistry", "livelihood.prices", "deferSale.StreetOffers")
        for path in paths:
            altered = deepcopy(meta)
            parts = path.split(".", 1)
            target = altered[parts[0]] if len(parts) == 2 else altered
            assert parts[-1] in target
            target[parts[-1]] = "unexpected"
            rejects(life.verify_inputs, altered, ref)
        for field in ("saleWatch", "nativeTown"):
            rejects(life.verify_inputs, {k: v for k, v in meta.items() if k != field}, ref)
        for field in ("timerDelay", "window", "workPair", "nativeGate"):
            rejects(life.verify_inputs, dict(meta, **{field: {}}), ref)
        install(lab, meta, env)
        assert meta["workBoundary"]["pins"] == work_boundary.PINS
        assert meta["probes"]["UmbraGuard"] == umbra.GUARD and meta["probes"]["Town"] == life.WITNESS
        assert meta["livelihood"]["before"] == combined
        assert meta["livelihood"]["after"] == dict(combined, **{"DailyLife.cs": witness["recorded"]})
        assert not meta["boots"] and life.limit(meta) == 3
        assert env["LW_RETURN_CUT"] == "0" and all(env["LW_" + k] == "1" for k in umbra.MODES)
        raise StopSource

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(umbra, "install", stop), \
            patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            with redirect_stdout(StringIO()):
                lab.prepare(meta, args)
        except StopSource:
            assert not any((lab.stage / x).exists() for x in ("Saves", "ConficturaServer.exe", "_imagex86"))
        else:
            raise RuntimeError("Missed offline boundary")
    print("Native skills and seller inputs matched, 123 core inputs, 24 refusals, no admission")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    else:
        assert sys.argv[1:] == ["--compose"]
        report = compose()
        raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
        assert sha256(raw).hexdigest() == seller_trial.SKILL_INPUT
        print(sha256(raw).hexdigest(), sorted(report["changes"]))
