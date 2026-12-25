"""Public iron and log opportunities. A quote, a nearby buyer and a settlement are separate events."""
from collections import Counter
import json
import sys
from check_scale import read, row
from check_chain import cash, direct, moves

listing = "ms tag owner opened expires clock item product units gold buying stage buyer".split()
contact = "ms tag buyer owner opened clock stage funds product units gold".split()
market = "ms tag actor stage owner buying units gold product item".split()
batch = "ms tag buyer product units gold buyers recipe preferred".split()
material = {"IronIngot", "Log"}


def book(boot, products=material):
    records = [r.split("\t") for r in boot.get("town", ())]
    sales = []
    checks = {}
    pending = {}
    end_ms = None
    end_clock = None
    for ordinal, data in enumerate(records):
        tag = data[1]
        if tag == "flush":
            assert data[2] == "0"
            end_ms = int(data[0])
        elif tag == "stamp":
            end_clock = int(data[3])
        elif tag == "listing":
            item = row(listing, data)
            if item["product"] not in products or item["buying"] != "False":
                continue
            key = item["owner"], item["opened"]
            if item["stage"] == "published":
                assert key not in checks and item["expires"] - item["opened"] == 300*10**7
                r = dict(boot=boot["index"], owner=item["owner"], item=item["item"], product=item["product"],
                         units=item["units"], gold=item["gold"], posted=item["ms"],
                         opened=item["opened"], expires=item["expires"], events=[], market=[], deals=[])
                checks[key] = r
                sales.append(r)
            r = checks[key]
            assert all(item[k] == r[k] for k in ("owner", "item", "gold", "product", "units", "opened", "expires"))
            r["events"].append(item)
        elif tag == "contact":
            event = row(contact, data)
            if event["product"] in products:
                key = event["owner"], event["opened"]
                r = checks[key]
                assert all(event[k] == r[k] for k in ("owner", "opened", "product", "units", "gold"))
                r["events"].append(event)
                if event["stage"] == "compare":
                    assert event["buyer"] not in pending
                    pending[event["buyer"]] = event
        elif tag == "batch":
            result = row(batch, data)
            if result["product"] in products:
                start = pending.pop(result["buyer"])
                assert result["ms"] >= start["ms"]
                assert all(result[k] == start[k] for k in ("buyer", "product", "units", "gold"))
                assert result["preferred"] in ("True", "False")
                assert result["recipe"] != "-" or result["preferred"] == "False"
                start["batch"] = result
        elif tag == "market":
            event = row(market, data)
            if event["buying"] != "False" or event["product"] not in products:
                continue
            if event["stage"] == "posted" and not checks:
                r = dict(boot=boot["index"], **{k: event[k] for k in ("owner", "item", "product", "units", "gold")},
                         posted=event["ms"], opened=None, expires=None, events=[], market=[], deals=[])
                sales.append(r)
            found = next((r for r in reversed(sales) if r["item"] == event["item"] and
                          r["owner"] == event["owner"]), None)
            assert found and all(event[k] == found[k] for k in ("units", "gold", "product"))
            if event["stage"] == "posted":
                assert "announcement" not in found and event["ms"] >= found["posted"]
                found["announcement"] = ordinal
                found["announcedMs"] = event["ms"]
            found["market"].append(event)
        elif tag == "direct":
            event = row(direct, data)
            if event["product"] in products:
                r = next(x for x in reversed(sales) if x["item"] == event["item"] and
                         x["owner"] == event["seller"])
                assert all(event[k] == r[k] for k in ("product", "gold", "units"))
                r["deals"].append(event)
    if sales:
        assert end_ms is not None
    assert not pending or boot.get("forced")
    return sales, end_ms, end_clock


def outcome(r, end_ms, end_clock, interrupted=False):
    stages = Counter(x["stage"] for x in r["events"])
    native = r["opened"] is not None
    paid = [v for v in r["deals"] if v["phase"] == "paid"]
    settled = [v for v in r["market"] if v["stage"] == "settled"]
    assert len(settled) <= 1 and len(paid) <= 1
    if paid:
        receipt = paid[0]
        assert receipt["bought"] == "True" and receipt["sold"] == "False"
        assert settled and settled[0]["actor"] == receipt["buyer"]
    if native and not interrupted:
        assert bool(paid) == bool(settled)
    first_closed = next((x for x in r["events"] if x["stage"] in
                         ("terms", "absent", "withdrawn", "expired", "unlisted")), None)
    if paid or settled:
        final = (paid or settled)[0]
        close = final["ms"]
        reason = "settled"
    elif first_closed:
        close, reason = first_closed["ms"], first_closed["stage"]
    else:
        close = end_ms
        reason = "interrupted" if interrupted else "restartOrCutoff"
    observed = close - r["posted"]
    assert observed >= 0
    # The lab clock is monotone. Eligibility uses the server's wall clock.
    span = observed
    if native:
        closure = next((x for x in r["events"] if x["stage"] == "withdrawn"), None)
        cutoff = (first_closed or closure or {}).get("clock", end_clock)
        if cutoff is not None:
            span = max(0, (cutoff-r["opened"])/10000)
    possible = max(0, min(300000, span)-60000)
    eligible = [x for x in r["events"] if 600000000 <= x["clock"]-r["opened"] < 3000000000]
    assert stages["mature"] == sum(x["stage"] == "mature" for x in eligible)
    if settled:
        if native:
            assert stages["qualified"] and stages["mature"] and any(x["stage"] == "qualified" for x in eligible)
        else:
            assert observed >= 60000
    if native:
        assert stages["published"] == 1 and stages["withdrawn"] <= 1
    buyers = sorted({x["buyer"] for x in eligible if x["stage"] == "qualified"} |
                    {x["actor"] for x in settled})
    probes = [dict(x, elapsedMs=round((x["clock"]-r["opened"])/10000, 3),
                   inWindow=600000000 <= x["clock"]-r["opened"] < 3000000000)
              for x in r["events"] if x["stage"] == "compare" or x["stage"].startswith("deny-")]
    contacts = [(x["ms"], x["buyer"], x["stage"], x.get("funds"),
                 round((x["clock"]-r["opened"])/10000, 3)) for x in r["events"]
                if x["buyer"] and x["stage"] in ("answer", "together", "benefit", "access", "noaccess",
                                                  "qualified", "refused", "order", "noorder")]
    return dict(boot=r["boot"], owner=r["owner"], item=r["item"], product=r["product"], units=r["units"],
                announcement=r.get("announcement"), announcedMs=r.get("announcedMs"), openedUtc=r["opened"],
                gold=r["gold"], postedMs=r["posted"], closedMs=close, observedMs=observed, end=reason,
                lifecycleObserved=native, eligibleCeilingMs=round(possible, 3),
                confirmedContinuousMs=0 if not possible else None, qualifiedOrPaid=buyers,
                qualifyingChecks=[(x["ms"], x["buyer"]) for x in eligible if x["stage"] == "qualified"],
                contacts=contacts if native else None,
                orderChecks=probes or None, currentAfterProtection=sum(x["stage"] == "current" for x in eligible),
                counts=dict(stages), residentWindowChecks=dict(Counter(x["stage"] for x in eligible)),
                knownExpiry=bool(stages["expired"]) if native else None,
                eligibleTimeCensored=not possible and not settled and reason in ("restartOrCutoff", "interrupted"),
                settlementObserved=bool(settled), transferHook=bool(paid))


def examine(data):
    assert data["args"]["probe"] == "Town"
    for b in data["boots"]:
        sales, end, clock = book(b)
        for r in sales:
            result = outcome(r, end, clock, bool(b.get("forced")))
            # Record actual later sales distinctly. A different time or buyer cannot be projected back.
            later = []
            for other in data["boots"][b["index"]:]:
                rows = [s.split("\t") for s in other.get("town", [])]
                bugs = []
                for x, success, delta, room, size in moves(rows, bugs):
                    if (success and x["kind"] == "Sale" and x["id"] == result["owner"] and
                            x["item"] == result["item"] and x["product"] == result["product"] and
                            (other["index"] > b["index"] or x["ms"] >= result["postedMs"])):
                        after = next(row(cash, s) for s in rows if s[1:5] == ["cash", str(x["id"]), "after", "Sale"]
                                     and int(s[6]) == x["item"] and int(s[0]) >= x["ms"])
                        later.append(dict(boot=other["index"], paidMs=after["ms"], shop=x["counterparty"],
                                          gold=x["gold"], units=x["units"], shelfDelta=delta if size else None,
                                          room=room if size else None))
            result["laterNPCSales"] = later
            yield result


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        for item in examine(read(filename)):
            print(json.dumps(item, sort_keys=True))
