"""Rebuild the sterile interlock evidence from the archived native and reader traces."""
from hashlib import sha256
import json
import sys

from check_machine import check as machine
from check_passive import rebuild
from check_scale import read
from check_town import times
from reservation_handoff import Decision, Pending, PULSE, binding


def controls():
    """Transform in memory and reject CLI variants at the parser. No stage or process."""
    from pathlib import Path
    from types import SimpleNamespace
    from unittest.mock import patch
    import lab
    import native_reservation as fixture
    from check_modes import Ready
    from reservation_fixture import TREE

    def accepts(argv):
        with patch.object(sys, "argv", ["lab", *argv]), patch.object(lab, "preflight", side_effect=Ready), \
                patch.object(lab, "git", side_effect=lambda *a: TREE if a == ("rev-parse", "HEAD:Data") else ""):
            try:
                lab.main()
            except Ready:
                return True
            except RuntimeError:
                return False
        raise AssertionError("Missing preflight")

    command = fixture.COMMAND
    assert accepts(command)
    for forbidden in (command[:-1]+["31"], ["other", *command[1:]], command+["--world", "frozen"],
                      command+["--slots"], command+["--twice"], command+["--profile"],
                      command+["--people", "4"], command+["--cpu", "dual"], command+["--cycle"]):
        assert not accepts(forbidden)
    root = lab.root
    copies = {}
    meta = dict(probes={})
    def write(p, data):
        copies[p] = data

    def digest(p):
        return sha256(copies[p]).hexdigest() if p in copies else lab.sha(p)

    def install(meta, name):
        path = root/lab.SCRIPT/("LW"+name+".cs")
        write(path, (lab.here/(name+".cs.txt")).read_bytes())
        meta["probes"][name] = digest(path)

    virtual = SimpleNamespace(root=root, stage=root, here=lab.here, SCRIPT=lab.SCRIPT, sha=digest,
                              safe=lambda p: p, atomic=write, install=install)
    install(meta, "Session")
    install(meta, "Town")
    read_file = Path.read_text
    with patch.object(Path, "read_text", lambda p, *a: copies[p].decode("utf-8-sig").replace("\r\n", "\n")
                      if p in copies else read_file(p, *a)):
        fixture.core(virtual, meta)
        fixture.install(virtual, meta, {})
    assert len(copies) == 8 and all(v.count(b"{") == v.count(b"}") for v in copies.values())
    session = copies[root/lab.SCRIPT/"LWSession.cs"].decode()
    write = session[session.index("private static void Write("):session.index("internal static void End()")]
    assert session.count("World.Save(") == session.count("NativeReservation.EnterWrite()") == 1
    assert write.index("NativeReservation.Hold(") < write.index("NativeReservation.EnterWrite()") < \
        write.index("Refuse();") < write.index("return;") < write.index("World.Save(") < \
        write.index("World.WaitForWriteCompletion()")
    assert 'kind == "started" || kind == "pulse"' in session
    assert session.index('Write("save")') < session.index('Report("saved")')
    assert 'if (NativeReservation.Active' in session and session.count("Core.Kill(false)") == 2
    pending_controls()
    print("One command, nine refusals, staged hashes", {p.name: digest(p) for p in copies})
    return {p.name: digest(p) for p in copies}


def custody(event, kind):
    block = [r.split("\t") for r in event["town"]]
    start, = [i for i, r in enumerate(block) if r[1:3] == ["stamp", kind]]
    end = next(i for i in range(start+1, len(block)) if block[i][1] in ("stamp", "queues"))
    rows = block[start+1:end]
    # Identity, role, location, health, cash, inventory, rights/loss totals and skills.
    people = sorted((r[2], *r[4:7], *r[8:22], *r[25:]) for r in rows if r[1] == "state")
    skills = sorted((r[2], *r[4:9]) for r in rows if r[1] == "skills")
    held = sorted(r[2:] for r in rows if r[1] == "asset")
    assert len(people) == len(skills) == 4 and len({r[2] for r in held}) == len(held) > 0
    assert all(r[0] in {p[0] for p in people} for r in held)
    return people, skills, held


def channels(event):
    data = [v.splitlines(keepends=True) for v in rebuild(event).values()]
    counts, queues, town, slices = data
    yield (counts[0], b"", b"", b"")
    at = stop = 0
    for i, row in enumerate(queues, 1):
        finish = next(n+1 for n in range(at, len(town)) if b"\tflush\t" in town[n])
        last = stop + int(town[finish-1].split(b"\t")[4])
        yield (counts[i], row, b"".join(town[at:finish]), b"".join(slices[stop:last]))
        at, stop = finish, last
    assert stop == len(slices) and at == len(town)


def replay(reader, j, parts, evidence):
    """Match one recorded publication to the original reader state and exact reply."""
    from native_reservation import valid_verdict
    polls = iter(evidence["polls"])
    reader.status = lambda: next(polls)
    result = reader.poll(parts)
    assert result == evidence["outcome"] and valid_verdict(j, result)
    assert next(polls, None) is None and len(evidence["polls"]) == 2 and not reader.alarms
    assert evidence["boot"] == reader.token and evidence["ordinal"] == j and not evidence["failed"]
    digest = binding(reader.token, j, parts)
    assert digest == evidence["digest"] and reader.reply == tuple(evidence["reply"])
    if j != 7:
        assert tuple(evidence["sent"]) == reader.reply
    return result, digest


def at_shutdown(event, calls):
    # FIFO issues may still be in the queue or waiting to enter its lock at the terminal cut.
    # The last callback has already begun. A scan is not a dispatch.
    records = [r.split("\t") for r in event["timerCut"]]
    first, *rest, last = records
    assert first[0] == "cut" and last[0] == "cpu" and len(last) == 2
    now, tick, eligible, entered, queued, errors, changes = map(int, first[1:])
    assert entered == len(calls) and queued == calls[-1][6] and errors == 0
    assert entered+queued <= eligible <= min(entered+queued+1, 1024)
    assert now >= calls[-1][7] and tick >= calls[-1][8]
    assert int(last[1]) >= event["rows"][-1]["processorTicks"]
    remaining, due = rest[:eligible-entered], rest[eligible-entered:]
    assert len(remaining) == eligible-entered
    censored = []
    for i, r in enumerate(remaining, entered+1):
        order, when, checked, attempted, inside = map(int, r[1:])
        assert i == order and 0 < when < checked <= now and 0 < attempted <= tick
        if i <= entered+queued:
            assert r[0] == "queued" and attempted <= inside <= calls[-1][8]
        else:
            assert r[0] == "waiting" and inside == 0
        censored.append((r[0], (now-when)/10000))
    for r in due:
        priority, when, next_scan, running = map(int, r[1:])
        assert r[0] == "due" and 0 <= priority <= 7 and 0 < when < now
        assert next_scan >= 0 and running in (0, 1)
    return censored, [(int(r[1]), (now-int(r[2]))/10000, int(r[4])) for r in due], changes


def pending_controls():
    # Local clock ticks are 100 ns. Stopwatch readings are for ordering here.
    calls = [[1, 20000, 40000, 4, 5, 2, 0, 60000, 9, 0]]
    event = dict(timerCut=["cut\t100000\t15\t1\t1\t0\t0\t0", "cpu\t30"], rows=[dict(processorTicks=20)])
    assert at_shutdown(event, calls) == ([], [], 0)
    calls[0][6] = 1
    event["timerCut"] = ["cut\t100000\t15\t3\t1\t1\t0\t0",
                         "queued\t2\t30000\t40000\t6\t7", "waiting\t3\t50000\t80000\t11\t0",
                         "due\t2\t90000\t110000\t1", "cpu\t30"]
    assert at_shutdown(event, calls) == ([("queued", 7.0), ("waiting", 5.0)], [(2, 1.0, 1)], 0)
    del event["timerCut"][2]
    try:
        at_shutdown(event, calls)
    except (AssertionError, ValueError):
        return
    raise AssertionError("Omitted eligible timer")


def held(event):
    rejected = event["index"] == 1
    key = event["observer"]["boot"]
    holds = [r.split("\t") for r in event["native"]]
    tail = holds.pop()
    assert len(holds) == len(event["decisions"]) == 8 and len(event["queues"]) == 7
    assert event["requestedSave"] and event["save"] != rejected and event["observer"]["active"]
    assert not event.get("forced") and event["audited"] and not event["observer"]["stopped"]
    assert event["environment"][3:] == ["1", "0", "0", "True"]
    reader = Decision(key, lambda: None, 0, lambda: 0)
    hz = int(event["runtime"][-1])
    dispatch = [list(map(int, r.split("\t"))) for r in event["dispatch"]]
    assert 0 < len(dispatch) < 1024
    for pos, (no, due, checked, attempted, queued, depth, left, entered, start, back) in enumerate(dispatch, 1):
        assert no == pos and 0 < due < checked <= entered and 0 < attempted <= queued <= start
        assert depth > left >= 0 and (start <= back if pos < len(dispatch) else back == 0)
        if pos > 1:
            assert dispatch[pos-2][-1] <= start
    for j, (parts, evidence, h) in enumerate(zip(channels(event), event["decisions"], holds, strict=True)):
        end = j == 7
        assert len(h) == 15 and h[0] == "hold" and h[1] == str(j) and h[13:] == ["0", tail[-1]]
        index, loops, at, expires, start, before, callback, after, ms, utc = map(int, h[2:12])
        sample = event["rows"][j]
        assert loops == sum(r["loops"] for r in event["rows"][:j+1]) and at == sample["ms"]
        assert 0 < start <= before < after and bool(callback) != (end and rejected)
        if j:
            timer = dispatch[index-1]
            assert 0 < index <= len(dispatch) and timer[5] >= 0
            assert index == sum(r["incoming"] for r in event["rows"][:j+1]) + timer[5]-timer[6]
            assert timer[5] == sample["queue"] and timer[8] <= start
            assert index == len(dispatch) if end else after <= timer[9] <= dispatch[index][8]
        else:
            assert index == 0
        result, digest = replay(reader, j, parts, evidence)
        assert expires == reader.reply[4] and evidence["elapsedNs"] > 0
        response = tuple(evidence["sent"])
        permit = Pending(key, j, digest, at, evidence["polls"][0][3], expires, end)
        if end and rejected:
            assert response == (key, j, digest, "CLEAR", expires)
            assert h[12] == "mismatch" and not any((callback, ms, utc))
            assert permit.take(response, lambda: (at, reader.utc)) == "STOP"
        else:
            assert before < callback <= after and reader.last_check <= ms < at+PULSE and reader.utc <= utc
            assert response == reader.reply and h[12] == permit.take(response, lambda: (ms, utc)) == result
    assert reader.closed and tail[:5] == ["close", "8", str(index), str(loops), str(int(not rejected))]
    assert tail[8:10] == [str(rejected), str(not rejected)]
    at_shutdown(event, dispatch)
    assert int(event["timerCut"][0].split("\t")[2]) >= after
    enter, write_ms, write_utc = map(int, tail[5:8])
    if rejected:
        assert not any((enter, write_ms, write_utc)) and len(event["rows"]) == 8
        assert not event["cuts"] and not event["strategies"] and "pair" not in event
    else:
        assert enter >= after and ms <= write_ms < at+PULSE and utc <= write_utc
        assert not expires or write_utc < expires
        assert len(event["rows"]) == 9 and event["rows"][-1]["kind"] == "saved"
        assert event["rows"][-1]["saves"] == 1 and len(event["strategies"]) == 1
        assert event["cuts"].count(["start"]) == event["cuts"].count(["complete"]) == 1
        assert event["pair"]["sequence"] == event["publication"]["sequence"] == 2
    return holds, dispatch, hz


def stats(event):
    holds, calls, hz = held(event)
    def ms(diff):
        return 1000*diff/hz
    def tick(diff):
        return diff/10000
    def cost(h, start):
        return ms(int(h[8] if h[8] != "0" else h[9])-int(h[start]))
    launches = [calls[int(h[2])-1] for h in holds[1:]]
    following = [calls[row[0]] for row in launches[:-1]]
    print("Child", event["index"], "terminal", holds[-1][12], "dispatches", len(calls))
    print("Opening, pulses, final through callback or refusal ms", round(cost(holds[0], 7), 4),
          times(cost(h, 7) for h in holds[1:7]), round(cost(holds[-1], 7), 4))
    print("With census and disk", times(cost(h, 6) for h in holds[1:]))
    print("Pulse callbacks ms", times(ms(r[9]-r[8]) for r in launches[:-1]))
    print("Dispatch delay ms all / reporting / next", *(times(tick(r[7]-r[1]) for r in group)
          for group in (calls, launches, following)))
    print("Queue lock entry ms", times(ms(r[4]-r[3]) for r in calls),
          "next dispatch gap after return ms", times(ms(b[8]-a[9]) for a, b in zip(launches, following)))
    print("Loops", times(ms(v) for v in event["ticks"]), "peak slice", max(r[5] for r in calls),
          "reserved", [r[3] for r in event["queues"]])
    print("Process / game ms from open sample to pre-terminal exchange",
          [tick(event["rows"][7][k]-event["rows"][0][k]) for k in ("processorTicks", "gameTicks")])
    print("Process ms through shutdown census",
          tick(int(event["timerCut"][-1].split("\t")[1])-event["rows"][0]["processorTicks"]))
    print("Unstarted eligible lower bounds ms, unselected due by priority/age/running, change count",
          at_shutdown(event, calls))


def verify(data):
    from native_reservation import PINS
    from native_reservation import COMMAND, SOURCE
    assert data["args"]["label"] == COMMAND[0] and data["source"] == SOURCE
    assert data["args"]["world"] == "empty" and machine(data)
    check = data["nativeGate"]["compile"]
    assert check["scripts"] == 6766 and check["original"] != check["staged"] and len(check["output"]) == 64
    assert data["nativeGate"]["pins"] == PINS and data["coreInputs"]["Timer.cs"] == PINS["Timer.cs"]
    image = data["nativeGate"]["evidence"]
    assert len(image) == 4 and image[0] == image[1] != image[2] == image[3]
    for item in image:
        assert item["digest"] == sha256(json.dumps(item["files"], sort_keys=True).encode()).hexdigest()
    parent, refused, accepted, cold = data["boots"]
    for event in data["boots"]:
        assert event["audited"] and event["forceCompile"] and not event.get("forced")
        assert not event["stalls"] and not event["observer"]["stopped"]
        rebuild(event)
    assert parent["pair"] == accepted["previous"] and not cold["save"] and not cold["strategies"]
    assert custody(parent, "end") == custody(refused, "opening") == custody(accepted, "opening")
    assert custody(refused, "end") == custody(accepted, "end") == custody(cold, "opening")
    for event in (refused, accepted):
        stats(event)
    print("Generation file counts", [len(i["files"]) for i in image],
          "cold assets", len(custody(cold, "opening")[2]))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    if sys.argv[1:] == ["--controls"]:
        controls()
    else:
        verify(read(sys.argv[1]))
