"""Separate notice lifetime, observed opportunity, physical output, cuts and actual treatment."""
from collections import Counter
import json
import sys

from check_chain import made, shelf
from check_cycle import samples, inputs, recipe
from check_journey import analyze, read, row, rows
from check_offers import listing
from check_request import treatment, tick

fabrics = {"Flax", "Cotton", "SpoolOfThread", "BoltOfCloth", "Cloth", "UncutCloth", "Bandana", "Bandage"}


def exposure(record, events, frames):
    # A temporal upper bound does not imply a trader saw or could answer an offer.
    start = record["start"]
    owner = start["owner"]
    start_clock = start["opened"]
    expires = start["expires"]
    eligible = start_clock + 60*tick
    assert expires == start_clock + 300*tick
    end = frames[-1]["utc"]
    matching = [row(listing, v) for v in events if v[1] == "listing" and int(v[2]) == owner and
                int(v[3]) == start_clock]
    assert matching[0] == start and start["stage"] == "published"
    states = Counter(x["stage"] for x in matching)
    assert states == record["states"] and states["published"] == 1
    loss = next((x for x in matching if x["stage"] in ("unlisted", "withdrawn", "expired", "terms", "absent")), None)
    if loss:
        end = min(end, loss["clock"])
    assert end >= start_clock
    current = [x["clock"] for x in matching if x["stage"] == "current"]
    assert all(start_clock <= x < expires for x in current)
    latest = (max(current) - start_clock)/tick if current else None
    opportunity = max(0, min(end, expires)-eligible)/tick
    maturity = max(0, (latest or 0)-60)
    assert abs(opportunity - record["possibleSecondsAfterMinute"]) < .00001
    assert maturity <= opportunity + .001
    why = "settled" if record["settled"] else loss["stage"] if loss else record["end"]
    access = Counter(x["buyer"] for x in matching if x["stage"] == "access")
    holders = {}
    live = [f for f in frames if eligible <= f["utc"] < min(end, expires)]
    for actor, person in frames[0]["people"].items():
        if actor == owner:
            continue
        snapshots = [f["people"][actor] for f in live]
        stock = Counter(v["bandages"] for v in snapshots)
        # Even a promising snapshot cannot supply the title, price or access check.
        holders[actor] = dict(job=person["job"], trade=person["specialty"], observations=len(snapshots),
                              bandages=stock, plainOrOtherCloth=Counter(v["cloth"] for v in snapshots),
                              currentAccessChecks=access[actor])
    return dict(owner=owner, side="bid" if start["buying"] == "True" else "ask", units=start["units"],
                gold=start["gold"], item=start["item"], ms=start["ms"], listed=record["announced"],
                opened=start_clock, latestCurrent=latest, effectiveEnd=(min(end, expires)-start_clock)/tick,
                outcome=why, firstLoss=record["firstLoss"], rawClose=record["close"], states=states,
                paid=record["settled"], contacts=len(record["contacts"]), buyers=holders,
                observedAgeBeyondMinute=maturity, maximumAfterMinute=opportunity)


def run(data):
    study = analyze(data)
    assert study["ended"] and not study["gaps"]
    result = []
    last = None
    for b, medical in zip(data["boots"], study["medical"]):
        events = rows(b)
        frames = list(samples(events))
        def stock(frame):
            return {serial: props for serial, props in frame["assets"].items()
                    if props[3] in fabrics or props[3] in ("Scissors", "SewingKit")}
        if last is not None:
            assert last == stock(frames[0]), "Changes to textile stock, ownership, use or hue during reload"
        last = stock(frames[-1])
        sales = [exposure(z, events, frames) for z in medical["listings"]]
        # Keep notices separate even when the same physical parcel reappears on a later boot.
        history = []
        for actor, person in study["actors"].items():
            changes = []
            number = None
            for f in frames:
                n = f["people"][actor]["bandages"]
                if number != n:
                    changes.append([f["ms"], n])
                    number = n
            history.append(dict(actor=actor, bandages=changes, treatment=treatment(actor, events),
                                commerce=[x for x in person["paid"] if x[0] == b["index"] and
                                          x[3] in fabrics.union({"Scissors", "SewingKit"})]))
        output = [row(made, v) for v in events if v[1] == "made" and v[4] in fabrics]
        inputs_seen = [row(inputs, v) for v in events if v[1] == "input" and v[5] in fabrics]
        recipes = [row(recipe, v) for v in events if v[1] == "recipe" and v[4] == "Bandana"]
        changes = [row(shelf, v) for v in events if v[1] == "shelf" and v[7] == "Cloth"]
        result.append(dict(boot=b["index"], save=b["save"], notices=sales, history=history,
                           trades=medical["trades"], made=output, ingredients=inputs_seen,
                           bandanas=recipes, shelves=changes, closing=last))
    return result


def controls():
    # Seconds measured in the notice clock. Exercise exact boundaries, elapsed expiry and a cut.
    base = 640000000000000000
    checks = 0
    for age, end, expected, why in (
            (21, None, 0, "restart"), (60, None, 0, "restart"), (70, None, 10, "restart"),
            (299, "terms", 239, "terms"), (311, "expired", 240, "expired"),
            (65, "withdrawn", 5, "withdrawn"), (12, "absent", 0, "absent")):
        def line(t, stage):
            return list(map(str, (t*1000, "listing", 5, base, base+300*tick, base+t*tick, 9,
                                  "Bandage", 10, 11, False, stage, 0)))
        events = [line(0, "published"), line(min(298, age-1), "current")]
        if end:
            events.append(line(age, end))
        rec = dict(start=row(listing, events[0]), states=Counter(v[11] for v in events),
                   settled=False, firstLoss=(end, age) if end else None, close=None, contacts=[],
                   end="restart", possibleSecondsAfterMinute=expected, announced=True)
        result = exposure(rec, events, [dict(utc=base+age*tick, people={})])
        assert result["maximumAfterMinute"] == expected and result["outcome"] == why
        assert result["observedAgeBeyondMinute"] <= expected
        checks += 1
    return checks


if __name__ == "__main__":
    assert controls() == 7
    for path in sys.argv[1:]:
        print(json.dumps(run(read(path)), indent=2))
