"""Read-only lw298 prefix and explicitly synthetic counterexamples. No stage, pipes or shard."""
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
import gzip
import json
import struct

import lab
from check_handoff import Four, ROOT, TOKEN, encoded, publications
from check_native_gate import channels, replay
from check_publications import report
from native_reservation import NativeReader, valid_verdict
from reservation_handoff import Decision, Pending

RAW = "5eff2fe0bbca17d309554b7ac17678fb2e4acaf0dd1cc01b828cdd567b3f0b32"


class Memory:
    """Supply only the byte prefixes published so far, separately from the message stream."""
    names = ("counts.tsv", "queues.tsv", "people.tsv", "slices.tsv")

    def __init__(self, reader, frames):
        self.reader, self.frames = reader, frames
        self.trace = {}

    def __truediv__(self, name):
        if name in self.names:
            raw = b"".join(f[self.names.index(name)] for f in self.frames[:len(self.reader.frames)])
        else:
            raw = self.trace.get(name, b"")
        return SimpleNamespace(exists=lambda: bool(raw), is_file=lambda: bool(raw),
                               open=lambda mode: BytesIO(raw), read_text=lambda encoding: raw.decode(encoding))


def exercise(data, frames, key=TOKEN, archived=()):
    # Replay the real reader. The producer here only supplies input bytes and two poll responses.
    payload = bytearray()
    for i, parts in enumerate(frames):
        body = f"{key}\t{i}\n".encode() + b"".join(struct.pack("<I", len(b))+b for b in parts)
        digest = sha256(body).hexdigest()
        payload += f"{key}\t{i}\t{digest}\t{len(body)}\n".encode()+body
        if i < len(archived):
            assert digest == archived[i]["digest"] and len(body) == archived[i]["size"]
            polls = archived[i]["polls"]
        else:
            when = int(parts[0].split(b"\t")[1])
            utc = int(parts[2].split(b"\tstamp\t")[-1].splitlines()[0].split(b"\t")[1]) if i else Four().now()
            polls = [(key, i, when, utc+10000, digest)]*2
        for row in polls:
            payload += ("\t".join(map(str, row))+"\n").encode()
    with patch("reservation_fixture.secrets.token_hex", return_value=key):
        reader = NativeReader(dict(index=1), {}, True)
    reader.reader, reader.writer = BytesIO(payload), BytesIO()
    folder = Memory(reader, frames)
    with patch.object(lab, "native_control", False, create=True):
        reader.consume(lab, folder, data)
        if reader.error:
            expected = reader.audit["firstRefusal"][:]
            try:
                reader.sample(lab, folder, data, True)
            except Exception as error:
                assert error is reader.error and reader.audit["firstRefusal"] == expected
            else:
                raise AssertionError("Lost reader refusal")
    return reader, folder


def renewal(second):
    # Construct one later census. Others relinquish their claims. Actor 5 renews without moving.
    events = [line.split("\t") for line in second[2].decode("utf-8-sig").splitlines()]
    held, = [v for v in events if v[1:4] == ["spot", "5", "held"]]
    stamp = int(held[10])+50000000
    key = events[-1][-2]
    rows = [[6000, "lease", who, "release", 5-who] for who in (2, 3, 4)]
    hold = [*held[4:9], stamp+150000000-10000, stamp, *held[11:]]
    rows += [[9999, "lease", 5, "renew", 1], [9999, "spot", 5, "renew", *hold[:6], stamp-10000, *hold[7:]],
             [10000, "stamp", "pulse", stamp]]
    rows += [[10000, *v[1:]] for v in events if v[1] == "state" and v[3] == "pulse"]
    rows += [[10000, "spot", 5, "held", *hold], [10000, "owner", 5, "lw-3", held[4], True],
             [10000, "queues", 4, 0, 1, 4, False, 0, True, False]]
    rows.append([10000, "flush", 0, 10000000, 1, False, len(rows), key, 2])
    return (report(2, key, True)+"\r\n").encode(), encoded([[10000, 4, 0, 1, key, 2]]), encoded(rows), b"100\r\n"


def prefix(data):
    original = data["boots"][1]
    history = original["decisions"]
    key = original["observer"]["boot"]
    assert not data["success"] and len(history) == 2 and "sent" not in history[1]
    frames = list(channels(original))
    later = renewal(frames[1])
    reader, folder = exercise(data, [*frames, later], key, history)
    opening, first, stopped = reader.frames
    assert opening["sent"] == tuple(history[0]["sent"]) and first["sent"] == tuple(history[1]["reply"])
    assert first["sent"][3] == "WATCH" and reader.writer.getvalue().splitlines()[5] == \
        "\t".join(map(str, first["sent"])).encode()
    # Model receipt at the second clock read, then challenge it at both hard boundaries.
    _, _, ms, utc, digest = history[1]["polls"][-1]
    at = original["rows"][1]["ms"]
    expiry = min(int(x.split("\t")[9]) for x in original["town"] if "\theld\t" in x)
    for now, expected in (((ms, utc), "WATCH"), ((ms, expiry), "STOP"), ((at+5000, expiry-1), "STOP")):
        issue = Pending(key, 1, digest, at, utc, expiry, False)
        assert issue.take(first["sent"], lambda: now) == expected
        assert issue.take(first["sent"], lambda: (ms, utc)) == "STOP"
    assert stopped["outcome"] == "STOP" and stopped["failed"] == (2, "no verified traversal") and "sent" not in stopped
    assert reader.writer.getvalue().endswith(b"STOP\n")
    assert reader.audit["firstRefusal"] == [2, "Native decision refused"]
    assert reader.audit["finalFailure"] == "Missing or out of order process report"

    gate = Decision(key, None, 0, lambda: 0)
    for i, parts in enumerate(frames):
        replay(gate, i, parts, reader.frames[i])
    watch = gate.stream.watch
    leg = watch.live[5]
    assert watch.fresh == {5} and not watch.watched and not gate.alarms and not leg.edges and leg.opened == 5245
    gate.status = lambda: stopped["polls"][0]
    assert gate.poll(later) == "STOP" and gate.failed == stopped["failed"]
    assert watch.live[5] is leg and watch.stop == (1, 5, "no verified traversal") and len(leg.samples) == 2
    assert leg.counts["renew"] == 2 and not leg.edges and gate.poll(later) == "STOP" and gate.reply is None
    altered = Decision(key, None, 0, lambda: 0)
    replay(altered, 0, frames[0], opening)
    try:
        replay(altered, 1, frames[1], dict(first, sent=(*first["sent"][:3], "CLEAR", first["sent"][4])))
    except AssertionError:
        assert altered.reply == first["sent"]
    else:
        raise AssertionError("WATCH silently downgraded")
    # A label in a collected line is evidence only. Never fabricate a release timestamp or a save.
    for tag in (first["sent"][3], "age", "latched", "unknown"):
        row = original["native"][1].split("\t")
        assert row[12] == "refused"
        row[12] = tag
        folder.trace["native.tsv"] = ("\t".join(row)+"\n").encode()
        try:
            reader.collect(folder)
        except RuntimeError as error:
            assert tag == "unknown" and str(error) == "Unexpected dispatch evidence"
        else:
            assert tag != "unknown" and reader.event["native"] == ["\t".join(row)]
    print("lw298 opening and pulse reconstructed. Original WATCH unsent. Reader replay WATCH sent, fresh 5.",
          "Synthetic renewal at 4 to 1 refused on the same segment. Both errors retained. Vocabulary passed.")


def boundaries(data):
    verdicts = ("OPEN", "CLEAR", "WATCH", "CLOSED", "age", "latched", "refused", "STOP")
    for j in range(8):
        for result in verdicts:
            args = (TOKEN, j, "b"*64)
            p = Pending(*args, 0, 1, 0, j == 7)
            release = p.take((*args, result, 0), lambda: (1, 2))
            assert valid_verdict(j, result) == (release != "STOP")
            if j == 7:
                assert (release != "STOP") == (result == "CLOSED")
    # An unresolved fresh acquisition at the actual final ordinal must not yield CLOSED.
    t = Four()
    for _ in range(6):
        t.poll()
    t.claim(4)
    t.poll(end=True)
    trial, _ = exercise(data, list(publications(t)))
    assert trial.frames[7]["failed"] == (7, "unclosed pressure episode") and "sent" not in trial.frames[7]
    assert trial.writer.getvalue().endswith(b"STOP\n")
    # Genuine release following WATCH yields CLOSED. The first-child fault is still injected only there.
    u = Four()
    for _ in range(5):
        u.poll()
    u.claim(4)
    u.poll()
    u.close(4)
    u.poll(end=True)
    clean, _ = exercise(data, list(publications(u)))
    assert clean.error is None and clean.frames[6]["sent"][3] == "WATCH"
    end = clean.frames[7]
    assert end["outcome"] == "CLOSED" and end["sent"][3] == "CLEAR"
    assert Pending(TOKEN, 7, end["digest"], 35010, 1, 0, True).take(end["sent"], lambda: (35011, 2)) == "STOP"
    print("64 phase checks. Synthetic final unresolved STOP. Released WATCH closed. Invalid terminal STOP.")


def pressure(data):
    # A complete alarm must stop in lab.pressure before any clock queries or reader decision.
    for name in ("queue", "reserved"):
        t = Four()
        t.poll()
        for i in range(1, 5):
            t.claim(i)
            for actor in t.goals:
                t.step(actor)
            t.poll()
        frames = list(publications(t))
        if name == "queue":
            for i, parts in enumerate(frames):
                row = parts[0].decode().strip().split("\t")
                row[lab.fields.index(name)] = str(i)
                frames[i] = (encoded([row]), *parts[1:])
        trial, _ = exercise(data, frames)
        assert trial.audit["firstRefusal"] == [4 if name == "queue" else 5, "Growth of "+name]
        assert not trial.frames[-1]["polls"] and "outcome" not in trial.frames[-1]
        assert trial.writer.getvalue().endswith(b"STOP\n")
    print("Both original pressure controls blocked before Decision.poll.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    body = gzip.decompress((ROOT/"lw298.json.gz").read_bytes())
    assert sha256(body).hexdigest() == RAW
    record = json.loads(body)
    prefix(record)
    boundaries(record)
    pressure(record)
