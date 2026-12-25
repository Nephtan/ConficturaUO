"""Recheck aggregate service, private account exclusion, admissions and cold synthetic cohorts."""
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import sys
from check_town import row, times
from check_chain import signed

census = ("tag mark ms game steps dropped clones contracts summons pets native players residents other "
          "batch invalid paused active added unavailable stopped waiting routes reserved seats attempts "
          "provider probe number").split()
people = ("tag number id map town job trade facet x y z alive hits max hunger cash bank iron bandages "
          "cloth xp deaths lost fees forfeited gear memories lots receipts house travel field craft choices "
          "homeX homeY homeZ").split()
payment = "tag number id utc kind state units gold tax".split()
preserve = ("map town job trade homeX homeY homeZ cash bank iron bandages cloth xp deaths lost fees forfeited "
            "house receipts").split()


def read(file):
    raw = Path(file).read_bytes()
    return json.loads(gzip.decompress(raw) if str(file).endswith(".gz") else raw)


def cpu(samples):
    first, last = samples[0], next((x for x in reversed(samples) if x["kind"] != "saved"), samples[-1])
    seconds = (last["ms"] - first["ms"])/1000
    return [round((last[k] - first[k])/10000/seconds, 2) for k in ("processorTicks", "gameTicks")]


def health(boot):
    samples = boot.get("rows", [])
    if len(samples) < 2:
        return
    print("  process/game ms per second", cpu(samples),
          "completed loops", sum(r["loops"] for r in samples), "max incoming", max(r["peak"] for r in samples),
          "unserved", sum(r["carry"] for r in samples),
          "peak MiB", [round(max(r[k] for r in samples)/2**20, 2) for k in ("working", "private", "virtual")],
          "least free physical/commit GiB", [round(min(x[k] for x in boot["host"])/2**30, 2) for k in (1, 3)])
    print("  observed incoming samples", times(r["queue"] for r in samples if r["kind"] == "pulse"),
          "GC counts", [samples[-1][k]-samples[0][k] for k in ("gc0", "gc1", "gc2")],
          "save return/drain", boot.get("pauseMs"), boot.get("drainMs"))
    assert all(r["accounts"] == boot.get("locked", 0) and r["clients"] == r["carry"] == 0 for r in samples)
    assert all(min(r[1], r[3]) >= 2*2**30 for r in boot["host"])


def check(data):
    if "comparison" in data:
        from check_match import views
        return all([check(view) for _, view in views(data)]) and data["success"]
    args = data["args"]
    print(args["label"], data["source"][:10], args["probe"], args.get("layout"), args["people"],
          "OK" if data["success"] else data.get("stop", data["failure"]))
    last = {}
    previous = Counter()
    grants, net = Counter(), Counter()
    for b in data["boots"]:
        if data["success"] and args.get("slots"):
            assert "Slots" in data["probes"] and data["input"]["originalAccounts"] == 0
            assert 0 < data["locked"] == b["locked"] == int(b["environment"][4]) <= 1500
            print("  synthetic disabled slots", b["locked"])
        elif not args.get("slots"):
            assert "locked" not in b
        print("boot", b["index"], b.get("audited"), "audits", "forced" if b.get("forced") else "")
        health(b)
        if not b.get("scale"):
            continue
        records = [line.split("\t") for line in b["scale"]]
        assert records[0][0] == "boot"
        frequency = int(records[0][1])
        pulses = [row(census, t) for t in records if t[0] == "pulse"]
        if not pulses:
            print("  no pulses")
            continue
        print("  frames", len(pulses), "settled at", b.get("settledMs"), "ms, clock", pulses[0]["game"], pulses[-1]["game"],
              "max", {k: max(p[k] for p in pulses) for k in ("clones", "contracts", "summons", "pets", "native",
                      "players", "residents", "added", "unavailable", "waiting", "routes", "reserved", "seats")})
        print("  ms loop", times(t*1000/frequency for t in b["ticks"]),
              "scan", times(p["probe"]*1000/frequency for p in pulses))
        if not data["success"]:
            continue
        assert b.get("audited") and not b.get("forced")
        assert [p["number"] for p in pulses] == list(range(len(pulses)))
        assert sum(p["steps"] for p in pulses) == len(b["ticks"])
        for p, r in zip(pulses, b["rows"], strict=False):
            assert p["dropped"] == p["invalid"] == p["stopped"] == p["attempts"] == 0
            assert p["paused"] == str(args["layout"] == "paused") and p["provider"] == "False"
            assert p["residents"] == p["active"] == r["residents"] == r["bodies"]
            assert sum(p[k] for k in census[6:14]) == r["mobiles"]
        assert len(pulses) + int(b["save"]) == len(b["rows"])
        assert all(p["residents"] == args["people"] and p["batch"] == "False" for p in pulses[-5:])
        if args.get("ladder"):
            tail = [r for r in pulses if r["mark"] != "end" and r["residents"] == args["people"]
                    and r["batch"] == "False"]
            assert len(tail) >= 13 and tail[-1]["ms"] - tail[0]["ms"] >= 60000
            for stream, keys in ((b["rows"], ("queue", "handles")), (tail, ("waiting", "routes", "reserved"))):
                for key in keys:
                    for stride in (1, 3):
                        for i in range(4*stride, len(stream)):
                            assert any(stream[i-j*stride][key] <= stream[i-(j+1)*stride][key] for j in range(4)), key
        by = defaultdict(dict)
        for r in records:
            if r[0] == "actor":
                p = row(people, r)
                assert p["id"] not in by[p["number"]]
                by[p["number"]][p["id"]] = p
        first = by[0]
        final = by[pulses[-1]["number"]]
        assert len(final) == args["people"]
        if b["index"]:
            assert last.keys() == first.keys() == final.keys()
            for k in preserve:
                assert all(first[i][k] == last[i][k] for i in first), ("cold drift", k)
        last = final
        added = Counter()
        current = Counter()
        for r in records:
            if r[0] != "bill":
                continue
            record = row(payment, r)
            key = tuple(record[k] for k in payment[2:])
            current[key] += 1
            if record["state"] != "Settled" or current[key] <= previous[key]:
                continue
            n = record["id"]
            change = signed(record["kind"], record["gold"])
            if record["kind"] == "Grant":
                grants[n] += change
            else:
                net[n] += change
            added[record["kind"]] += record["gold"]
        previous = current
        print("  new visible receipt amounts", dict(added),
              "actors with no decisions", sum(p["choices"] == 0 for p in final.values()),
              "unresolved travel/field/craft", [sum(p[k] == "True" for p in final.values())
                                                for k in ("travel", "field", "craft")])
        print("  hometowns", len(set((r["map"], r["town"]) for r in final.values())),
              "facet", dict(Counter(r["map"] for r in final.values())),
              "roles", dict(Counter(r["job"] if r["trade"] == "-" else r["trade"] for r in final.values())))
        assert max(grants.values(), default=0) <= 1000
        if args["layout"] == "town":
            assert all(r["map"] == 1 and r["town"] == "the City of Britain" for r in final.values())
    if last:
        discrepancies = [(i, r["cash"]+r["bank"], net[i]+grants[i]) for i, r in last.items()
                         if r["cash"]+r["bank"] != net[i]+grants[i]]
        print("cumulative funded", len(grants), sum(grants.values()), "positive net excluding grants",
              sum(net[i] > 0 for i in last), "other cash changes", len(discrepancies), discrepancies[:6])
        if discrepancies:
            print("Review losses, fees, missing detail or other monetary effects before attributing earnings.")
    return data["success"]


if __name__ == "__main__":
    okay = True
    for path in sys.argv[1:]:
        okay = check(read(path)) and okay
    if not okay:
        sys.exit(1)
