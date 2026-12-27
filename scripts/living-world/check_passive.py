"""Reconstruct all four channels of lw296. Observe only. Never opens or writes a world."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from check_machine import check as machine
from check_mining_stop import rising
from check_town import times
from check_publications import CHANNELS
from lab import fields
from reservation_watch import Watch


SOURCE = "472ffebb247a902c434dad0ad020b282632aa2f1"
RAW = "6dce25c61328aa2aca13cd22162538953665465cffc38a429593d53c18d92c68"


def rebuild(b):
    a = b["observer"]
    rows = b["rows"]
    marks, log = a["marks"], b["town"][:]
    seals = [i for i, r in enumerate(log) if r.split("\t")[1] == "flush"]
    assert len(seals) == len(b["queues"]) == len(marks)
    assert len(rows) == len(a["process"])
    process = [[r[k] for k in fields]+suffix for r, suffix in zip(rows, a["process"])]
    q = []
    for no, end in enumerate(seals):
        qa, ta, recorded, when, closed, count, loops = marks[no]
        assert recorded == rows[no+1]["ms"] and when == b["queues"][no][0]
        assert closed == int(log[end].split("\t")[0]) and loops == sum(r["loops"] for r in rows[1:no+2])
        q.append(b["queues"][no]+qa)
        log[end] += "\t" + str(count) + "\t" + "\t".join(ta)
    def tsv(table):
        return ["\t".join(map(str, r)) for r in table]
    out = [tsv(process), tsv(q), log, list(map(str,b["ticks"]))]
    def match(lines, expected):
        for eol in ("\r\n","\n"):
            body = (eol.join(lines)+eol).encode()
            for raw in (body, b"\xef\xbb\xbf"+body):
                if sha256(raw).hexdigest() == expected:
                    return raw
        raise AssertionError("Unreproducible observation bytes")
    return {name: match(lines, h) for name,lines, h in zip(CHANNELS,out,a["sha256"],strict=True)}


def verify(b):
    # Start from the four original byte streams, reverse-join every mark to its writer.
    raw = rebuild(b)
    report, queue, town, ticks = [[r.split("\t") for r in data.decode("utf-8-sig").splitlines()]
                                   for data in raw.values()]
    a = b["observer"]
    i = b["index"]
    assert not a["stopped"] and not b.get("forced") and not b["stalls"] and b["audited"]
    assert b["forceCompile"] and b["environment"][3:] == ["1", "0", "0", "True"]
    assert a["active"] == (i == 2)
    assert all(row[-5:-3] == [a["boot"], str(j)] and int(row[-1]) == int(i == 2)
               for j, row in enumerate(report))
    assert len(queue) == (7 if i else 2)
    assert [r[0] for r in report] == ["started"] + ["pulse"]*(len(queue)-1) + ["end"] + ([] if i else ["saved"])
    assert not rising(b["rows"], ("queue", "handles")) and not rising(b["queues"], (1, 2, 3))
    assert all(r["accounts"] == r["clients"] == r["carry"] == 0 and r["healthy"] == "True" for r in b["rows"])
    ends = [-1] + [j for j, row in enumerate(town) if row[1] == "flush"]
    assert len(ends) == len(queue)+1 and ends[-1]+1 == len(town)
    seen = Counter()
    at = len(ticks)
    for j in range(len(queue), 0, -1):
        stop = ends[j]
        seal, sample, counter = town[stop], report[j], queue[j-1]
        block = town[ends[j-1]+1:stop]
        assert seal[2] == "0" and int(seal[6]) == len(block)
        assert seal[-2:] == counter[-2:] == sample[-5:-3] == [a["boot"], str(j)]
        assert seal[4] == sample[fields.index("loops")] and seal[5] == str(sample[0] == "end")
        at -= int(seal[4])
        assert at >= 0 and not any(v[1] == "bill" for v in block)
        q, = [v for v in block if v[1] == "queues"]
        assert q[2:5] == counter[1:4] and int(q[0]) <= int(counter[0]) <= int(seal[0])
        held = [v for v in block if v[1:2] == ["spot"] and v[3] == "held"]
        owners = [v for v in block if v[1] == "owner"]
        assert len(held) == len({r[2] for r in held}) == int(counter[3])
        assert len(owners) == (len(held) if i == 2 else 0)
        for owner, spot in zip(owners, held):
            who = spot[2]
            assert owner[2:] == [who, a["actors"][who], spot[4], "True"]
            assert int(spot[0]) <= int(owner[0]) <= int(q[0])
            seen[who] += 1
    assert at == 0 and seen == (Counter({"2": 3, "3": 3, "4": 5, "5": 7}) if i == 2 else Counter())
    assert [r[2] for r in a["reads"] if r[3]] == ([0, 2, 2] if not i else list(range(8)))
    assert a["reads"][-1][4] and all(not r[4] for r in a["reads"][:-1])
    for poll, n, count, changed, final, cost in a["reads"]:
        if not final:
            assert b["watchMs"][poll-1][2] == b["rows"][n-1]["ms"]
        assert cost > 0 and count <= n
    print(i, "streams", list(map(len, raw.values())), "owner matches", dict(seen))
    return town


def inspect(b):
    w = Watch(b["queues"]).replay(b["town"])
    assert w.done and w.invalid is None and w.first is None and not w.behavior
    assert not any(r["alarms"] or r["faults"] for r in w.pulses)
    assert Counter(s for p in w.pulses for s in p["status"].values()) == {"arrived": 12, "walking": 6}
    assert list(w.live) == [5] and w.pulses[-1]["status"] == {5: "arrived"}
    final = [r.split("\t") for r in b["town"] if "\tspot\t5\theld\t" in r][-1]
    assert final[5:9] == final[11:15] and int(final[9]) > int(final[10])
    if b["index"] == 1:
        assert w.verdict == "STOP" and w.stop == (0, 2, "missing current identity witness")
    else:
        assert w.verdict == "CLEAR" and not w.stop
        challenge(b)
    print("offline", w.verdict, "last still held seconds", (int(final[9])-int(final[10]))/1e7)
    # The terminal sample in the children was read after shutdown.
    ends = [i for i, v in enumerate(b["town"]) if "\tflush\t" in v]
    for n, pos in enumerate(ends, 1):
        prefix = Watch(b["queues"][:n]).replay(b["town"][:pos+1])
        assert prefix.invalid is None and prefix.pulses == w.pulses[:n] and prefix.stop == w.stop
    hz = int(b["runtime"][-1])
    log = b["observer"]
    loop = sorted(b["ticks"])
    print("loop ms", times(x*1000/hz for x in loop),
          "observer us", times(int(r[-3])*1e6/hz for r in log["process"][1:]),
          "owner us", sum(int(r[-2]) for r in log["process"])*1e6/hz)
    print("decision read ms", times(r[-1]/1e6 for r in log["reads"] if r[3] and r[2]),
          "CPU game/process ms", [(b["rows"][-1][k]-b["rows"][0][k])/1e4
                                  for k in ("gameTicks", "processorTicks")])
    return loop[math.ceil(0.95*len(loop))-1]*1000/hz


def challenge(b):
    # Retain every later clean survey, including the original terminal publication.
    rejected = 0
    log = b["town"]
    for i, line in enumerate(log):
        row = line.split("\t")
        if row[1] != "owner":
            continue
        other = "lw-" + str((1+int(row[3][-1])) % 4)
        for bad in (None, row[:-1]+["False"], row[:3]+[other]+row[4:],
                    row[:4]+[str(int(row[4])+1), "True"]):
            changed = log[:i] + (["\t".join(bad)] if bad else []) + log[i+1:]
            w = Watch(b["queues"]).replay(changed)
            assert w.verdict == "STOP" and w.stop[0] == sum("\tflush\t" in r for r in log[:i])
            rejected += 1
    assert rejected == 72
    print("Actual owner omissions, inactive, mismatched request or epoch rejected", rejected)


def verify_pair(d):
    assert d["success"] and machine(d) and d["source"] == d["head"] == SOURCE
    assert d["dataTree"] == d["reservationStudy"]["tree"] and not d["edits"] and d["args"]["world"] == "empty"
    assert [b["index"] for b in d["boots"]] == [0, 1, 2]
    parent, base, owner = d["boots"]
    assert len({b["observer"]["boot"] for b in d["boots"]}) == 3
    assert parent["pair"] == base["unchanged"] == owner["unchanged"]
    assert parent["pair"]["sequence"] == 1 and parent["pair"]["files"] == 21
    admission, before, after = map(verify, d["boots"])
    for kind in ("state", "skills"):
        saved = [v[2:3]+v[4:] for v in admission if v[1] == kind and v[3] == "end"]
        for arm in (before, after):
            assert saved == [v[2:3]+v[4:] for v in arm if v[1] == kind and v[3] == "opening"]
    assets = [v[2:] for v in admission if v[1] == "asset"][-17:]
    for arm in (before, after):
        assert [v[2:] for v in arm if v[1] == "asset"] == assets*8
        assert all(v[12] == "True" and set(v[25:]) == {"0"} for v in arm if v[1] == "state")
        assert Counter(v[3] for v in arm if v[1] == "lease") == dict(claim=5, release=1, renew=101, expire=3)
        assert Counter(v[2] for v in arm if v[1] == "walk") == {"2": 4, "3": 7, "4": 26, "5": 53}
        assert all(v[9] == v[20] == v[25] == "True" and v[14:17] == v[22:25]
                   for v in arm if v[1] == "walk")
        assert Counter(v[3] for v in arm if v[1] == "leg") == dict(start=4, arrived=4, retry=1)
    def path(log):
        return [v[1:] for v in log if v[1] in ("act", "lease", "leg", "walk", "route")]
    assert path(before) == path(after)
    def states(log):
        return [v[2:] for v in log if v[1] == "state"]
    assert states(before)[-4:] == states(after)[-4:]
    assert sum(x != y for x, y in zip(states(before), states(after), strict=True)) == 4
    p, q = map(inspect, (base, owner))
    print("Loop p95 change %", round((q/p-1)*100, 4), "pending last expiry, no observed growth case")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Require assertions")
    payload = Path(sys.argv[1]).read_bytes()
    if str(sys.argv[1]).endswith(".gz"):
        payload = gzip.decompress(payload)
    assert sha256(payload).hexdigest() == RAW
    verify_pair(json.loads(payload))
