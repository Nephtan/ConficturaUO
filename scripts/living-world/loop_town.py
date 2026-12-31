"""One untreated startup and one configured settlement, with the same stage-only elapsed clock."""
import base64
from hashlib import sha256
import gzip
import json
import math
from pathlib import Path
import re
import struct
import sys
import zlib

TREE = "16a2d5410d6e25c064a76ec34bb958d994ca1662"
DURATION = 240
OPTIONS = ["--world", "frozen", "--slots", "--arch", "x86", "--cpu", "six",
           "--seconds", str(DURATION), "--probe", "LoopTown"]
HERE = Path(__file__).resolve().parent
PROBE = HERE/"LoopClock.cs.txt"
ROOT = HERE.parents[1]
SITES = "Data/Shardfolk/Settlements.cfg"
PHASES = ("wait", "mobile", "item", "timer", "pump", "flush", "disposed", "slice", "cycles")
NOTICES = ("", "decisions", "starts", "arrivals", "noRoute", "unobserved", "visible", "interrupted", "quiet")


def lock(lab, args):
    lab.require(__debug__ and sys.argv[1:] == [args.label, *OPTIONS] and
                lab.git("rev-parse", "HEAD:Data") == TREE and not args.cold and args.slots and
                not (lab.root/"docs/living-world/evidence"/(args.label+".json.gz")).exists(),
                "Loop comparison inputs")


def instrument(original):
    text = original.decode("utf-8").replace("\r\n", "\n")

    def change(old, new):
        nonlocal text
        assert text.count(old) == 1, old
        text = text.replace(old, new)

    site = "        public static string Arguments\n"
    change(site, PROBE.read_text("utf-8") + "\n" + site)
    site = "                while (m_Signal.WaitOne())\n                {"
    change(site, "                long lwBefore = Stopwatch.GetTimestamp();\n" + site +
           "\n                    long lwAwake = Stopwatch.GetTimestamp();")
    phases = re.findall(r'^ +TimeSlicePhase\("[^"]+", \w+(?:\.\w+)?\);$', text, re.M)
    assert [p.split('"')[1] for p in phases] == [
        "Mobile.ProcessDeltaQueue", "Item.ProcessDeltaQueue", "Timer.Slice", "MessagePump.Slice",
        "NetState.FlushAll", "NetState.ProcessDisposedQueue", "Core.Slice"]
    for site, key in zip(phases, PHASES[1:]):
        change(site, site + "\n                    long lw" + key + " = Stopwatch.GetTimestamp();")
    site = "                        last = now;\n                    }\n                }"
    change(site, """                        last = now;
                    }
                    LWRecord(lwBefore, lwAwake, lwmobile, lwitem, lwtimer, lwpump,
                        lwflush, lwdisposed, lwslice, Stopwatch.GetTimestamp());
                    lwBefore = Stopwatch.GetTimestamp();
                }""")
    return text.encode("utf-8")


def core(lab, meta):
    target = lab.safe(lab.stage/"Data/System/Source/Main.cs")
    tree = TREE
    if meta["args"]["probe"] == "SaveTown":
        import save_town
        tree, _ = save_town.registration(meta["args"]["label"])
    lab.require(meta["dataTree"] == tree and not meta["edits"], "Clock source")
    pins = meta["clock"] = dict(input=lab.sha(target), driver=lab.sha(Path(__file__)), clock=lab.sha(PROBE))
    code = instrument(target.read_bytes())
    if meta["args"]["probe"] == "SaveTown" and meta["args"]["label"] == "lw431":
        other = lab.here/"SteadyClock.cs.txt"
        pins["longClock"] = lab.sha(other)
        needle = PROBE.read_text("utf-8").encode("utf-8")
        assert code.count(needle) == 1
        code = code.replace(needle, other.read_text("utf-8").encode("utf-8"))
    lab.atomic(target, code)
    pins["output"] = lab.sha(target)


def plan(raw, target):
    assert target in (0, 25) and raw.count(b"target|0") == 1 and b"facets|-" in raw
    return raw.replace(b"target|0", b"target|%d" % target)


def world(lab):
    fixture = lab.frozen/"manifest.json"
    lab.require(lab.sha(fixture) == lab.fixture_pin, "World manifest")
    paths = {p: h for p, h in json.loads(fixture.read_text("utf-8-sig"))["entries"].items()
             if re.fullmatch(r"Saves/(Attachments|Guilds|Items|Mobiles)/[A-Za-z0-9.]+", p)}
    actual = {p.relative_to(lab.stage).as_posix(): lab.sha(lab.safe(p))
              for p in (lab.stage/"Saves").rglob("*") if p.is_file()}
    lab.require(len(paths) == 11 and actual == paths and not (lab.stage/"ShardfolkState").exists(),
                "Unexpected world state")
    return actual


def collect(lab, event, folder):
    for name, kind in (("loop-town.tsv", "events"), ("loops.bin", "clock")):
        path = lab.safe(folder/name)
        if not path.is_file() or not 0 < path.stat().st_size <= 16*lab.MiB:
            continue
        raw = path.read_bytes()
        if kind == "events":
            # No participant names, free-form speech, account data or raw game messages.
            lines = raw.decode("utf-8-sig").splitlines()
            if not all(re.fullmatch(r"(?:sample|start|skip|actor|deal|n)(?:\t[A-Za-z0-9 .,'()/-]{1,96}){3,9}", x)
                       for x in lines):
                event["badEventRows"] = True
                continue
        event[kind] = dict(bytes=len(raw), digest=sha256(raw).hexdigest(),
                           payload=base64.b64encode(zlib.compress(raw, 9)).decode("ascii"))


def unpack(event, key):
    block = event[key]
    raw = zlib.decompress(base64.b64decode(block["payload"], validate=True))
    assert len(raw) == block["bytes"] and sha256(raw).hexdigest() == block["digest"]
    return raw


def series(lab, args, meta, used):
    import estate_bridge
    import visit_rotation

    def observe(arm, target):
        env = lab.prepare(arm, args)
        arm["stageMiB"] = round(lab.usage([lab.stage])/lab.MiB, 1)
        file = lab.safe(lab.stage/SITES)
        original = file.read_bytes()
        lab.atomic(file, plan(original, target))
        arm.update(target=target, settingsBefore=lab.sha(lab.stage/"Info/settings.xml"),
                   planBefore=sha256(original).hexdigest(), planAfter=lab.sha(file),
                   worldBefore=world(lab))
        print("Local, no clients, native target", target, flush=True)
        lab.continuation_room(used)
        lab.launch(arm, args, env, 0, False)
        lab.available(lab.port)
        arm.update(worldAfter=world(lab), infoAfter=visit_rotation.info(lab))
        lab.require(lab.sha(file) == arm["planAfter"] and arm["boots"][0]["locked"] == 1486 and
                    not any(r["saves"] or r["clients"] for r in arm["boots"][0]["rows"]), "Arm integrity")

    # The second process also gets a fresh world, settings and disabled slots at boot index zero.
    baseline = meta["emptyRoster"] = dict(args=vars(args), boots=[])
    with estate_bridge.workspace(lab, lab.stage, used):
        observe(baseline, 0)
    observe(meta, 25)
    meta["comparisonReport"] = compare(meta)
    meta["loopClosed"] = True


def timeline(arm, *, rotating=False, locked=1486):
    if rotating:
        boot = arm["boots"][0]
    else:
        boot, = arm["boots"]
    assert arm["input"]["included"] == 11 and arm["input"]["originalAccounts"] == 0
    assert boot["index"] == 0 and boot["locked"] == locked and boot["save"] == rotating and boot["audited"]
    assert boot["forceCompile"] and len(arm["worldBefore"]) == 11
    if not rotating:
        assert arm["worldBefore"] == arm["worldAfter"] and all(x["saves"] == 0 for x in boot["rows"])
    assert all(x["accounts"] == locked and x["clients"] == x["carry"] == 0
               and x["bodies"] == x["residents"] <= arm["target"] for x in boot["rows"])
    hz = int(boot["runtime"][-1])
    stamps = list(struct.iter_unpack("<10q", unpack(boot, "clock")))
    assert hz > 0 and stamps and all(tuple(sorted(row)) == row for row in stamps)
    assert all(a[-1] <= b[0] for a, b in zip(stamps, stamps[1:]))
    notes = [r.split("\t") for r in unpack(boot, "events").decode("utf-8-sig").splitlines()]
    assert all(row[0] in ("n", "sample", "actor", "start", "skip", "deal") for row in notes)
    samples = [r for r in notes if r[0] == "sample"]
    starts = [r for r in notes if r[0] == "start"]
    actors = [r for r in notes if r[0] == "actor"]
    started = {r[2]: int(r[1]) for r in starts}
    assert len(actors) == len(started) == len(starts) == boot["rows"][-1]["residents"]
    assert {r[1] for r in actors} == started.keys()
    assert len(samples) == len(boot["rows"]) and samples[0][2] == "started" and samples[-1][2] == "end"
    begin, stop = int(samples[0][1]), int(samples[-1][1])
    assert begin <= stamps[0][0] < stamps[-1][-1] <= stop
    events = [(int(r[1]), r[2], int(r[3])) for r in notes if r[0] == "n"]
    assert all(begin <= when <= stop and actor in started and 0 < kind < len(NOTICES) for when, actor, kind in events)
    assert all(earlier[0] <= later[0] for earlier, later in zip(events, events[1:]))
    loops = 0
    for sample, row in zip(samples, boot["rows"]):
        loops += row["loops"]
        assert int(sample[3]) == loops and int(sample[4]) == row["residents"] and sample[2] == row["kind"]
        if 0 < loops < len(stamps):
            # A pulse is a timer callback inside the *next* completed loop.
            assert stamps[loops][3] <= int(sample[1]) <= stamps[loops][4]
        assert sum(t <= int(sample[1]) for t in started.values()) == row["residents"]
    assert loops == len(stamps) and int(samples[-1][-1]) == len(events)
    assert all(0 <= int(sample[6]) <= len(events) and
               (int(sample[6]) == 0 or events[int(sample[6])-1][0] <= int(sample[1])) and
               (int(sample[6]) == len(events) or int(sample[1]) <= events[int(sample[6])][0]) for sample in samples)

    def seconds(t):
        return (int(t)-begin)/hz

    # Aggregate once. A full launch roster makes repeated scans of the same events costly.
    first, totals = {}, {key:[0]*len(NOTICES) for key in started}
    for when, owner, kind in events:
        if kind == 1:
            first.setdefault(owner, when)
        totals[owner][kind] += 1
    roster = []
    for row in starts:
        actor = row[2]
        counts = {k:totals[actor][i] for i, k in enumerate(NOTICES) if i}
        roster.append(dict(serial=int(actor), district=row[4], facet=int(row[3]), role=row[8], trade=row[9],
                           home=list(map(int, row[5:8])), admitted=round(seconds(row[1]), 4),
                           first=round(seconds(first[actor]), 4) if actor in first else None, **counts))
    return dict(boot=boot, hz=hz, begin=begin, duration=seconds(stop), loops=stamps, events=events,
                roster=roster, samples=samples, at=seconds, skipped=[r[2:] for r in notes if r[0]=="skip"],
                deals=[r[1:] for r in notes if r[0]=="deal"])


def percentiles(seq):
    order = sorted(seq)
    return [round(order[math.ceil(len(order)*q/100)-1], 4) for q in (50, 90, 95, 99, 100)] if order else []


def window(t, start, end):
    # Match age, not row ordinal. Include only entire intervals between consecutive completed passes.
    at = t["at"]
    factor = 1000 / t["hz"]
    vectors = []
    for previous, loop in zip(t["loops"], t["loops"][1:]):
        if start <= at(previous[-1]) and at(loop[-1]) <= end:
            raw = loop[-1] - previous[-1]
            work = loop[-1] - loop[1]
            book = loop[0] - previous[-1]
            parts = [y-x for x, y in zip(loop, loop[1:])]
            assert sum(parts[1:]) == work and raw == book + parts[0] + work
            vectors.append([v*factor for v in (raw, work, book, *parts)])
    report = {}
    for i, name in enumerate(("elapsed", "active", "record", *PHASES)):
        values = [v[i] for v in vectors]
        report[name] = dict(ms=percentiles(values), total=round(sum(values), 4), over100=sum(x>100 for x in values))
    report.update(start=start, end=end, loops=len(vectors), waitDriven=sum(v[0]>100 and v[3]>100 for v in vectors))
    # CPU counters only at actual health cuts, inside the common time interval.
    rows = [(int(s[1]), r) for s, r in zip(t["samples"], t["boot"]["rows"]) if start <= at(s[1]) <= end]
    if len(rows) >= 2:
        (a, left), (b, right) = rows[0], rows[-1]
        report.update(cpuStartMs=left["ms"], cpuEndMs=right["ms"])
        for name in ("processorTicks", "gameTicks"):
            report[name] = right[name]-left[name]
        report["cpuDecisions"] = sum(kind == 1 and a <= tick < b
                                     for tick, _, kind in t["events"])
    report.update({name: sum(kind == i and start <= at(tick) < end for tick, _, kind in t["events"])
                   for i, name in enumerate(NOTICES) if i})
    return report


def compare(meta):
    baseline = meta["emptyRoster"]
    assert baseline["target"] == 0 and meta["target"] == 25
    for key in ("input", "source", "dataTree", "clock", "worldBefore", "settingsBefore", "infoAfter",
                "probes", "hostProfile", "planBefore", "coreInputs", "dependencies", "logical"):
        assert baseline[key] == meta[key], key
    assert meta["dataTree"] == TREE and baseline["planBefore"] == baseline["planAfter"] != meta["planAfter"]
    assert baseline["registryProof"]["inputs"] == meta["registryProof"]["inputs"]
    pair = [timeline(x) for x in (baseline, meta)]
    for key in ("configuration", "runtime"):
        assert pair[0]["boot"][key] == pair[1]["boot"][key]
    full = pair[1]
    mature = next((full["at"](r[1]) for r in full["samples"] if r[4:6] == ["25", "0"]), None)
    end = min(DURATION, math.floor(min(t["duration"] for t in pair)))
    # Conservative allowance after the first completed roster. Wake timing is not per admission.
    cut = None if mature is None else math.ceil(mature+25)
    output = dict(fullObserved=mature, fromSecond=cut, commonEnd=end, skipped=full["skipped"],
                  roster=full["roster"], deals=full["deals"], whole=[window(t, 0, end) for t in pair])
    if cut is not None and cut < end:
        output.update(opening=[window(t, 0, cut) for t in pair], settled=[window(t, cut, end) for t in pair])
    return output


def controls():
    code = instrument((ROOT/"Data/System/Source/Main.cs").read_bytes())
    assert code.count(b"long lw") == 9 and code.count(b"m_Signal.WaitOne()") == 1
    assert code.count(b"TimeSlicePhase(") == 8 and code.count(b"LWRecord(") == 2
    original = (ROOT/SITES).read_bytes()
    assert plan(original, 0) == original and plan(original, 25).replace(b"target|25", b"target|0") == original
    fake = dict(loops=[(0,)*10, (1, 106, 107, 108, 109, 110, 111, 112, 113, 114),
                       (115, 119, 120, 121, 222, 223, 224, 225, 226, 227)],
                hz=1000, at=lambda x:x/1000, events=[(120, "1", 1)], samples=[], boot=dict(rows=[]))
    both = window(fake, 0, 1)
    assert both["decisions"] == 1 and both["loops"] == 2 and both["elapsed"]["over100"] == 2
    assert both["waitDriven"] == both["timer"]["over100"] == both["active"]["over100"] == 1
    assert both["record"]["total"] == 2 and both["elapsed"]["total"] == 227
    assert window(fake, 0.114, 1)["waitDriven"] == 0 and window(fake, 0.115, 1)["loops"] == 0
    def payload(data):
        return dict(bytes=len(data), digest=sha256(data).hexdigest(),
                    payload=base64.b64encode(zlib.compress(data)).decode("ascii"))
    roll = b"sample\t0\tstarted\t0\t0\t0\t0\nsample\t152\tpulse\t1\t0\t0\t0\nsample\t228\tend\t2\t0\t0\t0\n"
    boot = dict(index=0, locked=1486, save=False, audited=1, forceCompile=True, runtime=["1000"],
                clock=payload(b"".join(struct.pack("<10q",*v) for v in fake["loops"][1:])),
                events=payload(roll), rows=[dict(kind=k, loops=i, residents=0, bodies=0, accounts=1486,
                                                clients=0, carry=0, saves=0)
                                           for k,i in (("started",0),("pulse",1),("end",1))])
    info = dict(boots=[boot], input=dict(included=11, originalAccounts=0), target=0,
                worldBefore=dict.fromkeys(range(11)), worldAfter=dict.fromkeys(range(11)))
    assert not timeline(info)["roster"]
    for bad in (roll.replace(b"152",b"117"), roll.replace(b"end\t2",b"end\t1")):
        boot["events"] = payload(bad)
        try:
            timeline(info)
        except AssertionError:
            continue
        raise AssertionError("wrong tick accepted")
    print("Clock anchors, only target changed, wait, active, edge and attribution checks passed.")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Verification needs assertions")
    if sys.argv[1:] == ["--controls"]:
        controls()
    else:
        assert len(sys.argv) == 3 and sys.argv[1] == "--closed" and re.fullmatch(r"lw[0-9]{3,4}", sys.argv[2])
        path = ROOT/"docs/living-world/evidence"/(sys.argv[2]+".json.gz")
        raw = gzip.decompress(path.read_bytes())
        study = json.loads(raw)
        assert study["success"] and study["loopClosed"] and study["args"]["label"] == sys.argv[2]
        result = compare(study)
        assert result == study["comparisonReport"]
        print("Verified", sha256(raw).hexdigest(), len(result["roster"]), "residents.")
        for stage in ("whole", "opening", "settled"):
            for w in result.get(stage, []):
                print(stage, w["loops"], w["decisions"], "p50/p90/p95/p99/max",
                      {k:w[k]["ms"] for k in ("elapsed", "wait", "active", "timer", "slice")})
