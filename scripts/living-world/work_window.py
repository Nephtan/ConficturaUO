"""Compare immediate and later cold service, preserving time, receipt identity and earned costs."""
from collections import Counter
from pathlib import Path
import time
from xml.etree import ElementTree as XML


TICKS = 10**7
WINDOW = 7200*TICKS
KINDS = {"Grant", "Practice", "Training", "Sale", "Listing", "Purchase", "Deposit", "Withdrawal",
         "Recovery", "Meal", "Spoils", "Expedition", "Deed"}


def records_tickets(options):
    return any(options.get(key) for key in ("return_window", "pack_iron", "value_smelt", "defer_sale", "paid_unit"))


def profile(path, sequence):
    """Only the four synthetic profiles. Never export profile IDs, names, memories or accounts."""
    root = XML.parse(path).getroot()
    assert root.tag == "ResidentState" and int(root.findtext("Sequence")) == sequence
    saved = int(root.findtext("SavedUtc"))
    people, keys, seen = {}, {}, set()
    for person in root.find("People"):
        actor, role = person.findtext("Serial"), person.findtext("Request")
        assert int(actor) > 0 and actor not in people and role not in seen
        assert role in ("lw-0", "lw-1", "lw-2", "lw-3") and person.findtext("Retired") == "false"
        seen.add(role)
        base = person.findtext("Id")
        assert base and base not in keys.values()
        keys[actor] = base
        starts = [int(x.text) for x in person.find("WorkStarts")]
        assert len(starts) <= 12 and sorted(starts) == starts and all(0 < x <= saved for x in starts)
        live = []
        for r in person.find("Transactions"):
            ticket = int(r.findtext("Id").split("/")[-1])
            assert r.findtext("Id") == base + "/" + str(ticket) and r.findtext("State") == "Settled"
            kind = r.findtext("Kind")
            assert kind in KINDS and not r.findtext("BookedAt")
            live.append([ticket, kind, *(int(r.findtext(k)) for k in
                        ("Counterparty", "Item", "Quantity", "Gold", "Tax", "CreatedUtc"))])
        people[actor] = dict(request=role, starts=starts, live=live, total={})
    assert len(people) == 4
    for total in root.find("Ledger"):
        actor, kind = total.findtext("Counterparty"), total.findtext("Kind")
        assert total.findtext("State") == "Total" and total.findtext("Id") == keys[actor] + "/" + kind
        assert kind in KINDS - {"Grant"} and kind not in people[actor]["total"]
        people[actor]["total"][kind] = [int(total.findtext(k)) for k in ("Quantity", "Gold", "Tax", "CreatedUtc", "Item")]
    return dict(sequence=sequence, saved=saved, people=people)


def archive(receipts):
    result = {}
    for _, kind, host, item, units, gold, tax, utc in receipts:
        assert kind in KINDS - {"Grant"}
        line = result.setdefault(kind, [0]*5)
        line[0] += 1  # Number of receipts, distinct from the quantity of goods on a receipt.
        line[1] += gold
        line[2] += tax
        line[3] = utc
        if kind == "Deed":
            line[4] = item
    return result


def extend(history, person, saved, cut=0):
    """Reconstruct absolute ticket order. An active index can move or be reused on the same visit."""
    old = sum(v[0] for v in person["total"].values())
    assert 0 <= old <= max(0, len(history)-1)
    past = history[1:old+1]
    assert archive(past) == person["total"] and all(t[-1] <= max(cut, saved-WINDOW) for t in past)
    live = person["live"]
    assert len(live) <= 65 and (live or not history)
    for i, line in enumerate(live):
        ticket, kind, host, item, units, gold, tax, utc = line
        assert ticket == (1 if i == 0 else old+i+1) and (i == 0) == (kind == "Grant")
        assert kind in KINDS and units > 0 and 0 <= tax <= gold and gold > 0 and 0 < utc <= saved
        if ticket <= len(history):
            assert line == history[ticket-1]
        else:
            assert ticket == len(history)+1 and (not history or history[-1][-1] <= utc)
            history.append(line)
    assert len(history) == old + len(live)


def controls(cuts):
    history = []
    for i, cut in enumerate(cuts, 1):
        assert cut["sequence"] == i
        smith = cut["people"]["72"]
        extend(history, smith, cut["saved"])
        assert smith["starts"] == cuts[0]["people"]["72"]["starts"] and len(smith["starts"]) == 12
    assert [x[0] for x in history] == [1, 2, 3, 4]
    assert [x[5] for x in history] == [1000, 13, 60, 5]
    assert [c["people"]["72"]["live"][1][0] for c in cuts] == [2, 3, 4]
    assert cuts[2]["people"]["72"]["total"]["Training"][0] == 1 and history[2][4] == 12


def capture(lab, boot):
    pair = boot["pair"]
    assert lab.verify_pair() == pair
    folder = lab.safe(lab.stage / "ShardfolkState")
    key, digest = lab.safe(folder / "HEAD").read_text("utf-8-sig").split()
    assert digest == pair["manifest"]
    path = lab.safe(folder / key / "profiles.xml")
    cut = profile(path, pair["sequence"])
    cut.update(digest=lab.sha(path), manifest=digest, reader=lab.sha(Path(__file__)))
    assert lab.verify_pair() == pair
    boot["book"] = cut


def fingerprints(lines):
    return {(i, line[1], "Settled", *map(str, line[2:])) for i, line in enumerate(lines)}


def retained_starts(rows, actor, before, after, opening, end, smith, cut=0):
    # CraftWork removes expired starts only when another craft actually begins.
    assert 0 <= cut < opening <= end < opening+WINDOW
    assert len(before) <= 12 and sorted(before) == before and all(0 < t < opening for t in before)
    assert len(after) <= 12 and sorted(after) == after
    new = [t for t in after if t >= opening]
    retained = list(before)
    for stamp in new:
        assert stamp <= end
        retained = [t for t in retained if t > max(cut, stamp-WINDOW)]
        assert len(retained) < 12
        retained.append(stamp)
    assert retained == after
    if not smith:
        return
    # A try precedes CreateItem and can be refused. A saved start must fit a real try.
    remaining = list(new)
    lo, tries, acknowledged = opening, 0, 0
    for v in rows:
        if v[1] == "stamp":
            hi = int(v[3])
            assert hi >= lo
            while remaining and remaining[0] <= hi and tries:
                assert lo <= remaining.pop(0)
                tries -= 1
            lo, tries = hi, 0
        elif v[1:3] == ["recipe", actor]:
            if v[3] == "try":
                tries += 1
            elif v[3] in ("end", "interrupted"):
                acknowledged += 1
    assert not remaining and acknowledged <= len(new)


def rotation(rows, prior, people, history):
    """Rebuild each observed list, including intermediate positions during natural folds."""
    cuts = []
    for r in rows:
        if r[1] == "stamp":
            cuts.append((int(r[3]), r[2], {}))
        elif r[1] == "state":
            assert r[2] in history and cuts and r[3] == cuts[-1][1] and r[2] not in cuts[-1][2]
            cuts[-1][2][r[2]] = (int(r[-2]), [])
        elif r[1] == "bill":
            assert r[2] in history and cuts and r[2] in cuts[-1][2]
            cuts[-1][2][r[2]][1].append((int(r[3]), *r[4:]))
    assert len(cuts) >= 2 and cuts[0][1] == "opening" and cuts[-1][1] == "end"
    seen = {actor: set() for actor in history}
    removed = {actor: sum(v[0] for v in p["total"].values()) for actor, p in prior.items()}
    issued = {actor: removed[actor] + len(p["live"]) for actor, p in prior.items()}
    last = earliest = 0
    for j, (utc, _, census) in enumerate(cuts):
        assert utc >= last and census.keys() == history.keys()
        latest = utc - WINDOW
        for actor, entries in history.items():
            count, observed = census[actor]
            n = issued[actor]
            assert n and entries[0][1] == "Grant" and count > 0
            # New tickets remain live throughout this short boot. At equal
            # clock readings, distinguish them by their first actual report.
            while n < len(entries):
                line = entries[n]
                if line[-1] > utc:
                    break
                if line[-1] == utc and not any(r[1:] == (line[1], "Settled", *map(str, line[2:]))
                                              for r in observed):
                    break
                n += 1
            folded = n - count
            assert removed[actor] <= folded < n, "Invalid archived count"
            if n > issued[actor]:
                earliest = max(earliest, entries[n - 1][-1] - WINDOW)
            if folded:
                earliest = max(earliest, entries[folded][-1])
            if folded > removed[actor]:
                earliest = max(earliest, last - WINDOW)
            if folded + 1 < n:
                latest = min(latest, entries[folded + 1][-1] - 1)
            current = entries[:1] + entries[1 + folded:n]
            if not j:
                assert current == prior[actor]["live"]
            if j == len(cuts) - 1:
                assert current == people[actor]["live"] and n == len(entries)
            # LastState emits each exact actor / index / receipt only once.
            expected = fingerprints(current)
            assert sorted(expected - seen[actor]) == observed, "Incomplete ledger image"
            seen[actor].update(expected)
            removed[actor], issued[actor] = folded, n
        # TradeBook.Allows folds every nonempty profile at the same cutoff.
        # Eligibility alone need not remove a row until such a call occurs.
        assert earliest <= latest, "No common retention cutoff"
        last = utc
    return {a: len(s - (fingerprints(prior[a]["live"]) | fingerprints(people[a]["live"])))
            for a, s in seen.items()}


def replay(path):
    """Verify every saved prefix, including grants and earlier payments that left the active list."""
    from work_pair import frames
    from cold_gap import cut_for
    history, numbers, prior = {}, {}, {}
    gap = 0
    for i, boot in enumerate(path):
        # The controlled gap is longer than the entire retention interval. Only
        # entries present at G3 count as earlier. Their dates never move.
        effective = cut_for(boot)
        if effective or gap:
            assert 3 <= i <= 4 and effective == path[2]["book"]["saved"]
            assert (i==3 and gap==0) or gap==effective
            gap = effective
        cut = boot["book"]
        assert boot["save"] and boot["pair"]["manifest"] == cut["manifest"]
        assert cut["sequence"] == i+1 == boot["pair"]["sequence"]
        first, last = frames(boot)
        start, end = first["utc"], last["utc"]
        assert 0 < start < end <= cut["saved"] and cut["saved"]-start < WINDOW
        if i:
            assert start > path[i-1]["book"]["saved"] and cut["reader"] == path[i-1]["book"]["reader"]
        rows = [r.split("\t") for r in boot["town"]]
        assert len(cut["people"]) == 4 and set(cut["people"]) == set(map(str, first["people"]))
        rolling = False
        for actor, p in cut["people"].items():
            old = prior[actor] if i else dict(live=[], total={}, starts=[])
            a, b = first["people"][int(actor)], last["people"][int(actor)]
            assert a["request"] == b["request"] == p["request"] and (not i or old["request"] == p["request"])
            assert a["receipts"] == len(old["live"]) and b["receipts"] == len(p["live"])
            retained_starts(rows, actor, old["starts"], p["starts"], start, end, a["specialty"] == "Blacksmith", gap)
            entries = history.setdefault(actor, [])
            known = len(entries)
            assert sum(r[0] for r in old["total"].values()) <= sum(r[0] for r in p["total"].values())
            extend(entries, p, cut["saved"], gap)
            for line in entries[known:]:
                assert start <= line[-1] <= end
                key = (actor, line[1], "Settled", *map(str, line[2:]))
                assert key not in numbers, "Ambiguous receipt"
                numbers[key] = line[0]
            # Only a natural fold can have successive intermediate positions.
            if i and not gap and old["total"] != p["total"]:
                rolling = True
                continue
            actual = Counter((int(v[3]), *v[4:]) for v in rows if v[1:3] == ["bill", actor])
            assert actual == Counter(fingerprints(old["live"]) | fingerprints(p["live"])), "Incomplete ledger image"
        if rolling:
            rotation(rows, prior, cut["people"], history)
        prior = cut["people"]
    return numbers


def opportunity(prefix):
    """Decide on the shared cut only. Never screen on profitable cash or on the immediate arm."""
    from work_pair import frames
    assert len(prefix) == 3
    replay(prefix)
    last = prefix[-1]
    end = frames(last)[1]
    (worker, smith), = [(int(k), p) for k, p in last["book"]["people"].items() if p["request"] == "lw-1"]
    miner, = [k for k, p in end["people"].items() if p["request"] == "lw-0"]
    assert end["people"][worker]["specialty"] == "Blacksmith" and end["people"][miner]["job"] == "Miner"
    starts = [t for t in smith["starts"] if t > end["utc"]-WINDOW]
    unsold = {k: int(x[4]) for k, x in end["lots"].items() if int(x[0]) == miner and
              x[2:4] == ("Server.Items.IronIngot", "Smelt") and x[4] == x[6] and x[7:] == ("True", "False")}
    seen = set()
    for b in prefix:
        for s in b["town"]:
            v = s.split("\t")
            if v[1:3] == ["listing", str(miner)] and v[7] == "IronIngot" and v[11] == "published":
                seen.add((int(v[6]), int(v[8])))
            if v[1:3] == ["made", str(miner)] and v[4] == "IronIngot":
                seen = {x for x in seen if x[0] != int(v[3])}
    held = [list(p) for p in sorted(unsold.items()) if p in seen]
    return dict(smith=worker, miner=miner, starts=len(starts), held=held,
                firstRelease=starts[0]+WINDOW if starts else None, eligible=bool(len(starts) == 12 and held))


def snapshot(lab):
    # Cross-check clock readings. A suspended host or adjusted wall clock cannot shorten the interval.
    awake = lab.awake_ms()
    lab.require(awake is not None, "Missing host clock")
    return [621355968000000000 + time.time_ns()//100, time.monotonic_ns()//1000000, awake]


def elapsed(first, now):
    times = [(now[0]-first[0])//10000, now[1]-first[1], now[2]-first[2]]
    assert min(times) >= 0 and max(times)-min(times) <= 3000 and max(times) <= 7230000, "Host clock gap"
    return min(times)


def closed_control(meta):
    from work_pair import arm_path
    from check_cycle import mining
    from check_work_pair import audit_path
    from check_trade_audit import audit
    from ore_banks import bank_cuts
    arm, = meta["workPair"]["arms"]
    assert arm["name"] == "control" and "end" in arm
    trial = arm_path(meta, arm)
    assert not mining(trial)["gaps"] and not audit_path(trial)["gaps"] and not audit(trial)["unplaced"]
    bank_cuts(trial)
    hold = meta["window"]
    assert opportunity(meta["boots"][:3]) == hold["basis"] and hold["basis"]["eligible"]
    return hold


def verified_parent(lab, meta, origin):
    from matched import stage_files
    lab.require(lab.verify_pair() == origin.pair and stage_files(lab) == origin.hashes,
                "Changed parent before return")
    lab.require(lab.sha(Path(__file__)) == meta["boots"][2]["book"]["reader"] and
                lab.git("rev-parse", "HEAD") == meta["source"], "Changed candidate before return")


def wait(lab, meta, origin, used):
    assert not meta["args"].get("prepared_window")
    hold = closed_control(meta)
    print("Service closed. Holding verified generation 3 until two real hours after the cut.", flush=True)
    while True:
        lab.require(not lab.safe(lab.stage / "halt-window").exists(), "Requested pause")
        lab.headroom()
        lab.space()
        sample = snapshot(lab)
        elapsed_ms = elapsed(hold["anchor"], sample)
        hold["samples"].append(sample)
        if elapsed_ms >= 7201000:
            break
        time.sleep(min(10, (7201000-elapsed_ms)/1000))
    lab.continuation_room(used)
    lab.require(check_gap(meta), "Missing window exposure")
    verified_parent(lab, meta, origin)
    print("Verified frozen parent, clocks and reserve. Returning to ordinary service.", flush=True)


def check_gap(data):
    assert not data["args"].get("prepared_window")
    prefix, hold = data["boots"][:3], data["window"]
    assert opportunity(prefix) == hold["basis"]
    anchor = hold["anchor"]
    saved = prefix[-1]["book"]["saved"]
    assert saved <= anchor[0] <= saved+90*TICKS
    enabled = hold["basis"]["eligible"]
    stamps = hold["samples"]
    if not enabled:
        assert not stamps
    previous = 0
    for sample in stamps:
        now = elapsed(anchor, sample)
        assert previous <= now and (now-previous <= 30000 if previous else 960000 <= now <= 1600000)
        previous = now
    if data["success"] and enabled:
        assert previous >= 7201000
    for arm in data["workPair"]["arms"]:
        if not arm["indices"] or arm["indices"][0] >= len(data["boots"]):
            continue
        b = data["boots"][arm["indices"][0]]
        if not b.get("book"):
            assert not data["success"]
            continue
        opening, = [int(t.split("\t")[-1]) for t in b["town"] if "\tstamp\topening\t" in t]
        if arm["name"] == "elapsed":
            assert enabled and previous >= 7201000 and saved + WINDOW < opening <= stamps[-1][0]+180*TICKS
        else:
            assert arm["name"] == "control" and saved < opening < saved+180*TICKS
            assert not enabled or opening < hold["basis"]["firstRelease"]
    return enabled
