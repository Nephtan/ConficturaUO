"""Reconstruct timer attribution, custody and native backup equality without lab.py."""
from copy import deepcopy
from hashlib import sha256
import re
import sys
from check_scale import read, health
from settings import document, pins


def verify(data):
    a = data["args"]
    assert a["probe"] == "Cadence" and a["world"] == "empty" and data["success"]
    assert a["cold"] and a["seconds"] == 675 and a["periods"] == 2 and a["arch"] == "x86"
    assert "timerSite" in data["probes"] and not a["overlay"] and not a["people"]
    first, active, cold = data["boots"]
    assert [b["save"] for b in data["boots"]] == [True, True, False]
    assert "pauseMs" not in active and "drainMs" not in active and "pair" not in cold
    assert 0 < first["pauseMs"] <= first["drainMs"]
    assert first["pair"]["sequence"] == 1 and active["pair"]["sequence"] == 2
    assert first["pair"]["files"] == active["pair"]["files"] == 21
    assert first["pair"]["manifest"] != active["pair"]["manifest"]
    rotation = active["rotation"]
    assert rotation["previous"] == first["pair"] and rotation["xml"] == pins[document]
    if "color_audit" in a:
        assert rotation["colorMarker"] == data["colorInput"] == sha256(b"").hexdigest()
    manifest = rotation["manifestRows"]
    assert len(manifest) == 21 and manifest[-1].endswith("  profiles.xml")
    # ResidentStore.Text encodes AppendLine on Windows without a BOM.
    raw = ("\r\n".join(manifest) + "\r\n").encode()
    assert sha256(raw).hexdigest() == first["pair"]["manifest"].lower()
    native = rotation["native"]
    assert len(native) == 20
    assert sorted(manifest[:-1]) == sorted(h.upper()+"  Saves/"+path for path, h in native.items())
    assert all(re.fullmatch("[a-f0-9]{64}", h) for h in native.values())

    observed = (["started", "end", "saved"], ["started", "placed", "timer", "published", "unsaved", "end"],
                ["started", "end"])
    fingerprint = None
    for i, b in enumerate(data["boots"]):
        rows = b["rows"]
        # Main.Kill(false) runs HandleClosed and terminates its own Windows process.
        # lab.py also requires the shutdown event marker and rejects an external kill.
        assert b["index"] == i and b["audited"] > 0 and not b.get("forced") and b["exit"] == 0xffffffff
        assert not any(x["accounts"] or x["clients"] or x["carry"] or x["healthy"] != "True" or
                       x["residents"] != 1 or x["bodies"] != 1 for x in rows)
        assert rows[0]["kind"] == "started" and rows[-1]["kind"] == ("saved" if i == 0 else "end")
        end = rows[-2] if i == 0 else rows[-1]
        assert end["kind"] == "end"
        assert all(0 <= r["ms"]-l["ms"] <= 20000 for l, r in zip(rows, rows[1:]))
        assert len(b["strategies"]) == int(i < 2)
        counts = [r["saves"] for r in rows]
        assert counts == sorted(counts) and counts[0] == 0 and counts[-1] == int(i < 2)
        assert i != 0 or counts[-2] == 0
        trace = [x.split("\t") for x in b["cadence"]]
        assert [x[0] for x in trace] == observed[i]
        prev = 0
        for line in trace:
            kind = line[0]
            if kind == "timer":
                assert len(line) == 14 and line[1] == "1" and line[8] == "True"
                freq, tick, backup, start, returned, seen = map(int, line[2:8])
                assert freq == int(b["runtime"][-1]) > 0 and prev < tick < backup <= start < returned <= seen
                assert 590 <= tick/freq <= 675 and 0 <= end["ms"]/1000-seen/freq <= 25
                assert int(line[9]) >= 1 and line[10:13] == ["0", "2", "1"]
                if "color_audit" in a:
                    assert int(line[9]) >= 2
                writer = int(line[13])/1000
                assert 0 < writer <= (seen-start)*1000/freq
                prev = seen
                last, nxt = next((l, r) for l, r in zip(rows, rows[1:]) if l["saves"] < r["saves"])
                assert last["ms"] <= tick*1000/freq + 1 and nxt["ms"] + 1 >= returned*1000/freq
                continue
            assert len(line) == 16 and line[-2:] == ["True", "False"] and int(line[1]) >= prev
            prev = int(line[1])
            keys = line[2:7] + line[9:14]
            assert keys[-2] == "1" and keys[4] == "50" and len(set(keys[:4])) == 4
            if fingerprint is None:
                fingerprint = keys
            assert fingerprint == keys
            in_bank = i == 2 or kind in ("placed", "published")
            assert line[7:9] == (["0", "1"] if in_bank else ["1", "0"])
    return dict(tickSeconds=tick/freq, throughBackupMs=(backup-tick)*1000/freq,
                nativeReturnMs=(returned-start)*1000/freq, throughReturnMs=(returned-tick)*1000/freq,
                throughIdleObservedMs=(seen-tick)*1000/freq, writerMs=writer)


def challenge(data):
    tests = []
    for i, where, target in [(0, 2, 5), (1, 0, 3), (1, 1, 8), (1, 2, 1), (1, 2, 3), (1, 2, 5),
                             (1, 2, 8), (1, 2, 11), (1, 3, 6), (1, 4, 7), (1, 5, 14),
                             (2, 0, 4), (2, 1, 2), (2, 0, 8)]:
        def change(d, i=i, where=where, target=target):
            lines = d["boots"][i]["cadence"]
            fields = lines[where].split("\t")
            fields[target] = "0" if fields[target] != "0" else "1"
            lines[where] = "\t".join(fields)
        tests.append(change)
    tests.extend([lambda a: a["boots"][1]["rotation"]["native"].popitem(),
                  lambda a: a["boots"][1]["rotation"]["manifestRows"].reverse(),
                  lambda a: a["boots"][1]["rotation"]["previous"].update(sequence=2),
                  lambda a: a["boots"][1]["cadence"].pop(4),
                  lambda a: a["boots"][1]["rows"][0].update(saves=1),
                  lambda a: a["boots"][1].update(pauseMs=5),
                  lambda a: a["boots"][2]["rows"][-1].update(saves=1)])
    for i, test in enumerate(tests):
        damaged = deepcopy(data)
        test(damaged)
        try:
            verify(damaged)
        except AssertionError:
            continue
        raise AssertionError("Uncaught change "+str(i))
    print("Rejected", len(tests), "damaged receipts")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        source = read(path)
        print(source["args"]["label"], verify(source))
        health(source["boots"][1])
        challenge(source)
