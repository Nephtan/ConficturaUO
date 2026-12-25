"""Compare the sampled Timer.Slice input with the observed remainder and next queue."""
from collections import Counter
import sys
from check_scale import read
from check_town import times


def check(data):
    assert data["args"]["drain"]
    good = data["success"]
    print(data["args"]["label"], "status", data.get("stop", "ran" if good else "interrupted"))
    for boot in data["boots"]:
        results = []
        types = Counter()
        index = 0
        for row in boot.get("drain", []):
            seq, kind, *fields = row.split("\t")
            if kind == "pulse":
                index += 1
                remain, after, again, spent, hz = map(int, fields)
                assert 0 <= again <= min(remain, after) and hz > 0
                results.append((remain, after, again, 1000*spent/hz, Counter()))
            else:
                assert kind == "type" and len(fields) == 2
                name, n = fields
                assert name not in results[-1][4] and int(n) > 0
                results[-1][4][name] = int(n)
                types[name] += int(n)
            assert int(seq) == index
        samples = boot.get("rows", [])
        pulses = [x for x in samples if x["kind"] == "pulse"]
        counts = [x["queue"] for x in samples]
        rising = [i for i in range(4, len(counts))
                  if all(a < b for a, b in zip(counts[i-4:i], counts[i-3:i+1]))]
        print(boot["index"], "slice input", counts[:10], "peak", max(counts, default=None), "rising", rising,
              "completed loops", sum(x["loops"] for x in samples),
              "carried", sum(x["carry"] for x in samples), "compared", len(results), "of", len(pulses))
        if boot.get("badDrain") or not pulses or len(results) != len(pulses) or rising:
            good = False
        for pulse, result in zip(pulses, results):
            remain, after, again, elapsed, names = result
            assert remain < pulse["queue"] and sum(names.values()) == remain
            if again or pulse["carry"] or pulse["queue"] > pulse["breakCount"]:
                good = False
            if len(pulses) <= 12 or again:
                print(pulse["ms"], "remaining at pulse", remain, "after slice", after,
                      "same references", again, "ms to Core.Slice", round(elapsed, 3))
        print("types in pending tail", types.most_common(10), "post-pulse ms", times([r[3] for r in results]))
    return good


if __name__ == "__main__":
    sys.exit(0 if all([check(read(p)) for p in sys.argv[1:]]) else 1)
