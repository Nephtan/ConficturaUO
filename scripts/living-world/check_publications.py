"""Offline controls for the single passive reservation fixture. No boot, build or file writes."""
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from collections import Counter
import sys

import lab
import reservation_fixture as probe
import check_modes
from check_reservations import Four
from reservation_watch import Watch

CHANNELS = ("counts.tsv", "queues.tsv", "people.tsv", "slices.tsv")
META = dict(args=dict(probe="Reservations"), addressLimit=2**31)


def files(rows):
    return {name: ("\n".join(v) + ("\n" if v else "")).encode() for name, v in zip(CHANNELS, rows)}


def report(i, boot, active, kind="pulse"):
    values = dict.fromkeys(lab.fields, 0)
    values.update(kind=kind, ms=10+5000*i, healthy=True, bodies=4, residents=4,
                  loops=int(i != 0), queue=72+int(i == 3))
    return "\t".join(map(str, [*values.values(), boot, i, 100, 0, int(active)]))


def stream(key, active=True):
    # Include adjacent identical counters and loops with different process samples.
    four = Four()
    four.claim(1, 22)
    four.step(1)
    four.poll()
    four.renew(1)
    four.step(1)
    four.arrive(1)
    four.poll()
    for i in range(3, 8):
        if i == 5:
            four.close(1)
        four.poll(end=i == 7)
    groups = [[[report(0, key, active, "started")], [], [], []]]
    start = 0
    for i, end in enumerate([j for j, r in enumerate(four.log) if "\tflush\t" in r], 1):
        rows = [r for r in four.log[start:end+1] if active or "\towner\t" not in r]
        rows[-1] += "\t" + str(len(rows)-1) + "\t" + key + "\t" + str(i)
        q = "\t".join(map(str, [*four.q[i-1], key, i]))
        groups.append([[report(i, key, active, "end" if i == 7 else "pulse")], [q], rows, ["10"]])
        start = end+1
    return groups


def merged(parts):
    return files([[r for block in parts for r in block[i]] for i in range(4)])


def sample(reader, snapshot, final=False):
    with patch.object(probe, "read", side_effect=lambda folder, name: snapshot[name]):
        return lab.samples(Path("unused"), META, reader.event, reader, final)


def setup(active=True):
    env = {}
    reader = probe.Publications(dict(index=2 if active else 1), env)
    assert env == dict(LW_RES_BOOT=reader.key, LW_OWNER=str(int(active)))
    return reader, stream(reader.key, active)


def stopped(reader, raw, correct, why=None):
    try:
        sample(reader, raw, True)
    except RuntimeError as error:
        assert reader.audit["stopped"] and (not why or why == str(error)), (why, error)
        reason = str(error)
    else:
        raise AssertionError("Malformed prefix accepted")
    try:
        sample(reader, correct, True)
    except RuntimeError as error:
        assert str(error) == "Previous publication stop"
    else:
        raise AssertionError("Later data erased a failed publication")
    return reason


def corrupt(parts, channel, change):
    # Affect one channel at 3 while the same count/loop values occur at 2.
    if change == "omitted":
        parts[3][channel] = []
    elif change == "repeated":
        parts[3][channel] = parts[2][channel]
    elif change == "swap":
        parts[2][channel], parts[3][channel] = parts[3][channel], parts[2][channel]
    else:
        row = parts[3][channel][-1].split("\t")
        row[(-5 if channel == 0 else -2) + int(change == "sequence")] = "bad" if change == "boot" else "4"
        parts[3][channel][-1] = "\t".join(row)


def controls():
    failures = Counter()
    for active in (False, True):
        reader, parts = setup(active)
        assert sample(reader, merged([])) == []
        for i in (1, 2, 2, 5, 8):
            assert len(sample(reader, merged(parts[:i]))) == i
        sample(reader, merged(parts), True)
        assert len(reader.marks) == 7 and not reader.audit["stopped"]
        w = Watch(reader.event["queues"]).replay(reader.event["town"])
        assert w.invalid is None and w.done and w.verdict == ("CLEAR" if active else "STOP"), w.stop
        if active:
            assert w.pulses[0]["status"] == {1: "walking"} and w.pulses[1]["status"] == {1: "arrived"}
        else:
            assert w.stop[2] == "missing current identity witness"
    for channel in range(4):
        for why in ["partial", "late", "missing"] + (["omitted", "repeated", "swap", "boot", "sequence"]
                                                       if channel < 3 else []):
            reader, parts = setup()
            good = merged(parts)
            if why in ("partial", "late", "missing"):
                bad = dict(good)
                k = CHANNELS[channel]
                bad[k] = good[k][:-1] if why == "partial" else merged(parts[:-1])[k] if why == "late" else b""
            else:
                corrupt(parts, channel, why)
                bad = merged(parts)
            failures[stopped(reader, bad, good)] += 1
    for why in ("omit trio", "tail", "swapped trio", "new loop", "drop", "no owner",
                "false owner", "epoch", "request", "omitted event", "changed count", "prior change",
                "sequence reset", "spoofed roster", "duplicate owner", "lost action"):
        reader, parts = setup()
        good = merged(parts)
        if why == "prior change":
            sample(reader, merged(parts[:3]))
            row = parts[1][0][0].split("\t")
            row[lab.fields.index("queue")] = "70"
            parts[1][0][0] = "\t".join(row)
        elif why == "omit trio":
            del parts[3]
        elif why == "tail":
            parts.pop()
        elif why == "swapped trio":
            parts[2], parts[3] = parts[3], parts[2]
        elif why == "sequence reset":
            for i in range(3):
                corrupt(parts, i, "repeated")
        elif why == "new loop":
            parts[3][2][-1] = parts[3][2][-1].replace("\t1\tFalse", "\t2\tFalse")
        elif why == "drop":
            parts[3][2][-1] = parts[3][2][-1].replace("flush\t0", "flush\t1")
        elif why == "lost action":
            parts[1][2] = [r for r in parts[1][2] if "\twalk\t" not in r]
        elif why == "omitted event":
            parts[3][2] = [r for r in parts[3][2] if "\tqueues\t" not in r]
        elif why == "changed count":
            parts[3][1][0] = parts[3][1][0].replace("\t4\t0", "\t3\t0")
        elif why == "spoofed roster":
            parts[3][2] = [r.replace("lw-3", "lw-1") for r in parts[3][2]]
        else:
            index = next(i for i, row in enumerate(parts[2][2]) if "\towner\t" in row)
            row = parts[2][2][index]
            if why == "no owner":
                del parts[2][2][index]
            elif why == "duplicate owner":
                parts[2][2].insert(index, row)
            else:
                parts[2][2][index] = (row.replace("True", "False") if why == "false owner" else
                                      row.replace("lw-0\t1", "lw-0\t2") if why == "epoch" else
                                      row.replace("lw-0", "lw-1"))
        if why in ("no owner", "duplicate owner"):
            f = parts[2][2][-1].split("\t")
            f[6] = str(len(parts[2][2])-1)
            parts[2][2][-1] = "\t".join(f)
        failures[stopped(reader, merged(parts), good)] += 1
    # Missing/late data at the first non-final poll cannot pass on subsequent catch-up.
    for k in CHANNELS:
        reader, parts = setup()
        good = merged(parts)
        first = merged(parts[:3])
        first[k] = merged(parts[:2])[k]
        try:
            sample(reader, first)
        except RuntimeError as error:
            assert reader.audit["stopped"]
            failures[str(error)] += 1
        else:
            raise AssertionError("Unsealed decision")
        try:
            sample(reader, good, True)
        except RuntimeError as error:
            assert str(error) == "Previous publication stop"
        else:
            raise AssertionError("Late publication accepted")
    return failures


def pressure():
    trials = []
    for stride in (1, 3):
        for field in ("queue", "handles", "waiting", "routes", "reserved"):
            for last in (False, True):
                # A fall can be present by the time the reader sees the first crossing.
                data, counters = [], []
                end = 4*stride+1
                for i in range(end+1+int(not last)):
                    ramp = (i-1)//stride if i >= 1 and (i-1) % stride == 0 and i <= end else 0
                    row = report(i, "test", False, "started" if not i else "end" if i == end and last
                                 else "pulse").split("\t")[:-5]
                    q = [i*5000, 0, 0, 0]
                    if field in lab.fields:
                        row[lab.fields.index(field)] = str(ramp)
                    else:
                        q[("ms", "waiting", "routes", "reserved").index(field)] = ramp
                    data.append("\t".join(row))
                    if i:
                        counters.append("\t".join(map(str, q)))
                try:
                    lab.pressure(META, {"index": 2}, Path("unused"), (data, counters))
                except RuntimeError as exc:
                    assert str(exc) == "Growth of " + field, (field, stride, last, exc)
                    trials.append((field, stride, last))
                else:
                    raise AssertionError((field, stride, last))
    return len(trials)


def sources():
    folder = lab.root / lab.SCRIPT
    copies = {folder / ("LW"+name+".cs"): (lab.here / (name+".cs.txt")).read_text("utf-8-sig").encode()
              for name in ("Town", "Session")}
    for name in ("StandingSpots", "ResidentTravel", "Errands"):
        p = folder / "Custom/Shardfolk" / (name+".cs")
        copies[p] = p.read_text("utf-8-sig").encode()
    originals = dict(copies)
    read = Path.read_text

    def digest(p):
        return sha256(copies[p]).hexdigest() if p in copies else lab.sha(p)

    def replace(p, new):
        assert p in originals
        copies[p] = new

    double = SimpleNamespace(stage=lab.root, here=lab.here, SCRIPT=lab.SCRIPT, safe=lambda p: p,
                             atomic=replace, sha=digest)
    meta, env = dict(probes={}), {}
    with patch.object(Path, "read_text", lambda p, *a: copies[p].decode() if p in copies else read(p, *a)):
        probe.install(double, meta, env)
    assert env == {"LW_PEOPLE": "4", "LW_ROSTER": "original", "LW_CYCLE": "1"}
    assert set(copies) == set(originals) and all(copies[k] != originals[k] for k in copies)
    for k, code in copies.items():
        assert code.count(b"{") == code.count(b"}")
        assert code.count(b"Session.Stamp") == (2 if k.stem == "LWTown" else 0)
    assert b"LW.Town.CaptureOwner(pair.Key);" in copies[folder / "Custom/Shardfolk/StandingSpots.cs"]
    assert meta["probes"] == {n: digest(folder / ("LW"+n+".cs")) for n in ("Session", "Town")}
    return {k.stem: digest(k) for k in copies}


def guards():
    def attempt(args):
        def git(*parts):
            return probe.TREE if parts == ("rev-parse", "HEAD:Data") else ""
        with patch.object(lab, "preflight", side_effect=check_modes.Ready), patch.object(lab, "git", git), \
                patch.object(sys, "argv", ["lab", *args]):
            try:
                lab.main()
            except check_modes.Ready:
                return True
            except RuntimeError:
                return False
        raise AssertionError("Lost preflight boundary")
    assert attempt(probe.COMMAND)
    assert not attempt(["other", *probe.COMMAND[1:]])
    assert not attempt(probe.COMMAND[:-1]+["33"])
    for extra in (["--slots"], ["--people", "4"], ["--world", "frozen"], ["--roster", "mixed"],
                  ["--chain"], ["--cpu", "dual"], ["--overlay", "uncommitted"], ["--periods", "2"]):
        assert not attempt(probe.COMMAND + extra)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    guards()
    print("Exact CLI only. In-memory staged scripts", sources())
    with patch.object(lab, "native_control", False, create=True):
        results = controls()
        assert sum(results.values()) == 47 and pressure() == 20
        print("Matched control and recording streams. Rejected", sum(results.values()), dict(results))
        print("Pressure stops at terminal and intermediate growth, both cadences, five metrics", 20)
