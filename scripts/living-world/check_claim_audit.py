"""Replay lease ownership against the independent table scan, including pre-target activity."""
from collections import Counter
from copy import deepcopy
import sys
from check_scale import read, row, census, people
from check_town import times

term = 150000000
reference = "until map x y z epoch".split()
motion = "bodyMap px py pz current alive deleted moving field craft".split()


def inspect(b):
    population, roster = {}, {}
    for line in b.get("scale", []):
        words = line.split("\t")
        if words[0] == "pulse":
            event = row(census, words)
            assert event["number"] == len(population)
            population[event["number"]] = event
        if words[0] == "actor":
            actor = row(people, words)
            roster[actor["number"], actor["id"]] = actor
    active, held, owners = {}, {}, set()
    total, observations, warnings = Counter(), [], []
    releases, ages, arrivals = [], [], set()
    last = 0
    prior = None
    previous = {}
    occupancy = []
    for line in b.get("claims", []):
        fields = line.split("\t")
        verb = fields[0]
        t, serial, count = map(int, fields[1:4])
        assert t >= last
        last = t
        total[verb] += 1
        if verb == "poll":
            assert len(fields) == 4 and serial == len(observations)
            assert active.keys() == held.keys() and len(active) == count
            if serial in population:
                section = population[serial]
                assert section["reserved"] == count <= section["residents"]
                for who, entry in held.items():
                    person = roster.get((serial, who))
                    if serial % 6 == 0 or section["mark"] != "pulse":
                        assert person
                    if person:
                        assert [person[k] for k in ("facet", "x", "y", "z", "alive", "travel", "field", "craft")] == [
                            entry[k] for k in ("bodyMap", "px", "py", "pz", "alive", "moving", "field", "craft")]
            observations.append((serial, sorted(held)))
            evidence = Counter()
            for who, entry in held.items():
                here = tuple(entry[k] for k in ("bodyMap", "px", "py", "pz"))
                old = previous.get(who)
                if entry["moving"] == "True":
                    key = "tripNew" if old is None else "tripSame" if here == old else "tripMoved"
                elif who in arrivals and here == tuple(entry[k] for k in ("map", "x", "y", "z")):
                    key = "atArrival"
                else:
                    key = "other"
                evidence[key] += 1
            assert sum(evidence.values()) == count
            occupancy.append(dict(evidence))
            previous = {who: tuple(entry[k] for k in ("bodyMap", "px", "py", "pz")) for who, entry in held.items()}
            held = {}
        elif verb == "held":
            assert count == len(observations) and serial in active and serial not in held
            entry = row(reference + motion, fields[4:])
            held[serial] = entry
            assert all(entry[k] == active[serial][k] for k in reference)
            age = (term + t - entry["until"])/10000
            ages.append(age)
            assert age >= 0
            if (age >= 15000 or entry["current"] != entry["epoch"] or entry["map"] != entry["bodyMap"] or
                    entry["alive"] != "True" or entry["deleted"] != "False"):
                warnings.append(("stale", count, serial, age))
            if serial not in arrivals and not any(entry[key] == "True" for key in ("moving", "field", "craft")):
                warnings.append(("activity unknown", count, serial))
        else:
            assert not held
            owners.add(serial)
            if verb in ("claim", "renew", "redirect"):
                assert len(fields) == (13 if verb == "redirect" else 10)
                new = row(reference, fields[4:10])
                assert 0 <= term + t - new["until"] < term
                if verb == "claim":
                    if serial in active:
                        total["reassigned"] += 1
                    arrivals.discard(serial)
                elif verb == "redirect":
                    assert prior == ("renew", serial) and serial in active
                    old = active[serial]
                    assert all(new[k] == old[k] for k in ("until", "map", "epoch"))
                    assert list(map(int, fields[10:])) == [old[k] for k in ("x", "y", "z")]
                    arrivals.discard(serial)
                else:
                    assert serial in active and new["until"] >= active[serial]["until"]
                    assert all(new[k] == active[serial][k] for k in reference[1:])
                for who, other in active.items():
                    if who != serial and other["until"] > t and all(other[k] == new[k] for k in ("map", "x", "y")):
                        assert abs(other["z"]-new["z"]) >= 16
                active[serial] = new
            elif verb == "arrived":
                assert len(fields) == 4
                if serial in active:
                    arrivals.add(serial)
            else:
                assert verb in ("release", "expire") and len(fields) == 4
                assert serial in active
                old = active.pop(serial)
                releases.append((serial, verb, (t-old["until"]+term)/10000, serial in arrivals))
                arrivals.discard(serial)
            assert count == len(active)
        prior = (verb, serial)
    assert not held and total["claim"] - total["reassigned"] - len(releases) == len(active)
    return dict(totals=total, active=active, removals=releases, polls=observations, ages=ages,
                owners=owners, population=population, roster=roster,
                warnings=warnings, occupancy=occupancy, missing=len(population)-len(observations))


def reconcile(b, audit, target):
    pulses = list(audit["population"].values())
    assert pulses and not audit["missing"] and pulses[0]["mark"] == "open" and pulses[-1]["mark"] == "end"
    assert not audit["polls"][0][1], "Untraced ownership at opening"
    assert audit["owners"] <= {who for n, who in audit["roster"] if n == len(pulses)-1}
    ordered = [[r[k] for k in ("ms", "waiting", "routes", "reserved")] for r in pulses
               if r["residents"] == target and r["batch"] == "False"]
    assert ordered == b["queues"] and len(ordered) >= 13


def measure(b, audit):
    # Each tick ends after the previous Core.Slice, before the current capture.
    pulses = list(audit["population"].values())
    first = b["queues"][0][0]
    early = next((r["number"] for r in pulses if r["ms"] >= first+15000), None)
    if early is None:
        print("early window incomplete")
        return
    boundary = sum(r["steps"] for r in pulses[:early+1])
    assert sum(r["steps"] for r in pulses) == len(b["ticks"])
    frequency = int(b["scale"][0].split("\t")[1])
    print("target ms", first, "split ms", pulses[early]["ms"], "last ms", pulses[-1]["ms"],
          "ms per loop through split", times(1000*t/frequency for t in b["ticks"][:boundary]),
          "later", times(1000*t/frequency for t in b["ticks"][boundary:]))


def redirect_controls():
    # Synthetic ledger, never repair or count an observed history by inserting events.
    lines = [
        "poll\t0\t0\t0",
        "claim\t2\t9\t1\t150000001\t1\t8\t8\t5\t2",
        "renew\t4\t9\t1\t150000003\t1\t8\t8\t5\t2",
        "redirect\t4\t9\t1\t150000003\t1\t9\t10\t5\t2\t8\t8\t5",
        "renew\t5\t9\t1\t150000005\t1\t9\t10\t5\t2",
        "held\t7\t9\t1\t150000005\t1\t9\t10\t5\t2\t1\t5\t6\t5\t2\tTrue\tFalse\tTrue\tFalse\tFalse",
        "poll\t8\t1\t1",
        "arrived\t10\t9\t1",
        "expire\t150000006\t9\t0",
        "poll\t150000007\t2\t0"]
    good = inspect({"claims": lines})
    assert not good["warnings"] and not good["active"] and good["removals"][0][-1]
    assert good["totals"]["redirect"] == 1
    assert good["occupancy"] == [{}, {"tripNew": 1}, {}]
    damaged = [lines[:i]+lines[i+1:] for i in (1, 2, 3, 5, 8)]
    for col in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12):
        fields = lines[3].split("\t")
        fields[col] = str(int(fields[col])+1)
        damaged.append(lines[:3]+["\t".join(fields)]+lines[4:])
    for index, broken in enumerate(damaged):
        try:
            inspect({"claims": broken})
        except AssertionError:
            continue
        raise AssertionError(("accepted broken redirect", index))
    print("Synthetic redirect and expiry, rejected", len(damaged), "mutations")


def check(data):
    assert data["args"]["claim_audit"]
    print(data["args"]["label"], data.get("stop", data["success"]))
    ok = data["success"]
    for b in data["boots"]:
        if "claims" not in b:
            assert not data["success"]
            continue
        audit = inspect(b)
        if data["success"]:
            reconcile(b, audit, data["args"]["people"])
        if audit["missing"] or audit["warnings"]:
            ok = False
        print(b["index"], dict(audit["totals"]), "missing", audit["missing"], "open", sorted(audit["active"]),
              "oldest at poll ms", max(audit["ages"], default=None),
              "max lag since touch at removal ms", max((r[2] for r in audit["removals"]), default=None),
              "warnings", audit["warnings"][:10])
        print("last five occupancy snapshots", audit["occupancy"][-5:])
        samples = b.get("queues", [])
        if samples:
            measure(b, audit)
        for stride in (1, 3):
            for i in range(stride*4, len(samples)):
                run = samples[i-stride*4:i+1:stride]
                for key, field in enumerate(("waiting", "routes", "reserved"), 1):
                    if all(x[key] < y[key] for x, y in zip(run, run[1:])):
                        ok = False
                        print("queue stop", field, stride, [(x[0], x[key]) for x in run])
        challenge(b, data["args"]["people"] if data["success"] else None)
    return ok


def challenge(b, target):
    trials = 0
    if target is not None:
        for kind in ("claims", "queues", "scale"):
            modified = deepcopy(b)
            modified[kind].pop()
            try:
                reconcile(modified, inspect(modified), target)
            except AssertionError:
                trials += 1
                continue
            raise AssertionError(("truncated", kind))
    for verb, k, value in [("poll", 3, "101"), ("held", 2, "-2"), ("held", 4, "0"), ("claim", 3, "0"),
                           ("renew", 2, "-3"), ("release", 2, "-4"), ("expire", 2, "-5"),
                           ("redirect", 2, "-6"), ("redirect", 10, "-30000"), ("redirect", 4, "0")]:
        i = next((j for j, s in enumerate(b["claims"]) if s.startswith(verb+"\t")), None)
        if i is None:
            continue
        modified = deepcopy(b)
        fields = modified["claims"][i].split("\t")
        assert fields[k] != value
        fields[k] = value
        modified["claims"][i] = "\t".join(fields)
        try:
            inspect(modified)
        except AssertionError:
            trials += 1
            continue
        raise AssertionError((verb, k, value))
    print("Rejected", trials, "mutations of observed paths")


if __name__ == "__main__":
    redirect_controls()
    if not all([check(read(name)) for name in sys.argv[1:]]):
        sys.exit(1)
