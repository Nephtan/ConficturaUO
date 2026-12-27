"""Read-only reconstruction of P14-J. No process launch, stage, or synthetic write."""
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from check_handoff import Four, envelope
from check_town import times
from reservation_exchange import CASES, FILES, FLAGS, frames, plan, stamp, original
from reservation_handoff import Pending, PULSE

LAST = dict(retirement="CLOSED", original="refused", timer="refused", unfinished="refused",
            replay="mismatch", foreign="mismatch", corrupt="mismatch", slice="refused",
            **{"wrong-end": "mismatch"}, transit="expired", silence="timeout")
REJECT = dict(original="Growth of reserved", timer=[8, "Growth of queue"],
              unfinished=[10, "unclosed pressure episode"], slice=[8, "publication content changed"])


def check(data):
    assert __debug__ and data["purpose"] == "synthetic-only" and not data["watchdog"] and data["exit"] == 0
    assert data["flags"] == FLAGS and set(data["files"]) == set(FILES)
    boots = data["boots"]
    assert sha256(plan(boots)).hexdigest() == data["synthetic"]
    sender = iter(data["sender.tsv"])
    frequency, width, version = next(sender).split("\t")
    hz = int(frequency)
    assert hz > 0 and width == "4" and version.startswith("4.")
    assert data["markers"] == [boots["retirement"]]
    stream = iter(data["frames"])
    costs, cold, decode = [], [], []
    count = callbacks = 0
    for name in CASES:
        boot = boots[name]
        trial = list(frames(name, boot))
        assert original([parts for parts, _, _ in trial]) == (
            None if name == "transit" else "Growth of queue" if name == "timer" else "Growth of reserved")
        sent = None
        for j, (parts, deadline, terminal) in enumerate(trial):
            count += 1
            last = j+1 == len(trial)
            raw = next(sender).split("\t")
            a = next(stream)
            assert raw[0] == a["boot"] == boot and int(raw[1]) == a["ordinal"] == j and name == a["case"]
            advanced, saved, start, finish, enter, cross, leave, ms, utc = map(int, raw[3:12])
            assert start <= finish and enter < leave and raw[12] == ("latched" if last else "-")
            assert not j or prior_end <= enter
            prior_end = leave
            elapsed = (leave-enter)*1000/hz
            expected = envelope(boot, j, parts)
            assert a["digest"] == expected and a["size"] == 24+2+len(str(j))+16+sum(map(len, parts))
            # Recompute the minimum independently from all held rows in the current census.
            held = [line.split(b"\t") for line in parts[2].splitlines()]
            assert deadline == min((int(r[9]) for r in held if r[1] == b"spot" and r[3] == b"held"), default=0)
            issued = stamp(parts)
            origin = Four().now()+issued*10000
            old_ms, old_utc = issued, origin
            assert len(a["polls"]) == (0 if last and name == "original" else 1 if last and name in (
                "timer", "unfinished", "slice") else 2)
            for token, n, elapsed_ms, seen, digest in a["polls"]:
                assert (token, n, digest) == (boot, j, expected)
                assert old_ms <= elapsed_ms < issued+PULSE and old_utc <= seen <= origin+finish-start
                old_ms, old_utc = elapsed_ms, seen
            fault = REJECT.get(name) if last else None
            watch = j >= 8 and not terminal and not fault
            result = "STOP" if fault else "CLOSED" if terminal else "OPEN" if j == 0 else "WATCH" if watch else "CLEAR"
            assert a["failed"] == fault and a["verdict"] == result, (name, j, a["failed"], a["verdict"])
            if not fault:
                assert a["watched"] == ([] if not watch else [1, 2, 3, 4] if j < 10 else [1, 3])
                assert a["alarms"] == ([[8, [1]]] if j >= 8 else [])
                assert deadline == 0 or old_utc < deadline
            reply = [boot, j, expected, result, deadline] if not fault else None
            assert a["reply"] == reply
            prior = sent
            sent = a["sent"]
            if last and name == "replay":
                assert sent == prior
            elif last and name == "silence":
                assert sent is None
            elif fault:
                assert sent == "STOP"
            else:
                actual = reply.copy()
                if last and name in ("foreign", "corrupt", "wrong-end"):
                    change = dict(foreign=(0, "0"*24), corrupt=(2, "0"*64))
                    column, value = change.get(name, (3, "CLEAR"))
                    actual[column] = value
                assert sent == "\t".join(map(str, actual))
            assert raw[2] == (LAST[name] if last else result), (name, j, raw[2])
            accept = not last or name == "retirement"
            assert advanced == j+int(accept and not terminal) and saved == int(accept and terminal)
            assert bool(cross) == accept
            if ms:
                assert old_ms <= ms <= issued+elapsed+1 and old_utc <= utc <= origin+finish-start
            else:
                assert not accept and utc == 0
            candidate = Pending(boot, j, expected, issued, origin, deadline, terminal)
            wire = None
            if sent and sent != "STOP":
                b, n, d, label, expiry = sent.split("\t")
                wire = b, int(n), d, label, int(expiry)
            assert candidate.take(wire, lambda: (ms, utc)) == (result if accept else "STOP")
            if accept:
                assert enter < cross <= leave
                callbacks += 1
                delay = (cross-enter)*1000/hz
                (cold if j == 0 else costs).append(delay)
                decode.append(a["decisionNs"]/1e6)
            elif last and name == "transit":
                assert old_utc < deadline <= utc and issued < ms < issued+PULSE
                print("Expiry ticks left at reader / producer", deadline-old_utc, deadline-utc)
            elif last and name == "silence":
                # The deadline is a ceiling for granting a callback, never a minimum wait.
                assert 0 < elapsed < 2*PULSE and not cross
                print("Silent reply stop ms", round(elapsed, 3))
    assert next(stream, None) is next(sender, None) is None
    assert count == 108 and callbacks == 98
    print("Frames / accepted / save markers", count, callbacks, len(data["markers"]))
    print("Producer to callback ms, first", round(cold[0], 3), "all opens", times(cold))
    print("Non-opening accepted holds ms", times(costs), "accepted consumer only ms", times(decode))
    print("Last producer result by case", LAST)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    file = Path(sys.argv[1])
    encoded = file.read_bytes()
    raw = gzip.decompress(encoded) if file.suffix == ".gz" else encoded
    print("Raw SHA-256", sha256(raw).hexdigest())
    check(json.loads(raw))
