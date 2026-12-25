"""Admission-only overrides in a disposable stage, from the pinned historical ladder."""
import ast
import hashlib
from pathlib import Path
import re

pin = "06fecd32eba5440675817a628df1c641a691572cc793971d2a22da4ee900e3dd"
populations = (0, 1, 10, 25, 50, 100, 200, 400, 500, 800, 1600, 3200, 4096)


def configure(lab, args, meta):
    meta["capacity"] = dict(driver=lab.sha(Path(__file__)))
    if lab.native_control:
        lab.require(args.layout == "control" and not args.people, "Only unmodified zero control")
        path = lab.safe(lab.stage / lab.SCRIPT / "LWScale.cs")
        lab.atomic(path, b"#define NATIVE_CONTROL\n" + path.read_bytes())
        meta["probes"]["Scale"] = lab.sha(path)
        return

    # Use the same admission policy, on this commit's data. Nothing in S is run in place.
    path = lab.research / "Lab/rungs.py"
    lab.require(lab.sha(path) == pin, "Admission helper changed")
    functions = [n for n in ast.parse(path.read_text("utf-8-sig")).body
                 if isinstance(n, ast.FunctionDef) and n.name in ("create", "sha_bytes")]
    lab.require(len(functions) == 2, "Admission helper functions")
    scope = dict(configs=["Population.cfg", "HomeQuotas.cfg", "Places.cfg", "Settlements.cfg"],
                 targets=populations, city="town|1|the City of Britain|3010|1010|5",
                 SRC=lab.stage, sub=Path("Data/Shardfolk"), safe=lab.safe, require=lab.require, hashlib=hashlib)
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), scope)
    updates, inputs = scope["create"](args.layout, args.people)
    for name, data in updates.items():
        dest = lab.safe(lab.stage / scope["sub"] / name)
        lab.require(lab.sha(dest) == inputs[name][0], "Admission source drift")
        if inputs[name][0] != inputs[name][1]:
            lab.atomic(dest, data)
        lab.require(lab.sha(dest) == inputs[name][1], "Admission output drift")
    meta["capacity"].update(admission=pin, inputs=inputs)


def collect(lab, event, folder):
    path = folder / "scale.tsv"
    if path.exists():
        data = path.read_text().splitlines()
        lab.require(all(re.fullmatch(r"(pulse|actor|bill|stats|boot)(\t[a-zA-Z0-9_,.' -]+)+", row)
                        for row in data), "Unexpected scale record")
        event["scale"] = data
    ticks = folder / "steps.tsv"
    if ticks.exists():
        event["ticks"] = [int(x) for x in ticks.read_text().splitlines()]


def check(lab, args, event):
    lab.require(event.get("scale") and event.get("ticks"), "Missing scale census")
    pulses = [line.split("\t") for line in event["scale"] if line.startswith("pulse\t")]
    lab.require(len(pulses) >= 5 and pulses[0][1] == "open" and pulses[-1][1] == "end" and
                sum(int(r[4]) for r in pulses) == len(event["ticks"]), "Truncated scale census")
    lab.require(all(int(r[5]) == 0 and int(r[12]) <= args.people and int(r[15]) == 0 and
                    r[16] == str(args.layout == "paused") for r in pulses), "Scale service interruption")
    matched = [r for r in pulses if int(r[12]) == args.people and r[14] == "False"]
    lab.require(len(matched) >= 5 and matched == pulses[-len(matched):], "Target not sustained")
    if args.ladder:
        timeline = [r for r in matched if r[1] != "end"]
        lab.require(len(timeline) >= 13 and int(timeline[-1][2])-int(timeline[0][2]) >= 60000,
                    "Short ladder exposure")
    if event["index"]:
        lab.require(all(int(r[12]) == args.people for r in pulses), "Changed continuing cohort")
    event["frequency"] = int(event["scale"][0].split("\t")[1])
    lab.require(event["frequency"] > 0, "Invalid timer frequency")
    event["settledMs"] = int(matched[0][2])
