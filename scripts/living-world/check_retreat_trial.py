"""Compile the registered retreat without starting a server or loading a world."""
import argparse
from unittest.mock import patch
import sys

import lab
import machine
import register
import retreat_trial as trial
from check_native_town import sources
from check_seller_inputs import StopSource, no_io
from check_tool_town import compile_stage


def preflight():
    lab.preflight()
    options = []
    parse = argparse.ArgumentParser.parse_args

    def capture(parser):
        options.append(parse(parser,trial.ARGS))
        raise StopSource()

    with patch.object(argparse.ArgumentParser, "parse_args", capture), patch.object(lab, "launch", no_io):
        try:
            lab.main()
        except StopSource:
            pass
    args, = options
    assert not args.cold and not args.overlay and not args.people and args.arch == "x86"
    meta = dict(args=vars(args), boots=[])

    def stop(lab, args, meta, env):
        assert env["LW_STERILE"] == "1" and not (lab.stage/"Saves").exists()
        print("Retreat observer pins", meta["retreatStage"])
        print("Registry", register.proof(lab))
        compile_stage(lab, env)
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
    if __debug__ and sys.argv[1:] == ["--preflight"]:
        preflight()
    else:
        raise SystemExit("Use --preflight with assertions")
