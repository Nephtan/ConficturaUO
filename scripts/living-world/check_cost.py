"""Diagnostic elapsed costs only. Compare whole loops separately with and without probes."""
from collections import Counter, defaultdict
import sys
from check_town import row, times
from check_scale import read

columns = ("tag ms actor job trade shop product units purpose price training practice limit "
           "before after result elapsed").split()


def check(data):
    assert data["args"]["checkout"] and not data["args"]["chain"]
    print(data["args"]["label"], data["source"][:10], data["success"])
    for b in data["boots"]:
        by = defaultdict(list)
        repeated = Counter()
        actors = Counter()
        n = 0
        for event in b.get("checkout", []):
            fields = event.split("\t")
            if fields[0] == "pulse":
                freq = int(fields[2])
                assert int(fields[3]) == 0 and int(fields[4]) == n
                n = 0
                continue
            n += 1
            r = row(columns, fields)
            over = ((r["purpose"] == "Training" and r["training"] + r["price"] > 60)
                    or r["training"] + r["practice"] + r["price"] > r["limit"])
            if r["result"] == "Settled":
                assert not over and r["before"] - r["after"] == r["units"]
            else:
                assert r["result"] == "same" and r["before"] == r["after"]
            group = r["purpose"], "over" if over else "within", r["result"]
            by[group].append(1000000*r["elapsed"]/freq)
            if over:
                actors[r["actor"]] += 1
                key = tuple(r[k] for k in columns[2:14])
                repeated[key] += 1
        assert n == 0
        print("boot", b["index"], "over by actor", actors.most_common(12), "distinct", len(actors),
              "repeat same shop, item, price, shelf and spend", sum(x-1 for x in repeated.values()))
        for k, values in sorted(by.items()):
            print(k, "elapsed us", times(values), "sum ms", round(sum(values)/1000, 3))
    return data["success"]


if __name__ == "__main__":
    complete = True
    for path in sys.argv[1:]:
        complete = check(read(path)) and complete
    if not complete:
        sys.exit(1)
