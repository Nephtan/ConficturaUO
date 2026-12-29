"""Offline staging and custody verification of the single M4 mage component."""
import argparse
import gzip
from hashlib import sha256
import json
import sys
from unittest.mock import patch
import lab
import loot_trial as trial
import machine
import register
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight():
    lab.preflight()
    old = argparse.ArgumentParser.parse_args
    options = []

    def parse(parser):
        options.append(old(parser, trial.ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", parse), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert args.arch == 'x86' and args.cold and args.periods == 1 and not args.people and not args.overlay
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == "1" and not (lab.stage/"Saves").exists()
        registry = register.proof(lab)["inputs"]
        print("Registry", registry, flush=True)
        print("Gameplay", meta["lootStage"]["clean"], flush=True)
        assert "LootTown" in meta["probes"] and "UmbraGuard" in meta["probes"]
        compile_stage(lab, env)
        assert trial.digest(meta) == trial.INPUTS and registry == trial.REGISTRY, "Pin exact compiled inputs"
        raise StopSource()

    with lab.exclusive(), patch.object(machine, "build", sources), patch.object(register, "install", stop), \
            patch.object(lab, "restore", no_io), patch.object(lab, "launch", no_io):
        try:
            lab.prepare(meta, args)
        except StopSource:
            assert not (lab.stage/"Saves").exists()
        else:
            raise RuntimeError("Missed compiler boundary")


if __name__ == "__main__":
    assert __debug__ and sys.argv[1:] == ["--preflight"]
    preflight()
