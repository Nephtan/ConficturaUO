"""Reconcile sampled input, actual in-lock exits and the independent Core.Slice clock."""
from copy import deepcopy
import sys
from check_scale import read
from check_town import times


def reconstruct(b, complete, *, before_dequeue=False):
    raw = b["timerAudit"]
    hz = int(b["scale"][0].split("\t")[1]) if "scale" in b else b["timerHz"]
    if "runtime" in b and "timerHz" in b:
        assert hz == int(b["runtime"][-1])
    assert hz > 0 and raw and b["rows"] and raw[0] == "started\t0\t0\t-1\t0"
    readings, finished, samples, index = [], [], [], 0
    active = None
    for line in raw:
        label, *fields = line.split("\t")
        seq, depth, third, fourth = map(int, fields[:4])
        if label == "done":
            assert len(fields) == 6 and seq == len(finished)+1
            start, end = map(int, fields[4:])
            assert 0 < start <= end and (not finished or start >= finished[-1][3])
            assert seq > 0 and 0 <= depth == third and fourth == 0
            if active is not None:
                assert active == (seq, depth, start)
                active = None
            finished.append((seq, depth, start, end))
            continue

        assert len(fields) == 4 and label in ("started", "pulse", "end", "saved")
        assert (label == "started") == (not samples)
        if label != "started":
            # At the strict work boundary End can run before even the first dequeue.
            # The legacy report itself is always inside a callback.
            assert seq == len(finished)+1 and depth > 0 and third >= 0 and fourth > 0
            if before_dequeue and label in ("end", "saved"):
                assert (depth-third, third, depth) == tuple(b["boundary"][6:]) and third > 0
            else:
                assert depth > third
            if active is not None:
                assert active == (seq, depth, fourth)
            active = (seq, depth, fourth)
        samples.append((label, seq, depth, third, fourth))
        if len(samples) > len(b["rows"]):
            assert not complete
            continue
        window = [f[1] for f in finished[index:]]
        index = len(finished)
        record = b["rows"][len(samples)-1]
        assert record["kind"] == label and record["queue"] == depth
        assert record["loops"] == len(window) and record["incoming"] == sum(window)
        assert record["peak"] == max(window, default=0) <= record["breakCount"] and record["carry"] == 0
        readings.append((label, seq, depth, max(window, default=0), sum(window)))
    if "pullCounts" in b:
        assert len(b["pullCounts"]) == len(finished)
        assert all(type(x) is int and 0 <= x <= n for x, (_, n, _, _) in zip(b["pullCounts"], finished))
    if complete:
        labels = [s[0] for s in samples]
        count = labels.count("pulse")
        assert count > 0 and labels == ["started"] + ["pulse"] * count + ["end"] + (["saved"] if b["save"] else [])
        assert len(b["rows"]) == len(samples)
        assert samples[-1][0] == ("saved" if b["save"] else "end")
        if b["save"]:
            assert samples[-2][1:] == samples[-1][1:]
        assert active and index == len(finished) == len(b["ticks"]) > 0
        assert sum(r["incoming"] for r in b["rows"]) == sum(f[1] for f in finished)
        assert all((f[3]-f[2]) <= ticks for f, ticks in zip(finished, b["ticks"], strict=True))
        # A common, unknown timestamp origin must put every whole timer interval
        # inside its matching independently measured Core.Slice interval.
        elapsed, lower, upper = 0, 0, finished[0][2]
        for (_, _, start, end), ticks in zip(finished, b["ticks"], strict=True):
            upper = min(upper, start-elapsed)
            elapsed += ticks
            lower = max(lower, end-elapsed)
        assert lower <= upper
    # A sample can precede the next dequeue or fire inside a callback.
    # End/save can terminate the process before the containing slice returns.
    unreturned = [label for label, seq, *_ in samples if seq > len(finished)]
    return hz, finished, readings, unreturned


def challenge(b):
    rejected = 0
    for col in range(1, 7):
        cut = deepcopy(b)
        seq = next(i for i, s in enumerate(cut["timerAudit"]) if s.startswith("done\t"))
        fields = cut["timerAudit"][seq].split("\t")
        fields[col] = "-1"
        cut["timerAudit"][seq] = "\t".join(fields)
        try:
            reconstruct(cut, True)
        except AssertionError:
            rejected += 1
            continue
        raise AssertionError(("done", col))
    for key in ("loops", "queue", "peak", "carry", "incoming", "timerAudit", "ticks", "rows", "duplicate", "skew"):
        cut = deepcopy(b)
        if key in ("timerAudit", "ticks", "rows"):
            cut[key].pop()
        elif key == "duplicate":
            cut["timerAudit"].insert(1, cut["timerAudit"][1])
        elif key == "skew":
            cut["ticks"][2] += 100000000
        else:
            cut["rows"][1][key] += 1
        try:
            reconstruct(cut, True)
        except AssertionError:
            rejected += 1
            continue
        raise AssertionError(key)
    return rejected


def check(data):
    site = data["timerSite"]
    assert data["args"]["queue_audit"] and site["original"] != site["instrumented"] == data["coreInputs"]["Timer.cs"]
    print(data["args"]["label"], data.get("stop", data["success"]))
    for b in data["boots"]:
        if not data["success"] and not b.get("timerAudit"):
            print("no completed samples")
            continue
        hz, done, viewed, open_samples = reconstruct(b, data["success"])
        batches = [r[1] for r in done]
        print("boot", b["index"], "completed", len(done), "callbacks", sum(batches), "recorded residual 0",
              "depth", times(batches), "unreturned reports", open_samples)
        print("all dispatch ms", times((q-p)*1000/hz for _, n, p, q in done),
              "at least 500", times((q-p)*1000/hz for _, n, p, q in done if n >= 500))
        polls = {seq for label, seq, *_ in viewed if label == "pulse" and seq <= len(done)}
        large = {seq for seq, depth, *_ in done if depth >= 500}
        print("completed pulse samples", len(polls), "500+ overlap", len(large & polls), "of", len(large))
        if "pullSite" in data:
            assert data["args"]["revisit_pair"] and data["pullSite"]["recorder"] == data["probes"]["QueueAudit"]
            assert data["pullSite"]["original"] != data["pullSite"]["observed"]
            counts = b["pullCounts"]
            print("shared pull callback", sum(counts), "in", sum(x > 0 for x in counts),
                  "pulse overlap", sum(counts[i-1] > 0 for i in polls),
                  "per large batch", times(counts[i-1] for i in large) if large else None)
        print("pulse entrance and preceding window maxima", [(s[2], s[3]) for s in viewed if s[0] == "pulse"])
        if data["success"]:
            print("rejected", challenge(b))
    return data["success"]



def matched(control, audited):
    def args(d):
        return {k: v for k, v in d["args"].items()
                if k not in ("queue_audit", "label", "reuse_register", "keep_register")}
    assert args(control) == args(audited) and not control["args"].get("queue_audit") and audited["args"]["queue_audit"]
    assert all(control[k] == audited[k] for k in (
        "dataTree", "input", "hostProfile", "logical", "buildTool", "dependencies", "addressLimit", "edits",
        "changes", "settingsDriver", "configuration", "colorInput", "locked", "helperPins"))
    original = dict(control["coreInputs"])
    assert original["Timer.cs"] == audited["timerSite"]["original"]
    assert original["Timer.cs"] != audited["timerSite"]["instrumented"]
    original["Timer.cs"] = audited["timerSite"]["instrumented"]
    assert original == audited["coreInputs"]
    assert control["registryProof"]["files"] + 1 == audited["registryProof"]["files"]
    assert control["register"] != audited["register"] and "QueueAudit" not in control["probes"]
    previous = dict(control["probes"])
    previous["QueueAudit"] = audited["probes"]["QueueAudit"]
    assert previous["Session"] != audited["probes"]["Session"]
    previous["Session"] = audited["probes"]["Session"]
    assert previous == audited["probes"]


def compare(control, audited):
    matched(control, audited)
    for key, field in (("args", "seconds"), ("coreInputs", "Timer.cs"), ("probes", "ClaimAudit"),
                       ("input", "included"), ("hostProfile", "mask"), ("configuration", "fields")):
        bad = deepcopy(control)
        bad[key][field] = "changed"
        try:
            matched(bad, audited)
        except AssertionError:
            continue
        raise AssertionError(key)
    print("Inputs matched with declared probe differences. Rejected six pair mutations.")
    if not (control["success"] and audited["success"]):
        print("Incomplete comparison", control.get("stop"), audited.get("stop"))
        return False
    assert len(control["boots"]) == len(audited["boots"]) == 2
    for a, b in zip(control["boots"], audited["boots"]):
        def values(boot):
            return times(1000*t/int(boot["scale"][0].split("\t")[1]) for t in boot["ticks"])
        print(a["index"], "whole loop p95 ms, relative change %",
              values(a)["p95"], values(b)["p95"], round(100*(values(b)["p95"]/values(a)["p95"]-1), 2))
    return True

if __name__ == "__main__":
    if sys.argv[1:2] == ["--against"]:
        assert len(sys.argv) == 4
        a, b = (read(p) for p in sys.argv[2:])
        sys.exit(0 if all([check(b), compare(a, b)]) else 1)
    sys.exit(0 if all([check(read(p)) for p in sys.argv[1:]]) else 1)
