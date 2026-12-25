"""Join each native migration check to the enclosing Core.Slice interval, before any save."""
from bisect import bisect_left
from copy import deepcopy
from itertools import accumulate
import sys
from check_scale import read, times
from check_settings import marker


def inspect(data):
    args = data["args"]
    mode = args["color_audit"]
    assert mode in ("tracked", "omitted") and marker(data) == (mode == "tracked")
    assert args["layout"] == "distributed" and args["people"] == 0 and args["claim_audit"]
    assert args["world"] == "frozen" and args["cold"] and args["probe"] == "Scale"
    assert args["slots"] and args["cpu"] == "dual" and args["arch"] == "x86"
    assert not data["edits"] and data["success"] and data["input"]["originalAccounts"] == 0
    assert {"ColorAudit", "colorChanges", "colorDriver", "colorTimer"} <= data["probes"].keys()
    assert [b["save"] for b in data["boots"]] == [True, False]
    reports = []
    for i, b in enumerate(data["boots"]):
        assert b["index"] == i and not b.get("forced") and b["audited"] > 0
        assert "colorAudit" in b
        start, elapsed, freq, flag, selected, assignments = b["colorAudit"].split("\t")
        start, elapsed, freq, selected, assignments = map(int, (start, elapsed, freq, selected, assignments))
        assert freq == int(b["runtime"][-1]) == int(b["scale"][0].split("\t")[1]) and freq > 0
        assert start > 0 and elapsed >= 0 and 0 <= selected and 0 <= assignments
        assert flag == str(mode == "tracked" or i == 1)
        if flag == "True":
            assert selected == assignments == 0
        else:
            assert selected > 0
        edges = list(accumulate(b["ticks"]))
        assert len(edges) == sum(r["loops"] for r in b["rows"])
        assert all(x >= 0 for x in b["ticks"])
        n = bisect_left(edges, start + elapsed)
        assert n < len(edges) and n > 0 and edges[n-1] <= start <= start + elapsed <= edges[n]
        assert sum(1 for r in b["rows"] if r["saves"] != 0) == int(b["save"])
        end = next(r for r in b["rows"] if r["kind"] == "end")
        assert end["saves"] == 0 and end["ms"] >= edges[n]*1000/freq
        # Report the whole interval, the timed body, and the distribution with that one interval excluded.
        # None of these remove the interval from check_scale or the release budget.
        other = b["ticks"][:n] + b["ticks"][n+1:]
        reports.append(dict(index=i, present=flag, selected=selected, attempts=assignments,
                            seconds=round(start/freq, 5), ms=round(elapsed*1000/freq, 5), interval=n,
                            whole=round(b["ticks"][n]*1000/freq, 5), longest=b["ticks"][n] == max(b["ticks"]),
                            other=times(t*1000/freq for t in other)))
    return reports


def paired(a, b):
    assert {a["args"]["color_audit"], b["args"]["color_audit"]} == {"tracked", "omitted"}
    for field in ("input", "head", "source", "runner", "settingsDriver", "configuration", "logical", "capacity",
                  "truth", "coreInputs", "dataTree", "changes", "probes", "register", "locked"):
        assert a[field] == b[field], field
    for field in ("inputs", "files", "driver"):
        assert a["registryProof"][field] == b["registryProof"][field]
    for field in a["args"].keys() | b["args"].keys():
        if field not in ("label", "color_audit", "reuse_register", "keep_register"):
            assert a["args"][field] == b["args"][field], field
    for left, right in zip(a["boots"], b["boots"], strict=True):
        assert left["configuration"] == right["configuration"]
        assert left["strategies"] == right["strategies"]


def challenge_pair(a, b):
    changes = [("register",), ("source",), ("input", "fixture"), ("logical",),
               ("probes", "colorChanges"), ("args", "seconds"), ("registryProof", "inputs"),
               ("boots", 0, "configuration"), ("boots", 1, "strategies")]
    for path in changes:
        altered = deepcopy(b)
        record = altered
        for key in path[:-1]:
            record = record[key]
        record[path[-1]] = None
        try:
            paired(a, altered)
        except AssertionError:
            continue
        raise AssertionError(("accepted mismatched pair", path))
    print("Rejected", len(changes), "mismatched comparisons")


def challenge(data):
    tested = 0
    for i, key, col, replacement in (
            (0, "colorInput", None, "changed"), (1, "colorMarker", None, "changed"),
            (1, "colorAudit", 3, "False"), (0, "colorAudit", 0, "0"),
            (0, "colorAudit", 1, "-1"), (1, "colorAudit", 1, "99999999999"),
            (0, "colorAudit", 2, "1"), (1, "colorAudit", 4, "9"), (1, "colorAudit", 5, "7"),
            (0, "colorAudit", 4, "0" if data["args"]["color_audit"] == "omitted" else "1"),
            (0, "colorAudit", None, None), (1, "colorAudit", None, None)):
        copy = deepcopy(data)
        rec = copy if key == "colorInput" else copy["boots"][i]
        if replacement is None:
            del rec[key]
        elif col is None:
            rec[key] = replacement
        else:
            row = rec[key].split("\t")
            assert row[col] != replacement
            row[col] = replacement
            rec[key] = "\t".join(row)
        try:
            inspect(copy)
        except AssertionError:
            tested += 1
            continue
        raise AssertionError(("mutation", i, key, col))
    print("Rejected", tested, "modified witnesses")


if __name__ == "__main__":
    trials = [read(f) for f in sys.argv[1:]]
    assert len(trials) in (1, 2)
    for trial in trials:
        print(trial["args"]["label"], trial["args"]["color_audit"], inspect(trial))
        challenge(trial)
    if len(trials) == 2:
        paired(*trials)
        challenge_pair(*trials)
        print("Verified common inputs, observers and register")
