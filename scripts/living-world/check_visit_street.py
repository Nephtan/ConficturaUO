"""Reconcile public player priority, the competing bill and both cold possessions."""
import contextlib
import copy
import io
import sys

from check_scale import read
from check_visit import unique
from check_visit_market import client_records, second
from iron_inputs import INPUT_LOGIC
from visit_street import check_boot

entry = "2c7fcca5716d2473a9c2f53a080f4e1739f98b50ec3f7f1373910835d3498ed4"
menu = "b4f304288b38e57493962ae829c4ca68a9e88845cf4728e6cf0d6384d148140f"
personal = "77d901e5be48b2d248cfab273400dd2f693183db74a0222c3185464c721d1c0c"


def events(boot):
    check_boot(boot)
    return [line.split("\t") for line in boot["street"]]


def one(rows, name):
    found, = [r[1:] for r in rows if r[0] == name]
    return found


def chronology(rows, i, people, visit):
    player, seller, smith, _ = people
    posting = one(rows, "post")
    opened, stack, quantity, price = posting
    assert (quantity, price) == ("8", "2")
    contact = [r for r in rows if r[0] in {"menu", "review", "reply", "market"}]
    sequence = [("market", "posted", seller), ("menu", "0", player), ("review", "0", player)]
    if i:
        sequence += [("market", "settled", smith), ("reply", "1", player), ("reply", "-2", player)]
    else:
        sequence += [("reply", "1", player), ("market", "human-bought", seller)]
    assert [tuple(r[:3]) for r in contact] == sequence
    assert all(r[3:-1] == [seller] + posting for r in contact)
    times = [int(r[-1]) for r in contact]
    start = int(opened)
    assert unique(visit, "login")["utc"] < start <= min(times) <= max(times) < unique(visit, "disconnect")["utc"]
    assert times == sorted(times) and times[2] < start + 60*second and times[-1] < start + 300*second
    decisions = [r for r in rows if r[0] == "order"]
    assert all(r[5:7] == posting[:2] for r in decisions)
    wait = decisions[0]
    assert wait[8:] == ["2"] and start <= int(wait[3]) <= int(wait[4]) < times[1]
    assert int(wait[3]) + 5*second <= int(wait[7])
    receipts = [r for r in rows if r[:2] == ["bill", "paid"] and r[6] == stack]
    paid = int(receipts[0][-1])
    assert len(receipts) == i+1 and all(int(r[-1]) == paid for r in receipts)
    if i:
        answer = decisions[1]
        assert answer[8:] == ["3"] and int(wait[7]) < int(answer[3])
        assert start + 60*second <= int(answer[3]) <= paid <= times[3] <= int(answer[4]) <= times[4]
    else:
        assert times[3] <= paid <= times[4] < start + 60*second
    print("listing", stack, "review/payment/response ages",
          [(t-start)/second for t in (times[2], paid, times[3+i])])
    return stack, paid


def state(rows, cut):
    group = [r for r in rows if r[0] in {"snapshot", "stock", "bill", "shelf"} and r[1] == cut]
    assert len([r for r in group if r[0] == "snapshot"]) == 3
    return sorted((r[0], *r[2:-1 if r[0] == "snapshot" else None]) for r in group)


def verify(data):
    boots = data["boots"]
    assert data["head"] == data["source"] and data["probes"]["VisitStreet"] == data["streetVisit"]["LWVisitStreet"][1] == entry
    assert data["streetVisit"]["StreetTradeMenu"][1] == menu
    assert data["probes"]["IronInputs"] == data["ironInputs"]["logic"] == INPUT_LOGIC
    assert data["probes"]["IronAsk"] == data["ironAsk"]["methods"] == personal
    logs = [events(b) for b in boots]
    a, b, c = logs
    people = one(a, "actors")
    player, seller, smith, shop = people
    assert len(set(people)) == 4 and people == one(b, "actors") == one(c, "actors")
    assert not any(r[0] in {"menu", "review", "reply", "order", "market", "post"} for r in c)
    histories, samples = client_records(data, street=(int(seller), int(smith)))
    assert all(all(s["actor"] == int(player) for s in sample) for sample in samples)
    first, t1 = chronology(a, 0, people, histories[0])
    other, t2 = chronology(b, 1, people, histories[1])
    assert t2 > t1
    base = state(a, "before")
    # Rebuild the expected states from starting property, the two actual tool bills
    # and the settled times. Every cut must match, including the stale button.
    held, = [r[2] for r in base if r[:2] == ("stock", smith)]
    shovel, tongs = [next(r[3] for r in a if r[:3] == ["gear", owner, kind])
                     for owner, kind in [(seller, "Shovel"), (smith, "Tongs")]]
    assert len({shovel, tongs, held, first, other}) == 5
    gear = [r for r in a if r[0] == "gear"]
    assert sorted(gear) == sorted([["gear", seller, "Shovel", shovel, "37", "12", "988"],
                                   ["gear", smith, "Tongs", tongs, "48", "13", "987"]])
    assert not any(r[0] == "gear" for r in b+c)
    bills = [r for r in base if r[0] == "bill"]
    assert sorted(r[:-1] for r in bills) == sorted([
        ("bill", owner, "Grant", "Settled", "0", "0", "1", "1000", "0") for owner in (seller, smith)] + [
        ("bill", seller, "Purchase", "Settled", shop, shovel, "1", "12", "0"),
        ("bill", smith, "Purchase", "Settled", shop, tongs, "1", "13", "0")])
    assert all(int(r[-1]) < int(one(a, "post")[0]) for r in bills)
    stamp, = {r[5] for r in base if r[0] == "shelf"}
    _, _, gold, _ = next(v for v in samples[0][0]["children"].values() if v[1] == "Gold")
    assert gold >= 2

    def expected(stage):
        equipped, paid, competed = stage >= 0, stage >= 1, stage >= 2
        pack = [("snapshot", player, str(gold-2*paid), "0", str(8*paid), "2999", "1030", "0", "0"),
                ("snapshot", seller, str(988*equipped+2*max(0, stage)), "0", str(16*equipped-8*max(0, stage)),
                 "3000", "1029", "0", str(2*equipped+max(0, stage))),
                ("snapshot", smith, str(987*equipped-2*competed), "0", str(2*equipped+8*competed),
                 "2998", "1029", "0", str(2*equipped+competed))]
        for kind, units, cost in [("Shovel", 4-equipped, 12), ("Tongs", 4-equipped, 13), ("IronIngot", 16, 5)]:
            pack.append(("shelf", shop, kind, str(units), str(cost), stamp, "2998", "1031", "0"))
        if equipped:
            pack.extend(bills)
            pack.extend([("stock", player if paid else seller, first, "8", "True", "-" if paid else "Smelt",
                          "-1" if paid else "0"),
                         ("stock", smith if competed else seller, other, "8", "True", "Listing" if competed else "Smelt",
                          "2" if competed else "0"),
                         ("stock", smith, held, "2", "True", "Smelt", "0")])
        if paid:
            pack.append(("bill", seller, "Sale", "Settled", player, first, "8", "2", "0", str(t1)))
        if competed:
            pack.extend([("bill", seller, "Sale", "Settled", smith, other, "8", "2", "0", str(t2)),
                         ("bill", smith, "Listing", "Settled", seller, other, "8", "2", "0", str(t2))])
        return sorted(pack)

    schedule = [{-1: "arrival", 0: "before waiting confirm", 1: "paid disconnect end saved"},
                {1: "loaded login before waiting", 2: "paid answered confirm stale disconnect end saved"},
                {2: "loaded end"}]
    for log, stages in zip(logs, schedule):
        cuts = [r[1] for r in log if r[0] == "snapshot" and r[2] == player]
        assert cuts == " ".join(stages.values()).split()
        stamps = [int(r[-1]) for r in log if r[0] == "snapshot"]
        assert stamps == sorted(stamps)
        for stage, names in stages.items():
            for cut in names.split():
                assert state(log, cut) == expected(stage), cut

    # Player property has a second, independent observer. Include every nested item.
    origin = samples[0][0]
    end = dict(origin["children"])
    coins, = [k for k, v in end.items() if v[1] == "Gold"]
    assert end[coins] == (origin["pack"], "Gold", gold, 0) and int(first) not in end
    end[coins] = (origin["pack"], "Gold", gold-2, 0)
    end[int(first)] = (origin["pack"], "IronIngot", 8, 0)
    for sample in samples:
        for cut in sample:
            assert cut["pack"] == origin["pack"]
            assert cut["children"] == (origin["children"] if cut["utc"] < t1 else end)
    print("client cuts", list(map(len, samples)), "cash", gold, gold-2, "end lots", first, other, held)


def controls(data):
    def reject(i, start, field, change):
        wrong = copy.deepcopy(data)
        rows = wrong["boots"][i]["street"]
        pos = next(n for n, row in enumerate(rows) if row.startswith(start + "\t"))
        cols = rows[pos].split("\t")
        if change == "again":
            rows.insert(pos, rows[pos])
        elif change == "omit":
            rows.pop(pos)
        else:
            cols[field] = str(int(cols[field])+1) if change == "+" else change
            rows[pos] = "\t".join(cols)
        with contextlib.redirect_stdout(io.StringIO()):
            try:
                verify(wrong)
            except (ValueError, RuntimeError, AssertionError):
                return
        raise AssertionError((i, start, field, change))

    for i in (0, 1):
        reject(i, "mode", 4, "False")
        reject(i, "market\tposted", 5, "+")
        reject(i, "review", 7, "+")
        reject(i, "menu", 0, "omit")
        reject(i, "order\twait", 7, "0")
        reject(i, "snapshot\tsaved", 3, "+")
        reject(i, "bill\tpaid", 0, "again")
        reject(i, "shelf\tsaved", 6, "+")
        reject(i+1, "stock\tloaded", 4, "+")
    reject(1, "order\tanswer", 3, one(events(data["boots"][1]), "post")[0])
    reject(1, "reply\t-2", 0, "omit")
    reject(1, "snapshot\tstale", 3, "+")
    reject(1, "market\tsettled", 0, "again")
    reject(2, "stock\tend", 5, "False")
    print("rejected 23 negative controls")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions")
    witness = read(sys.argv[-1])
    verify(witness)
    if "--controls" in sys.argv:
        controls(witness)
