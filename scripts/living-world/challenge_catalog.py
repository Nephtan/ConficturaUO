"""Counterexamples to the matched cold comparison. Offline, no fixture or actor access."""
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
import sys

import catalog_pair as trial
from check_scale import read


def reject(work):
    try:
        with redirect_stdout(StringIO()):
            work()
    except (AssertionError, ValueError, KeyError):
        return 1
    raise AssertionError("A broken merchant comparison passed")


def mutate(data, idx, row, col, delta=1):
    event = data["boots"][idx]
    records = event["vendors"]
    at = next(k for k, line in enumerate(records) if line.startswith(row+"\t"))
    old = records[at]
    original = event["catalogHash"]
    fields = old.split("\t")
    fields[col] = str(int(fields[col])+delta)
    records[at] = "\t".join(fields)
    event["catalogHash"] = sha256(("\n".join(records)+"\n").encode()).hexdigest()
    count = reject(lambda: trial.check(data))
    records[at], event["catalogHash"] = old, original
    return count


def test(data):
    with redirect_stdout(StringIO()):
        trial.check(data)
    pre, post = next(a["indices"] for a in data["catalogPair"]["arms"] if a["name"] == "v4")
    old, new = next(a["indices"] for a in data["catalogPair"]["arms"] if a["name"] == "v3")
    count = 0
    for idx in (0, pre, post, old):
        count += mutate(data, idx, "bid", 4)
    for kind, col in (("shop", 4), ("retail", 8), ("retail", 9), ("retail", 13)):
        count += mutate(data, post, kind, col)
    for idx, tag in ((post, "refresh"), (pre, "restock"), (new, "sell"), (old, "buy"), (0, "build")):
        events = data["boots"][idx]["catalogEvents"]
        events.insert(1, "\t".join([tag, events[0].split("\t")[1], "0"]))
        count += reject(lambda: trial.check(data))
        events.pop(1)
    for name in ("start", "end", "indices", "name"):
        arm = data["catalogPair"]["arms"][1]
        prior = arm[name]
        arm[name] = {"sequence": 9} if name in ("start", "end") else ([3, 2] if name == "indices" else "other")
        count += reject(lambda: list(trial.views(data)))
        arm[name] = prior
    previous = data["boots"][post]["catalogEvents"]
    data["boots"][post]["catalogEvents"] = previous[1:]
    count += reject(lambda: trial.sample(data["boots"][post], "v4", trial.roles(data)))
    data["boots"][post]["catalogEvents"] = previous
    data["boots"][pre]["save"] = False
    count += reject(lambda: list(trial.views(data)))
    data["boots"][pre]["save"] = True
    with redirect_stdout(StringIO()):
        trial.check(data)
    print(data["args"]["label"], "counterexamples rejected", count)


if __name__ == "__main__":
    assert __debug__
    for filename in sys.argv[1:]:
        test(read(filename))
