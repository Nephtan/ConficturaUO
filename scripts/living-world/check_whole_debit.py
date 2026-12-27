"""Prepared whole-order receipts and historical exposure. Never extrapolate a second purchase."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import gzip

from check_cycle import samples
from check_delivery import calendar, rows
from check_iron_lots import fields
from check_mining_orders import ORIGINAL, PREPARED
from check_scale import read
from iron import lines


def prepared(data):
    assert data["head"] == "acc44dcf6bfbdcdd1fd6047cd9d638a508d122a2"
    assert data["data"] == "1cb16a5062c18e140eb8b50713b30c10c0c6489b" and not data["dirty"]
    assert data["ironInputs"]["logic"] == ORIGINAL and data["coldGap"]["LWIronInputs"] == [ORIGINAL, PREPARED]
    assert data["stages"]["WholeChecks.cs"] == "e768e0dd66c86c6d9359ebba85249ee181adf36941e57d82b957ad6ddeb99715"
    cases = ["EightOldFirst", "EightPaidFirst", "EightInterrupted", "DemandReverse"]
    assert data["success"] and data["cases"] == list(data["attempts"]) == cases
    assert data["paidUnit"] == dict.fromkeys(cases, True)
    stamps = set()
    for name, case in data["attempts"].items():
        log = case["output"]
        assert case["exit"] == 0 and case["accepted"] and log[-1] == name + " verified"
        if name == "DemandReverse":
            first, second = [fields(x) for x in log if x.startswith("shield ")]
            assert first["cash"] - first["receipt"] + first["cost"] == 987 and first["cost"] == 9
            assert second["cash"] - second["receipt"] + second["cost"] == first["cash"] and second["cost"] == 10
            assert [second[x] for x in ("oldLeft", "paidLeft", "uses")] == [1, 2, 17]
            continue
        old_first = name == "EightOldFirst"
        interrupted = name == "EightInterrupted"
        opening, hold, payment, pair, debit, *end = map(fields, log[2:-1])
        assert (opening["held"], opening["lot"], opening["price"], opening["plan"]) == (2, 8, 2, "WoodenKiteShield")
        assert opening["gain"] == format(5 - float(Fraction(13, 48)), ".4f")
        assert hold["waits"] == "True" and (hold["seller"], hold["buyer"]) == (988, 987)
        assert hold["n"] == payment["n"] == 8 and int(hold["lot"], 16) == pair["lot"] != pair["own"]
        assert pair["buy"] == pair["sale"] and pair["buy"] not in stamps
        assert (pair["seller"], pair["buyer"]) == (2, 3)
        stamps.add(pair["buy"])
        assert payment["bought"] == "True" and payment["bid"] == 17 and payment["fits"] == "True"
        assert payment["seller"] - hold["seller"] == hold["buyer"] - payment["buyer"] == pair["debit"] == pair["credit"] == 2
        assert debit["starts"] == 1 and debit["paidFirst"] == str(not (old_first or interrupted))
        if interrupted:
            assert not end and [debit[x] for x in ("own", "paid", "product", "productCost", "uses")] == [2, 8, 0, 0, 48]
            continue
        sale, forecast = end
        assert 8 - debit["paid"] + 2 - debit["own"] == 8 and debit["uses"] == 47
        assert debit["product"] == sale["sold"] and debit["productCost"] == pair["debit"] and not sale["pending"]
        assert sale["left"] == pair["lot" if old_first else "own"] and sale["left"] != sale["sold"]
        assert (debit["paid"], debit["own"], sale["source"]) == ((2, 0, "Listing") if old_first else (0, 2, "Smelt"))
        assert sale["wallet"] - sale["gold"] + pair["debit"] + 13 == 1000 and sale["gold"] in (17, 21)
        assert (forecast["held"], forecast["lot"], forecast["price"]) == (2, 8, 2)
        assert forecast["plan"] == ("-" if old_first else "WoodenKiteShield")
        assert forecast["gain"] == ("0.0000" if old_first else format(5 - 13/47, ".4f"))


def challenge(data):
    cases = {
        "EightPaidFirst": [("source=Smelt", "source=Listing"), ("productCost=2", "productCost=0"),
                           ("wallet=1006", "wallet=1008"), ("debit=2", "debit=8"), ("paid=0", "paid=1"),
                           ("uses=47", "uses=48"), ("buyer=3 ", "buyer=2 "), ("gain=4.7234", "gain=4.7292")],
        "EightOldFirst": [("own=0", "own=2"), ("left=1073741825", "left=1073741826"),
                          ("pending=0", "pending=2"), ("lot=8", "lot=7")],
        "EightInterrupted": [("productCost=0", "productCost=2"), ("starts=1", "starts=0"),
                             ("paid=8", "paid=0"), ("waits=True", "waits=False")],
    }
    for name, changes in cases.items():
        for old, new in changes:
            edited = deepcopy(data)
            log = edited["attempts"][name]["output"]
            k = next(k for k, x in enumerate(log) if old in x)
            log[k] = log[k].replace(old, new, 1)
            try:
                prepared(edited)
            except AssertionError:
                continue
            raise AssertionError((name, old, new))
    print("altered component receipts rejected", sum(map(len, cases.values())))


def opening(frame):
    lots = {k: (int(x[4]), x[3], int(x[5])) for k, x in frame["lots"].items()
            if x[0] == "530" and x[2] == "Server.Items.IronIngot"}
    assert {k: int(x[4]) for k, x in frame["assets"].items() if x[0] == "530" and x[3] == "IronIngot"} == {
        k: t[0] for k, t in lots.items()}
    return lots


def decisions(boot, total):
    # Each physical boot starts at its own custody cut. A number can be reused after a deletion.
    log = rows(boot)
    cuts = list(samples(log))
    stock = opening(cuts[0])
    snapshots = iter(cuts)
    product = None
    for j, x in enumerate(log):
        if x[1] == "stamp":
            cut = next(snapshots)
            assert cut["ms"] == int(x[0]) and opening(cut) == stock
            total["cuts"] += 1
        if x[2] != "530":
            continue
        if x[1] == "direct" and x[5] == "IronIngot" and x[8] == "before":
            made, paid = log[j+1:j+3]
            assert x[3] == "521" and x[1:8] == paid[1:8] and paid[8:11] == ["paid", "True", "False"]
            assert made[1:6] == ["made", "530", *x[4:7]] and made[7:10] == ["Listing", x[7], "True"]
            assert int(x[11])-int(paid[11]) == int(x[7]) == int(paid[12])-int(x[12])
            total["before", sum(t[0] for t in stock.values())] += 1
            total["payments"] += 1
            total["units"] += int(x[6])
            total["gold"] += int(x[7])
        if x[1:4] == ["contact", "530", "521"] and x[8] == "IronIngot" and x[6] in ("order", "noorder"):
            total[x[6]] += 1
            yield x, stock.copy()
        if x[1] == "made":
            if x[4] == "IronIngot":
                assert int(x[3]) not in stock
                stock[int(x[3])] = int(x[5]), x[7], int(x[8])
            elif x[7] in ("Craft", "Sample"):
                product = x
        if x[1] == "recipe":
            after = lines(log, j, 530, x[3])
            if x[3] == "try":
                product = None
                assert after == {k: t[0] for k, t in stock.items()}
            else:
                assert x[3] == "end" and after.keys() <= stock.keys()
                total["ends"] += 1
                assigned = int(x[7]) if product and product[4] == x[4] and product[8] == x[10] else None
                for key, (units, source, pending) in list(stock.items()):
                    if key not in after:
                        del stock[key]
                        continue
                    assert 0 < after[key] <= units
                    stock[key] = after[key], source, 0 if key == assigned and after[key] < units else pending
    assert next(snapshots, None) is None


def history(folder):
    runs, late, ended, modes, total = [], Counter(), Counter(), Counter(), Counter()
    for n in range(145, 244):
        path = folder / ("lw%d.json.gz" % n)
        if not path.exists():
            continue
        data = read(path)
        if data.get("args", {}).get("probe") != "Town" or not any(
                "\tdirect\t" in s and "\tIronIngot\t" in s and "\tpaid\t" in s
                for b in data["boots"] for s in b.get("town", [])):
            continue
        runs.append(n)
        total["stopped"] += int(not data["success"])
        for b in data["boots"]:
            if not b.get("town"):
                continue
            total["boots"] += 1
            postings = set()
            for x, stock in decisions(b, total):
                opened, clock = map(int, x[4:6])
                if (2, "Listing", 0) in stock.values():
                    assert len(stock) == 1 and x[6] == "noorder" and 0 <= clock-opened < 60*10**7
                    postings.add(opened)
                    modes[b.get("paid_unit")] += 1
                elif opened in postings and clock-opened >= 60*10**7:
                    assert clock-opened < 300*10**7
                    late[x[6], sum(t[0] for t in stock.values())] += 1
            if postings:
                closing = [o for o in calendar(b) if o["opened"] in postings]
                assert len(closing) == len(postings)
                for o in closing:
                    assert o["payments"] == int(o["end"] == "settled")
                    ended[o["end"]] += 1
    assert len(runs) == 21 and total["boots"] == 140 and total["stopped"] == 6
    assert [total[k] for k in ("cuts", "ends", "order", "noorder", "payments", "units", "gold")] == [
        8428, 311, 276, 89, 46, 420, 299]
    assert [total["before", n] for n in range(3)] == [39, 6, 1]
    assert modes == {None: 10, False: 1, True: 3}
    assert ended == {"terms": 4, "settled": 4, "restartOrCutoff": 4}
    assert late == {("order", 0): 8, ("noorder", 0): 2, ("noorder", 1): 1}
    print(runs, total, modes, ended, late)


if __name__ == "__main__":
    assert __debug__
    folder = Path("docs/living-world/evidence")
    path = folder / "lw261.json.gz"
    assert sha256(gzip.decompress(path.read_bytes())).hexdigest() == "d72e4f1b4307c6d93d52873fb8b2ebbde939c11f663b2748ba9fcc7eb9a666c9"
    data = read(path)
    prepared(data)
    challenge(data)
    history(folder)
