"""Conservative whole-cohort accounting. No claims about causation or service from activity counts."""
from collections import Counter, defaultdict
import json
import sys
from check_scale import census, cpu, payment, people, read, row, times


def frame(d, b):
    lines = [r.split("\t") for r in b.get("scale", [])]
    pulses = [row(census, r) for r in lines if r[0] == "pulse"]
    ticks = b.get("ticks", [])
    frequency = int(lines[0][1]) if lines else 1
    # Only complete observed pulses, not the admission ramp or an end marker, count for the settled window.
    stable = [p for p in pulses if p["residents"] == d["args"]["people"] and p["batch"] == "False"
              and p["mark"] != "end"]
    end = pulses[-1]["number"] if pulses else -1
    state = [row(people, r) for r in lines if r[0] == "actor" and int(r[1]) == end]
    final = {r["id"]: r for r in state}
    assert len(final) == len(state)
    records = Counter()
    for r in lines:
        if r[0] == "bill":
            y = row(payment, r)
            records[tuple(y[k] for k in payment[2:])] += 1
    slots = Counter()
    for r in final.values():
        slots["noObservedChoice"] += r["choices"] == 0
        for k in ("field", "craft", "travel"):
            slots[k] += r[k] == "True"
    facts = dict(boot=b["index"], observed=len(pulses), settled=len(stable),
                 spanMs=stable[-1]["ms"] - stable[0]["ms"] if stable else 0,
                 latestCensus=pulses[-1]["residents"] if pulses else None, latestCompleteRoster=len(final),
                 choicesAndOpen=slots, forced=b.get("forced", False), sockets=b.get("audited", 0))
    if pulses:
        facts.update(durationMs=pulses[-1]["ms"], dropped=max(p["dropped"] for p in pulses),
                     gameMinutes=[pulses[0]["game"], pulses[-1]["game"]],
                     maxQueues={k: max(p[k] for p in pulses) for k in ("waiting", "routes", "reserved")})
    samples = b.get("rows", [])
    if len(samples) >= 2:
        facts.update(cpuMsPerSecond=cpu(samples), peakPrivateMiB=round(max(r["private"] for r in samples)/2**20, 2),
                     peakVirtualMiB=round(max(r["virtual"] for r in samples)/2**20, 2),
                     peakTimer=max(r["peak"] for r in samples),
                     unserved=sum(r["carry"] for r in samples), loopMs=times(t*1000/frequency for t in ticks),
                     pauseMs=b.get("pauseMs"), drainMs=b.get("drainMs"))
    return facts, final, records


def reduce(d):
    if "comparison" in d:
        from check_match import views
        return {name: reduce(view) for name, view in views(d)}
    args = d["args"]
    roster = {}
    journal = Counter()
    series = []
    for b in d["boots"]:
        metrics, roster, this = frame(d, b)
        # Same signed receipt can appear again on a child. Use the maximum per-boot multiplicity.
        new = this - journal
        journal |= this
        counts = Counter()
        for (_, _, kind, state, _, _, _), n in new.items():
            if state == "Settled":
                counts[kind] += n
        metrics["firstSeenSettled"] = counts
        series.append(metrics)
    report = dict(trial=args["label"], source=d["source"], arm=args["layout"], requested=args["people"],
                  complete=d["success"], reason=d.get("stop", d.get("failure")), windows=series)
    if not d["success"] or not roster:
        return report
    assert len(roster) == args["people"]
    by_id = defaultdict(Counter)
    ambiguity = Counter()
    pending = Counter()
    for (actor, utc, kind, state, units, gold, tax), n in journal.items():
        if n > 1:
            ambiguity[kind] += n
        if state != "Settled":
            pending[state] += n
            continue
        value = by_id[actor]
        value[kind] += gold*n
        value["count"+kind] += n
        value["taxInGross"] += tax*n
    assert by_id.keys() <= roster.keys()
    groups = defaultdict(Counter)
    homes = Counter()
    for key, r in roster.items():
        job = r["job"] if r["trade"] == "-" else r["trade"]
        homes[str(r["map"])+" "+r["town"]] += 1
        a = by_id[key]
        inflow = sum(a[t] for t in ("Sale", "Recovery", "Expedition", "Spoils"))
        outflow = sum(a[t] for t in ("Purchase", "Listing", "Practice", "Meal", "Deed", "Training"))
        net = inflow - outflow
        liquid = r["cash"] + r["bank"]
        delta = liquid - a["Grant"] - net
        for name in (job, "all"):
            x = groups[name]
            x["roster"] += 1
            x["grants"] += a["Grant"]
            x["liquid"] += liquid
            for t in ("Sale", "Recovery", "Expedition", "Spoils", "Purchase", "Listing", "Practice",
                      "Meal", "Deed", "Training", "taxInGross", "Deposit", "Withdrawal"):
                x[t] += a[t]
            x["noSale"] += not a["countSale"]
            x["oneSale"] += a["countSale"] == 1
            x["repeatSeller"] += a["countSale"] > 1
            x["positiveAfterPurchases"] += net > 0
            x["negativeAfterPurchases"] += net < 0
            x["noNetChange"] += net == 0
            x["receiptNet"] += net
            x["otherChange"] += delta
            x["otherActors"] += delta != 0
            for k in ("lost", "fees", "forfeited", "deaths"):
                x[k] += r[k]
    report.update(byTrade=dict(groups), hometowns=dict(homes), repeatedSignatures=ambiguity,
                  unsettledOrFolded=pending)
    return report


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(json.dumps(reduce(read(name)), sort_keys=True, indent=2))
