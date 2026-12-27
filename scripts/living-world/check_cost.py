"""Diagnostic elapsed costs only. Compare whole loops separately with and without probes."""
from collections import Counter, defaultdict
import sys
from check_town import row, times
from check_scale import read

columns = ("tag ms actor job trade shop product units purpose price training practice limit "
           "before after result elapsed").split()


def prepared_spend(data):
    """Pair every paid prepared checkout to its retained ticket, cash movement and actual spend window."""
    if not any(b.get("prepared") for b in data["boots"]):
        return {}
    from cold_gap import cut_for, LENGTH
    from work_window import replay, WINDOW
    assert data["success"] and data["args"]["prepared_window"] and "workPair" not in data

    def spend(events, job):
        return (sum(x[5] for x in events if x[1] == "Training"),
                sum(x[5] for x in events if x[1] == "Practice" or
                    (x[1] == "Listing" and job == "Crafter")))

    result = {}
    saved = [b for b in data["boots"] if "book" in b]
    replay(saved)
    parent = saved[2]["book"]
    cut = parent["saved"]
    assert LENGTH > WINDOW and not any(cut_for(b) for b in saved[:3])
    assert saved[-1]["book"]["saved"] - saved[0]["book"]["saved"] < WINDOW
    for b in data["boots"][3:]:
        assert cut_for(b) == cut
        buys = [v for v in (s.split("\t") for s in b["town"])
                if v[1] == "cash" and v[4] in ("Training", "Practice")]
        assert len(buys) % 2 == 0
        if not b.get("save"):
            assert not buys and all(s.startswith("pulse\t") for s in b["checkout"])
            continue
        book = b["book"]["people"]
        opened = saved[b["index"] - 1]["book"]["saved"]
        jobs = {v[2]: v[5] for v in (s.split("\t") for s in b["town"]) if v[1] == "state"}
        remaining = {who: [x for x in person["live"] if
                           x[1] in ("Training", "Practice") and x[-1] > opened]
                     for who, person in book.items()}
        for j, event in enumerate(b["checkout"]):
            if event.startswith("pulse\t"):
                continue
            r = row(columns, event.split("\t"))
            who = str(r["actor"])
            assert jobs[who] == r["job"] and len(buys) >= 2
            before, after = buys[:2]
            del buys[:2]
            assert before[2] == after[2] == who and before[3] == "before" and before[4:11] == after[4:11]
            assert [before[4], int(before[5]), before[7], int(before[8]), int(before[9])] == [
                r["purpose"], r["shop"], r["product"], r["units"], r["price"]]
            if r["result"] != "Settled":
                assert after[3] == "refused" and before[11:13] == after[11:13]
                continue
            assert before[14] == "False" and after[14] == "True"
            assert after[3] == "after" and before[12] == after[12] and int(before[11]) - int(after[11]) == r["price"]
            assert remaining[who]
            ticket = remaining[who].pop(0)
            assert ticket[1:7] == [
                r["purpose"], r["shop"], int(before[6]), r["units"], r["price"], int(before[10])]
            assert cut < ticket[-1] <= b["book"]["saved"] and r["limit"] == 500
            old = parent["people"][who]["live"]
            current = book[who]["live"]
            assert all(x[-1] > cut for x in current[1:])
            actual = spend([x for x in current if x[0] < ticket[0]], r["job"])
            observed = r["training"], r["practice"]
            if actual != observed:
                # WorkCost samples before TradeBook.Allows folds expired receipts for everyone.
                assert b["index"] == 3 and actual == (0, 0) and observed == spend(old, r["job"])
                fresh = [x[-1] for p in book.values() for x in p["live"] if x[-1] > cut]
                assert ticket[-1] == min(fresh) and fresh.count(ticket[-1]) == 1
                assert ticket[-1] - old[0][-1] < WINDOW
            result[b["index"], j] = actual
        assert not buys and not any(remaining.values())
    return result


def check(data, counts_only=False):
    assert data["args"]["checkout"] and (counts_only or not data["args"]["chain"])
    print(data["args"]["label"], data["source"][:10], data["success"])
    if "workPair" in data and data["args"].get("prepared_window") and data["workPair"]["arms"]:
        from check_work_pair import paths, verify
        verify(data)
        ready = []
        for name, trial in paths(data):
            print(name, "shared prefix observed once across both paths")
            ready.append(check(trial, counts_only))
        return all(ready)
    spend = prepared_spend(data)
    for b in data["boots"]:
        by = defaultdict(list)
        repeated = Counter()
        actors = Counter()
        n = 0
        for j, event in enumerate(b.get("checkout", [])):
            fields = event.split("\t")
            if fields[0] == "pulse":
                freq = int(fields[2])
                assert int(fields[3]) == 0 and int(fields[4]) == n
                n = 0
                continue
            n += 1
            r = row(columns, fields)
            if (b["index"], j) in spend:
                r["training"], r["practice"] = spend[b["index"], j]
            over = ((r["purpose"] == "Training" and r["training"] + r["price"] > 60)
                    or r["training"] + r["practice"] + r["price"] > r["limit"])
            if r["result"] == "Settled":
                assert not over and r["before"] - r["after"] == r["units"]
            else:
                assert r["result"] == "same" and r["before"] == r["after"]
            band = "over" if over else "within"
            if b.get("prepared") and r["result"] != "Settled":
                band = "raw-" + band  # Refusals never prove the spend gate caused them.
            group = r["purpose"], band, r["result"]
            by[group].append(1000000*r["elapsed"]/freq)
            if over:
                actors[r["actor"]] += 1
                key = tuple(r[k] for k in columns[2:14])
                repeated[key] += 1
        assert n == 0
        print("boot", b["index"], "over by actor", actors.most_common(12), "distinct", len(actors),
              "repeat same shop, item, price, shelf and spend", sum(x-1 for x in repeated.values()))
        for k, values in sorted(by.items()):
            if counts_only:
                print(k, "calls including chain observers", len(values))
            else:
                print(k, "elapsed us", times(values), "sum ms", round(sum(values)/1000, 3))
    return data["success"]


if __name__ == "__main__":
    complete = True
    counts_only = sys.argv[1:2] == ["--counts-only"]
    paths = sys.argv[2 if counts_only else 1:]
    assert paths
    for path in paths:
        complete = check(read(path), counts_only) and complete
    if not complete:
        sys.exit(1)
