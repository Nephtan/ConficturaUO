"""Offline CLI guards only. Never enter preflight, touch a fixture or start a server."""
from unittest.mock import patch
import sys

import lab


class Ready(Exception):
    pass


def accepts(*args):
    with patch.object(lab, "preflight", side_effect=Ready), patch.object(sys, "argv", ["lab", "dryargs", *args]):
        try:
            lab.main()
        except Ready:
            return True
        except RuntimeError as error:
            return str(error)
    raise AssertionError("Lost the preflight boundary")


def check():
    checks = 0
    # Nothing from a console except known lifecycle events and numeric fields.
    prefix = "[2026-12-25 10:20:30.123] World.Save "
    trace = "\n".join(prefix+s for s in ("start (omit)", "phase: network flush took 0.01s (elapsed=0.01s, omit)",
        "phase: private took 0.01s (elapsed=0.01s, omit)", "phase: network pause took 0,02s (elapsed=0,03s, omit)",
        "disk write complete (omit)", "complete in 0.40s (omit)", "failed. omit", "other"))
    assert lab.cuts_only(trace) == [["start"], ["network flush", "0.01", "0.01"],
                                    ["network pause", "0,02", "0,03"], ["written"], ["complete"], ["failed"]]
    assert lab.cuts_only("Injected "+prefix+"start (omit)\n"+prefix+"phase: network flush took 0.01s") == []
    assert lab.cuts_only("[December 25 08:01:44.0 AM]: "+prefix+"disk write complete (omit)") == [["written"]]
    print("save marker controls passed")
    for name, seconds, options in (("Dispatch", "28", ()), ("Recovery", "22", ()),
                                   ("Reserve", "8", ()), ("NativeMarket", "45", ("--world", "frozen", "--cold"))):
        for arm in ("native", "recording", "disabled"):
            result = accepts("--probe", name, "--seconds", seconds, "--arm", arm, *options)
            expected = True if name == "Recovery" or arm == "native" else "Unused observer mode"
            assert result == expected, (name, arm, result)
            checks += 1
    for flags in (("--world", "frozen"), ("--cold",), ("--seconds", "9"), ("--overlay", "invalid")):
        assert accepts("--probe", "Reserve", *flags) == "Sterile housing limits"
        checks += 1
    legacy = ("--probe", "Legacy", "--world", "legacy", "--cold", "--periods", "2")
    assert accepts(*legacy) is True
    for flags in (("--world", "empty"), ("--probe", "Reserve"), ("--seconds", "9"),
                  ("--people", "4"), ("--periods", "1"), ("--overlay", "invalid"),
                  ("--cpu", "dual"), ("--arch", "x64"), ("--arm", "recording")):
        assert accepts(*legacy, *flags) is not True
        checks += 1
    checks += 1
    contracts = ("--probe", "Contracts", "--seconds", "12")
    assert accepts(*contracts) is True
    checks += 1
    for flags in (("--world", "frozen"), ("--cold",), ("--people", "1"), ("--slots",), ("--profile",),
                  ("--seconds", "11"), ("--overlay", "invalid"), ("--arch", "x64"), ("--cpu", "dual"),
                  ("--other-reader",), ("--source", "4a549cf5")):
        assert accepts(*contracts, *flags) is not True
        checks += 1
    saved = ("--probe", "ContractSave", "--seconds", "18", "--periods", "2")
    assert accepts(*saved) is not True and accepts(*saved, "--cold") is True
    checks += 2
    for flags in (("--world", "frozen"), ("--periods", "1"), ("--people", "1"), ("--slots",), ("--profile",),
                  ("--seconds", "17"), ("--overlay", "invalid"), ("--arch", "x64"), ("--cpu", "dual"),
                  ("--other-reader",), ("--source", "4a549cf5")):
        assert accepts(*saved, "--cold", *flags) is not True
        checks += 1
    windows = tuple(("--world frozen --cold --probe Town --people 4 --chain --cycle --checkout "
                     "--slots --cpu dual --continuity").split())
    for cuts, length, ready in ((1, 960, False), (2, 480, True), (4, 240, True), (2, 481, False), (4, 239, False)):
        assert (accepts(*windows, "--seconds", str(length), "--periods", str(cuts)) is True) == ready
        checks += 1
    journey = windows + ("--seconds", "480", "--periods", "2", "--journey")
    britain = (*journey, "--district", "14", "--field-trace")
    assert accepts(*journey, "--trade-audit") is True
    assert accepts(*britain, "--trade-audit") is True
    follow = (*journey, "--trade-audit", "--follow-miner", "--keep-register")
    assert accepts(*follow) is True
    tracked = (*follow, "--tool-access")
    assert accepts(*tracked) is True
    pack = (*tracked, "--ore-banks", "--iron-ask", "--pair-work", "forward", "--pack-iron")
    smelt = (*pack[:-1], "--value-smelt")
    elapsed = (*pack[:-1], "--common", "2", "--return-window")
    fixed = (*elapsed, "--fixed-smelt")
    controlled = (*fixed, "--prepared-window")
    renew = (*controlled, "--fixed-paid-unit")
    assert accepts(*renew) is True
    assert accepts(*(v for v in renew if v != "--keep-register"), "--reuse-register", "lw235") is not True
    checks += 2
    for missing in ("--fixed-smelt", "--return-window", "--prepared-window", "--keep-register",
                    "--ore-banks", "--trade-audit", "--continuity", "--iron-ask", "--follow-miner",
                    "--tool-access", "--chain", "--cold", "--journey", "--cycle", "--checkout", "--slots"):
        assert accepts(*(x for x in renew if x != missing)) is not True, missing
        checks += 1
    for extra in (("--paid-unit",), ("--defer-sale",), ("--pack-iron",), ("--value-smelt",),
                  ("--common", "1"), ("--pair-work", "reverse"), ("--seconds", "960"), ("--periods", "3"),
                  ("--arch", "x64"), ("--cpu", "six"), ("--people", "10"), ("--world", "empty"),
                  ("--queue-audit",), ("--ore-pair",), ("--profile",),
                  ("--arm", "recording"), ("--other-reader",), ("--overlay", "changed")):
        assert accepts(*renew, *extra) is not True, extra
        checks += 1
    assert accepts(*controlled) is True
    checks += 1
    for missing in ("--fixed-smelt", "--return-window", "--keep-register", "--ore-banks", "--trade-audit",
                    "--continuity", "--iron-ask", "--follow-miner", "--tool-access", "--chain", "--cold"):
        assert accepts(*(x for x in controlled if x != missing)) is not True, missing
        checks += 1
    for extra in (("--defer-sale",), ("--pack-iron",), ("--common", "1"), ("--pair-work", "reverse"),
                  ("--periods", "1"), ("--seconds", "960"), ("--people", "10"), ("--world", "empty"),
                  ("--arch", "x64"), ("--cpu", "six"), ("--profile",), ("--overlay", "changed")):
        assert accepts(*controlled, *extra) is not True, extra
        checks += 1
    choice = (*pack[:-1], "--common", "1", "--fixed-smelt", "--defer-sale")
    local = (*pack[:-1], "--fixed-smelt", "--paid-unit")
    assert accepts(*local) is True
    checks += 1
    for missing in ("--fixed-smelt", "--iron-ask", "--ore-banks", "--trade-audit", "--follow-miner",
                    "--keep-register", "--journey", "--tool-access", "--continuity", "--cold",
                    "--chain", "--cycle", "--checkout", "--slots", "--paid-unit"):
        assert accepts(*(x for x in local if x != missing)) is not True, missing
        checks += 1
    for extra in (("--return-window",), ("--prepared-window",), ("--defer-sale",), ("--common", "1"),
                  ("--common", "2"), ("--pack-iron",), ("--value-smelt",), ("--pair-work", "reverse"),
                  ("--arch", "x64"), ("--cpu", "six"), ("--seconds", "960"), ("--periods", "4"),
                  ("--people", "10"), ("--world", "empty"), ("--queue-audit",), ("--ore-pair",),
                  ("--refill-pair",), ("--profile",), ("--arm", "recording"), ("--overlay", "changed")):
        assert accepts(*local, *extra) is not True, extra
        checks += 1
    assert accepts(*choice) is True
    checks += 1
    for missing in ("--fixed-smelt", "--iron-ask", "--ore-banks", "--trade-audit", "--follow-miner",
                    "--keep-register", "--journey", "--tool-access", "--continuity", "--cold",
                    "--chain", "--cycle", "--checkout", "--slots", "--defer-sale"):
        assert accepts(*(v for v in choice if v != missing)) is not True
        checks += 1
    for extra in (("--return-window",), ("--pack-iron",), ("--value-smelt",), ("--common", "0"),
                  ("--common", "2"), ("--pair-work", "reverse"), ("--people", "10"), ("--seconds", "960"),
                  ("--ore-pair",), ("--refill-pair",), ("--request-gate",), ("--queue-audit",),
                  ("--arm", "recording"), ("--arch", "x64"), ("--cpu", "six"), ("--world", "empty"),
                  ("--profile",), ("--other-reader",), ("--overlay", "changed")):
        assert accepts(*choice, *extra) is not True
        checks += 1
    import delivery
    tags = [f"2\tdefer-mode\t{cut}\tTrue" for cut in ("opening", "end")]
    note = "3\tdefer-note\t521\tend\twork/last-use\t20\t521\t5\t72000000005\t5"
    assert delivery.observed(dict(defer=True, town=tags+[note]), True)
    assert delivery.observed(dict(defer=True, town=tags[:1]), False)
    for bad in [tags[:1], tags+[note]*2, tags+[note.replace("7200","7199")], tags[::-1], tags+tags]:
        assert not delivery.observed(dict(defer=True, town=bad), True)
    assert not delivery.observed(dict(defer=False, town=tags), True)
    checks += 8
    assert accepts(*elapsed) is True and accepts(*fixed) is True
    assert accepts(*smelt, "--fixed-smelt") is not True
    assert accepts(*pack, "--fixed-smelt") is not True
    checks += 4
    for missing in ("--return-window", "--iron-ask", "--ore-banks", "--trade-audit", "--follow-miner",
                    "--keep-register", "--journey", "--tool-access", "--continuity", "--cold", "--chain",
                    "--cycle", "--checkout", "--slots"):
        assert accepts(*(v for v in fixed if v != missing)) is not True
        checks += 1
    for more in (("--pack-iron",), ("--value-smelt",), ("--common", "0"), ("--common", "1"),
                 ("--pair-work", "reverse"), ("--request-gate",), ("--ore-pair",), ("--refill-pair",),
                 ("--revisit-pair",), ("--people", "10"), ("--seconds", "960"), ("--queue-audit",),
                 ("--arm", "disabled"), ("--cpu", "six"), ("--arch", "x64"), ("--world", "empty"),
                 ("--profile",), ("--other-reader",), ("--overlay", "changed")):
        assert accepts(*fixed, *more) is not True
        checks += 1
    assert accepts(*(v for v in fixed if v != "--keep-register"), "--reuse-register", "lw219") is not True
    checks += 1
    assert accepts(*smelt) is True and accepts(*smelt, "--pair-work", "reverse") is True
    assert accepts(*pack, "--value-smelt") is not True
    assert accepts(*pack[:-3], "--value-smelt") is not True
    checks += 4
    assert accepts(*pack) is True and accepts(*pack, "--pair-work", "reverse") is True
    checks += 2
    for missing in ("--iron-ask", "--ore-banks", "--trade-audit", "--follow-miner", "--keep-register",
                    "--journey", "--tool-access", "--continuity", "--cold", "--cycle", "--checkout", "--slots"):
        assert accepts(*(v for v in pack if v != missing)) is not True
        assert accepts(*(v for v in smelt if v != missing)) is not True
        checks += 2
    assert accepts(*pack[:-3], "--pack-iron") is not True
    checks += 1
    for more in (("--return-window", "--common", "2"), ("--common", "1"), ("--request-gate",),
                 ("--ore-pair",), ("--refill-pair",), ("--revisit-pair",), ("--people", "10"),
                 ("--seconds", "960"), ("--queue-audit",), ("--arm", "disabled"), ("--cpu", "six"),
                 ("--arch", "x64"), ("--world", "empty"), ("--profile",), ("--other-reader",)):
        assert accepts(*pack, *more) is not True
        assert accepts(*smelt, *more) is not True
        checks += 2
    from iron_lots import observed
    start, end = ("1\tpacking-mode\t" + cut + "\tTrue" for cut in ("opening", "end"))
    marker = "1\tpacking\t521\t101\t4\t102\t2"
    assert observed(dict(lots=True, town=[start, marker, end]), True)
    assert observed(dict(lots=True, town=[start, marker]), False)
    assert not observed(dict(lots=True, town=[start, marker]), True)
    assert not observed(dict(lots=False, town=[start, marker, end]), True)
    assert not observed(dict(lots=False, town=[start.replace("True", "False"), marker]), False)
    checks += 5
    from iron_inputs import observed as smith_mode
    first, last = (line.replace("packing", "remnant") for line in (start, end))
    valuation = "1\tbatchstep\t530\tvalued\tIronIngot\t10\t10\t5"
    for paid in (False, True):
        seen = [first, "1\tpaid-mode\topening\t"+str(paid), valuation, last, "1\tpaid-mode\tend\t"+str(paid)]
        run = dict(remnant=True, paid_unit=paid, town=seen)
        assert smith_mode(run, True) and smith_mode(dict(run, town=seen[:3]), False)
        assert not smith_mode(dict(run, paid_unit=not paid), True)
        assert not smith_mode(dict(remnant=True, town=seen), True)
        assert not smith_mode(dict(run, town=[first, valuation, last]), True)
        checks += 5
        for broken in (seen[:4], seen[:2]+seen[1:], seen[:1]+seen[2:3]+seen[1:2]+seen[3:], seen[::-1]):
            assert not smith_mode(dict(run, town=broken), True)
            checks += 1
    disabled = [first.replace("True", "False"), seen[1], last.replace("True", "False"), seen[-1]]
    assert not smith_mode(dict(remnant=False, paid_unit=True, town=disabled), True)
    checks += 1
    assert smith_mode(dict(remnant=True, town=[first, valuation, last]), True)
    assert smith_mode(dict(remnant=True, town=[first, valuation]), False)
    assert not smith_mode(dict(remnant=True, town=[first, valuation]), True)
    assert not smith_mode(dict(remnant=False, town=[first, last]), True)
    assert not smith_mode(dict(remnant=False, town=[first.replace("True", "False"), valuation]), False)
    checks += 5
    for bad in ([first, last, valuation], [valuation, first, last], [first, marker, last],
                [first, valuation.replace("IronIngot", "Cloth"), last], [last, first],
                [first, valuation[:-1] + "0", last], [first, valuation[:-2], last],
                [first, "1\tbatchstep\t530", last]):
        assert not smith_mode(dict(remnant=True, town=bad), True)
        checks += 1
    # One synthetic mature consideration. A price calculation is neither an order nor payment.
    from check_window import orders
    compare = "1\tcontact\t530\t521\t1000000\t701000000\tcompare\t915\tIronIngot\t10\t10"
    steps = [compare] + ["1\tbatchstep\t530\t" + step + "\tIronIngot\t10\t10\t" + value
                         for step, value in (("begin", "3"), ("basic", "2"), ("unmixed", "1"))]
    finish = ["1\tbatch\t530\tIronIngot\t10\t10\t3\t-\tFalse", compare.replace("compare", "noorder")]
    choice = [finish[0].replace("-", "WoodenKiteShield"), finish[1]]
    buy = [choice[0].replace("False", "True"), choice[1].replace("noorder", "order")]
    for extra, close, expected in (([], finish, "alreadyHeld"), ([valuation], finish, "noPlanAfterOwnStock"),
                                   ([valuation], choice, "competingShelf"), ([valuation], buy, "chosen")):
        report = orders(dict(index=1, remnant=True, town=steps + extra + close), True)
        assert report["windowCounts"] == {expected: 1} and report["calls"][0]["caller"] == "valuation"
        checks += 1
    terms = "1\tbatchterms\t530\t10\t10\tWoodenKiteShield\t8\t65609\t17\t4607182418800017408\t13\t18"
    for bid, close in ((17, buy), (15, finish)):
        witness = terms.replace("\t17\t", "\t"+str(bid)+"\t")
        report = orders(dict(index=1, remnant=True, paid_unit=True, town=steps+[valuation, witness]+close), True)
        case = report["calls"][0]["terms"][0]
        assert abs(case["gain"] - (bid - 15 - 13/18)) < 1e-9 and case["shop"] == 65609
        checks += 1
    for wrong in ([], [terms.replace("65609", "0")], [terms.replace("\t17\t", "\t15\t")],
                  [terms.replace("Shield", "Armor")], [terms.replace("\t10\t10", "\t10\t11")]):
        try:
            orders(dict(index=1, remnant=True, paid_unit=True, town=steps+[valuation]+wrong+buy), True)
        except AssertionError:
            checks += 1
        else:
            raise AssertionError("Missing or inconsistent local demand terms")
    # A two-unit holding was not covered by the original witness. Keep old receipts readable.
    twice = steps[:-1] + [steps[-1][:-1]+"2", valuation[:-1]+"10"]
    old = dict(index=1, remnant=True, paid_unit=True, town=twice+finish)
    assert "terms" not in orders(old, True)["calls"][0]
    opening = [first, "1\tpaid-mode\topening\tTrue", "1\tterms-mode\topening\t2"]
    closing = [last, "1\tpaid-mode\tend\tTrue", "1\tterms-mode\tend\t2"]
    covered = dict(old, termsHeld=2, town=opening+twice+[terms]+finish+closing)
    gain = orders(covered, True)["calls"][0]["terms"][0]["gain"]
    assert abs(gain - (17-10-10-13/18)) < 1e-9
    # A cheaper intact lot at the same bid can qualify. No actual payment is implied.
    cheap = [row.replace("\t10\t10", "\t10\t4", 1) for row in twice+[terms]+buy]
    report = orders(dict(covered, town=opening+cheap+closing), True)
    assert report["windowCounts"] == {"chosen": 1}
    assert abs(report["calls"][0]["terms"][0]["gain"] - (17-4-10-13/18)) < 1e-9
    short = [row.replace("\t10\t10", "\t7\t7", 1) for row in twice+finish]
    assert "terms" not in orders(dict(covered, town=opening+short+closing), True)["calls"][0]
    assert smith_mode(dict(covered, town=opening+twice), False)
    checks += 6
    wrong_recipe = terms.replace("\t10\t10", "\t7\t7").replace("\t8\t65609", "\t7\t65609")
    for bad in (dict(old, town=twice+[terms]+finish), dict(covered, town=twice+[terms]+finish),
                dict(covered, town=opening+twice+[terms]+finish+closing[:-1]),
                dict(covered, town=opening+twice+[terms]+buy+closing),
                dict(covered, town=opening+cheap[:5]+cheap[6:]+closing),
                dict(covered, town=opening+short[:-2]+[terms.replace("\t10\t10", "\t7\t7")]+short[-2:]+closing),
                dict(covered, town=opening+short[:-2]+[wrong_recipe]+short[-2:]+closing),
                dict(covered, town=opening+twice+[terms.replace("\t8\t65609", "\t2\t65609")]+finish+closing),
                dict(covered, town=opening+twice[:-1]+[valuation, terms]+finish+closing),
                dict(covered, termsHeld=3), dict(old, town=covered["town"])):
        try:
            orders(bad, True)
        except AssertionError:
            checks += 1
        else:
            raise AssertionError("Accepted invalid held-stock terms")
    for active, extra in ((True, []), (False, [valuation]), (True, [valuation, valuation])):
        try:
            orders(dict(index=1, remnant=active, town=steps + extra + buy), True)
        except AssertionError:
            checks += 1
        else:
            raise AssertionError("Accepted a purchase decision with inconsistent stock valuation")
    for bad in ([start, end, marker], [marker, start, end], [start, marker.replace("102", "101"), end],
                [start, marker.replace("\t4\t", "\t6\t"), end], [start, marker[:-1], end], [end, start]):
        assert not observed(dict(lots=True, town=bad), True)
        checks += 1
    outlet = (*journey, "--trade-audit", "--keep-register", "--tool-access", "--ore-pair",
              "--pair-work", "forward", "--common", "1")
    assert accepts(*outlet) is True and accepts(*outlet, "--pair-work", "reverse") is True
    checks += 2
    later = (*outlet[:-1], "2", "--follow-miner")
    assert accepts(*later) is True and accepts(*later, "--pair-work", "reverse") is True
    checks += 2
    timed = (*later, "--queue-audit")
    assert accepts(*timed) is True and accepts(*timed, "--pair-work", "reverse") is True
    assert accepts(*outlet, "--queue-audit") is not True
    checks += 3
    for missing in ("--follow-miner", "--ore-pair", "--tool-access", "--journey", "--trade-audit", "--cold",
                    "--chain", "--cycle", "--checkout", "--keep-register", "--continuity", "--slots"):
        assert accepts(*(v for v in later if v != missing)) is not True
        assert accepts(*(v for v in timed if v != missing)) is not True
        checks += 2
    for forbidden in (("--common", "0"), ("--common", "1"), ("--common", "3"), ("--periods", "4"),
                      ("--seconds", "960"), ("--seconds", "240"), ("--people", "10"), ("--cpu", "six"),
                      ("--arch", "x64"), ("--world", "empty"), ("--source", "4a549cf5"), ("--district", "1"),
                      ("--refill-pair",), ("--request-gate",), ("--overlay", "other"), ("--profile",),
                      ("--drain",), ("--other-reader",)):
        assert accepts(*later, *forbidden) is not True
        assert accepts(*timed, *forbidden) is not True
        checks += 2
    for missing in ("--ore-pair", "--tool-access", "--journey", "--trade-audit", "--cold", "--chain",
                    "--cycle", "--checkout", "--keep-register", "--continuity", "--slots"):
        assert accepts(*(v for v in outlet if v != missing)) is not True
        checks += 1
    for forbidden in (("--follow-miner",), ("--district", "1"), ("--profile",), ("--seconds", "240"),
                      ("--seconds", "960"), ("--people", "10"), ("--common", "0"), ("--refill-pair",),
                      ("--request-gate",), ("--arch", "x64"), ("--periods", "3"), ("--world", "empty"),
                      ("--cpu", "six"), ("--overlay", "other"), ("--source", "4a549cf5")):
        assert accepts(*outlet, *forbidden) is not True
        checks += 1
    checks += 1
    for missing in ("--follow-miner", "--trade-audit", "--journey", "--continuity", "--slots",
                    "--cold", "--chain", "--cycle", "--checkout", "--keep-register"):
        assert accepts(*(v for v in tracked if v != missing)) is not True
        checks += 1
    assert accepts(*journey, "--follow-miner", "--keep-register") is not True
    checks += 2
    for flags in (("--world", "empty"), ("--people", "10"), ("--district", "1"), ("--arch", "x64"),
                  ("--seconds", "960"), ("--periods", "4"), ("--slots", "--cpu", "six"), ("--profile",),
                  ("--drain",), ("--queue-audit",), ("--roster", "timber"), ("--pair-work", "forward")):
        assert accepts(*follow, *flags) is not True
        assert accepts(*tracked, *flags) is not True
        checks += 2
    for extra in (("--refill-pair",), ("--request-gate",), ("--common", "1"), ("--source", "4a549cf5"),
                  ("--other-reader",), ("--field-trace",), ("--overlay", "invalid")):
        assert accepts(*tracked, *extra) is not True
        checks += 1
    for flags in ((), windows, (*journey, "--people", "10"), (*journey, "--periods", "4"),
                  (*journey, "--seconds", "960"), (*britain, "--roster", "mixed", "--careers"),
                  (*journey, "--district", "7", "--field-trace", "--service-origin")):
        assert accepts(*flags, "--trade-audit") is not True
        checks += 1
    checks += 2
    assert accepts(*britain, "--careers") is not True
    checks += 1
    for roster in ("timber", "mixed"):
        cohort = (*britain, "--roster", roster)
        assert accepts(*cohort) is not True and accepts(*cohort, "--careers") is True
        checks += 2
        for flags in (("--people", "10"), ("--probe", "Scale"), ("--district", "7"), ("--service-origin",),
                      ("--seconds", "960"), ("--periods", "1"), ("--chain", "--profile"), ("--cpu", "host"),
                      ("--arch", "x64"), ("--pair-work", "forward"), ("--turns",), ("--request-gate",),
                      ("--world", "empty"), ("--tool-access",), ("--other-reader",), ("--overlay", "unused")):
            assert accepts(*cohort, "--careers", *flags) is not True
            checks += 1
    assert accepts(*journey) is True and accepts("--journey") is not True
    checks += 2
    assert accepts(*journey, "--field-trace") is not True
    assert accepts(*journey, "--district", "7", "--service-origin") is not True
    checks += 2
    for town in ("1", "7", "8", "34"):
        trace = (*journey, "--district", town, "--field-trace")
        assert accepts(*trace) is True
        assert (accepts(*trace, "--service-origin") is True) == (town == "7")
        checks += 2
        for extra in (("--world", "empty"), ("--people", "10"), ("--overlay", "unused"), ("--seconds", "960"),
                      ("--periods", "3"), ("--pair-work", "forward"), ("--request-gate",), ("--tool-access",)):
            assert accepts(*trace, *extra) is not True
            checks += 1
    for district in ("0", "-1", "1", "7", "8", "31", "34", "35"):
        assert (accepts(*journey, "--district", district) is True) == (1 <= int(district) <= 34)
        assert accepts(*windows, "--seconds", "480", "--periods", "2", "--district", district) is not True
        checks += 2
    for flags in (("--periods", "4", "--seconds", "240"), ("--people", "10"), ("--roster", "mixed"),
                  ("--arch", "x64"), ("--world", "empty"), ("--pair-work", "forward"), ("--cpu", "six")):
        assert accepts(*journey, *flags) is not True
        checks += 1
    from market_window import manual_cut
    tools = tuple("--world empty --probe PriceCases --seconds 12 --cpu six --keep-register".split())
    goods = tuple("PilotCases" if s == "PriceCases" else s for s in tools)
    pilot = tuple(a for filename in lab.GOODS_QUOTES for a in ("--overlay", filename))
    assert accepts(*goods) is True and accepts(*goods, *pilot) is True
    checks += 2
    stock = tuple(a for name in lab.ROLE_STOCK for a in ("--overlay", name))
    assert accepts(*goods, *stock) is True and accepts(*tools, *stock) is not True
    terms = ("--overlay", lab.ROLE_BIDS[0])
    assert accepts(*goods, *terms) is True and accepts(*tools, *terms) is not True
    assert accepts(*goods, *terms, "--cold") is not True
    checks += 3
    for bad in (stock[:-2], stock[2:] + stock[:2], stock + stock[:2], stock + ("--cold",)):
        assert accepts(*goods, *bad) is not True
    checks += 6
    orders = tuple("OrderCases" if s == "PriceCases" else s for s in tools)
    limits = tuple(a for name in lab.BUY_LIMITS for a in ("--overlay", name))
    assert accepts(*orders) is True and accepts(*orders, *limits) is True
    assert accepts(*goods, *limits) is not True
    for bad in (limits[:-2], limits[2:] + limits[:2], stock, ("--world", "frozen"), ("--cold",), ("--people", "4")):
        assert accepts(*orders, *bad) is not True
    checks += 9
    calls = tuple("ServiceCases" if s == "PriceCases" else s for s in tools)
    supplier = tuple("--world empty --probe CounterOrders --seconds 45 --cold --people 1 --cpu six --keep-register".split())
    budget = tuple(a for name in lab.SURPLUS for a in ("--overlay", name))
    assert accepts(*supplier) is True and accepts(*supplier, *budget) is True
    checks += 2
    for bad in (budget[:2], budget[2:] + budget[:2], ("--periods", "2"), ("--world", "frozen"), ("--people", "4")):
        assert accepts(*supplier, *bad) is not True
        checks += 1
    due = tuple(a for name in lab.SERVICE_STOCK for a in ("--overlay", name))
    assert accepts(*calls) is True and accepts(*calls, *due) is True
    checks += 2
    for bad in (due[:2], due[2:] + due[:2], limits, ("--world", "frozen"), ("--cold",), ("--people", "4")):
        assert accepts(*calls, *bad) is not True
        checks += 1
    for bad in (("--world", "frozen"), ("--cold",), ("--people", "4"), ("--overlay", lab.TOOL_QUOTES[0]),
                ("--slots",), ("--periods", "2"), ("--source", "d08944ac"), ("--profile",), pilot[:-2], pilot + pilot):
        assert accepts(*goods, *bad) is not True
        checks += 1
    assert accepts(*tools) is True and accepts(*tools[:-1]) is not True
    checks += 2
    for inputs in (lab.TOOL_QUOTES, lab.TOOL_CONDITION):
        overlay = tuple(a for filename in inputs for a in ("--overlay", filename))
        assert accepts(*tools, *overlay) is True
        for wrong in (overlay[:2], overlay[2:] + overlay[:2], overlay + overlay[:2], ("--overlay", lab.SELL_PACKET[0])):
            assert accepts(*tools, *wrong) is not True
        checks += 5
    for bad in (("--world", "frozen"), ("--seconds", "8"), ("--cold",), ("--cpu", "dual"), ("--people", "4"),
                ("--slots",), ("--periods", "2"), ("--source", "d08944ac"), ("--profile",)):
        assert accepts(*tools, *bad) is not True
        checks += 1
    sterile = tuple("--world empty --probe CatalogCases --seconds 8 --cpu six".split())
    assert accepts(*sterile) is True
    checks += 1
    packet = tuple(flag for name in lab.SELL_PACKET for flag in ("--overlay", name))
    basket = tuple(flag for name in lab.SALE_CUSTODY for flag in ("--overlay", name))
    assert accepts(*sterile, *basket) is True
    checks += 1
    assert accepts(*sterile, *basket[2:]) is True
    checks += 1
    for bad in (basket[:2], basket[2:] + ("--cold",), basket[2:] + ("--people", "1"),
                basket + ("--cpu", "dual"), basket + ("--world", "frozen")):
        assert accepts(*sterile, *bad) is not True
        checks += 1
    iron = tuple(flag for name in lab.IRON_SCRIPTS for flag in ("--overlay", name))
    assert accepts(*sterile, *iron) is True
    checks += 1
    choices = tuple(flag for name in lab.SALE_CHOICES for flag in ("--overlay", name))
    assert accepts(*sterile, *choices) is True
    checks += 1
    for bad in (choices[:2], choices[2:]+choices[:2], choices+("--cold",), choices+("--world", "frozen")):
        assert accepts(*sterile, *bad) is not True
        checks += 1
    paid = tuple("--probe PaidCarry --keep-register --cold".split())
    assert accepts(*paid) is True and accepts(*paid[:-1]) is not True and accepts(*paid[:2], "--cold") is not True
    checks += 3
    for bad in (packet, iron, ("--world", "frozen"), ("--people", "4"), ("--cpu", "dual"), ("--twice",),
                ("--periods", "2"), ("--seconds", "9"), ("--arch", "x64"), ("--profile",), ("--slots",),
                ("--layout", "town"), ("--source", "d08944ac"), ("--drain",), ("--fixed-paid-unit",)):
        assert accepts(*paid, *bad) is not True
        checks += 1
    cold_iron = tuple("--world empty --probe IronSave --seconds 8 --cold --periods 2 --cpu six".split())
    assert accepts(*cold_iron) is True and accepts(*cold_iron, *iron) is True
    checks += 2
    for bad in (packet, iron[:-2], ("--world", "frozen"), ("--people", "4"), ("--cpu", "dual"),
                ("--periods", "3"), ("--seconds", "9"), ("--arch", "x64"), ("--overlay", "other")):
        assert accepts(*cold_iron, *bad) is not True
        checks += 1
    for bad in (iron[2:], iron + packet, iron + ("--cold",), iron + ("--world", "frozen")):
        assert accepts(*sterile, *bad) is not True
        checks += 1
    assert accepts(*sterile, *packet) is True
    checks += 1
    for bad in (packet[:2], packet[2:], packet + packet[:2], packet + ("--overlay", "invalid"),
                packet + ("--cpu", "dual"), packet + ("--world", "frozen"), packet + ("--cold",)):
        assert accepts(*sterile, *bad) is not True
        checks += 1
    for flags in (("--world", "frozen"), ("--cold",), ("--seconds", "9"), ("--people", "1"), ("--slots",),
                  ("--periods", "2"), ("--overlay", "invalid"), ("--source", "4a549cf5"), ("--arch", "x64"),
                  ("--cpu", "dual"), ("--arm", "disabled")):
        assert accepts(*sterile, *flags) is not True
        checks += 1
    vendors = tuple("--world frozen --cold --probe VendorCensus --seconds 8 --cpu dual".split())
    import catalog_backout
    observer = (lab.here / "VendorCensus.cs.txt").read_bytes()
    section = observer.split(b"private static void Observe(string phase)")[1].split(b"#else")[0]
    assert b"const int last = 4;" in section and b"index == 3;" in section
    changed = catalog_backout.census(lab, observer)
    assert changed == observer.replace(b" || index == 3;", b";").replace(b"const int last = 4;", b"const int last = 5;")
    assert [(m, w) for m, _, w in catalog_backout.SCHEDULE] == [
        ("parent3", True), ("import", True), ("v4", False), ("import", False), ("import", False), ("v3", False)]
    for wrong in (observer*2, observer.replace(b"last = 4", b"last = 5"), observer.replace(b"index == 3", b"index == 2")):
        try:
            catalog_backout.census(lab, wrong)
        except RuntimeError:
            continue
        raise AssertionError("Unexpected catalog observer accepted")
    checks += 6
    pair = tuple("--world frozen --cold --probe CatalogPair --seconds 8 --cpu dual --slots".split())
    assert accepts(*pair) is not True
    assert accepts(*vendors, "--slots", "--catalog-order", "forward") is not True
    checks += 2
    for order in ("backout", "tools"):
        assert accepts(*pair, "--catalog-order", order, "--keep-register") is not True
        assert accepts(*pair, "--catalog-order", order, "--reuse-register", "lw245") is not True
        checks += 2
    for order in ("forward", "reverse", "backout", "tools"):
        assert accepts(*pair, "--catalog-order", order) is True
        checks += 1
        for flags in (("--people", "1"), ("--seconds", "16"), ("--periods", "2"), ("--world", "empty"),
                      ("--chain",), ("--source", "4a549cf5"), ("--arm", "disabled"), ("--overlay", "dummy"),
                      ("--color-audit", "tracked"), ("--queue-audit",), ("--cpu", "six"), ("--other-reader",)):
            assert accepts(*pair, "--catalog-order", order, *flags) is not True
            checks += 1
    assert accepts(*vendors) is not True and accepts(*vendors, "--slots") is True
    checks += 2
    for flags in (("--world", "empty"), ("--seconds", "7"), ("--people", "1"), ("--periods", "2"),
                  ("--overlay", "invalid"), ("--cpu", "six"), ("--arch", "x64"), ("--arm", "disabled"),
                  ("--source", "4a549cf5"), ("--profile",), ("--queue-audit",), ("--chain",), ("--other-reader",)):
        assert accepts(*vendors, "--slots", *flags) is not True
        checks += 1
    counter = tuple("--world frozen --cold --probe CounterSale --seconds 480 --cpu dual --periods 2".split())
    assert accepts(*counter) is not True and accepts(*counter, "--slots") is True
    checks += 2
    audited = (*counter, "--slots", "--queue-audit")
    assert accepts(*audited) is True
    checks += 1
    for flag in ("--claim-audit", "--color-audit=tracked", "--turns", "--other-reader", "--drain", "--profile"):
        assert accepts(*audited, flag) is not True
        checks += 1
    for flags in (("--world", "empty"), ("--seconds", "960"), ("--periods", "1"), ("--people", "1"),
                  ("--arch", "x64"), ("--cpu", "host"), ("--source", "4a549cf5"), ("--overlay", "invalid"),
                  ("--chain",), ("--custody",), ("--profile",), ("--journey",), ("--layout", "town"),
                  ("--cycle",), ("--other-reader",), ("--checkout",)):
        assert accepts(*counter, "--slots", *flags) is not True
        assert accepts(*audited, *flags) is not True
        checks += 2
    for name in ("Districts", "Terrain"):
        area = tuple(("--world frozen --cold --probe " + name + " --seconds 240 --cpu dual").split())
        assert accepts(*area) is not True and accepts(*area, "--slots") is True
        checks += 2
        for flags in (("--world", "empty"), ("--seconds", "241"), ("--periods", "2"), ("--people", "1"),
                      ("--arch", "x64"), ("--cpu", "host"), ("--source", "4a549cf5"), ("--overlay", "invalid"),
                      ("--chain",), ("--custody",), ("--profile",), ("--journey",), ("--layout", "town")):
            assert accepts(*area, "--slots", *flags) is not True
            checks += 1
    for counts, writing, strategies, valid in (((0, 0, 0, 1), True, 1, True), ((0, 1, 1, 2), True, 2, False),
                                              ((0, 0, 0, 1), True, 2, False), ((0, 1, 1, 1), True, 1, False),
                                              ((0, 0, 0), False, 0, True), ((0, 1, 1), False, 1, False)):
        rows = [dict(kind=k, saves=v) for k, v in zip(("started", "pulse", "end", "saved"), counts)]
        assert manual_cut(dict(rows=rows, strategies=["dual"] * strategies, save=writing)) == valid
        checks += 1
    request = tuple(("--world frozen --cold --probe Town --people 4 --periods 2 --seconds 300 --chain --cycle "
                     "--checkout --slots --cpu dual --pair-work forward --request-gate").split())
    assert accepts(*request) is True
    for extra in (("--seconds", "299"), ("--people", "10"), ("--periods", "1"), ("--common", "1"),
                  ("--roster", "mixed"), ("--arch", "x64"), ("--tool-access",), ("--cpu", "six")):
        assert accepts(*request, *extra) is not True
        checks += 1
    access = tuple(("--world frozen --cold --probe Town --people 4 --periods 2 --seconds 240 --chain --cycle "
                    "--checkout --slots --cpu dual --pair-work forward --tool-access").split())
    observed = (*access, "--trade-audit", "--common", "1")
    assert accepts(*access) is True and accepts(*observed, "--keep-register") is True
    assert accepts(*access, "--common", "1") is not True and accepts(*observed) is not True
    checks += 4
    refill = (*observed, "--keep-register", "--refill-pair")
    assert accepts(*refill) is True and accepts(*refill, "--pair-work", "reverse") is True
    for missing in ("--trade-audit", "--tool-access", "--keep-register", "--checkout", "--slots"):
        assert accepts(*(v for v in refill if v != missing)) is not True
    checks += 7
    for extra in (("--seconds", "239"), ("--people", "10"), ("--periods", "3"), ("--common", "0"),
                  ("--roster", "mixed"), ("--arch", "x64"), ("--request-gate",), ("--cpu", "six"),
                  ("--continuity",), ("--queue-audit",), ("--follow-miner",), ("--journey",)):
        assert accepts(*observed, "--keep-register", *extra) is not True
        assert accepts(*refill, *extra) is not True
        checks += 2
    progress = ("--probe", "Progression", "--cold", "--periods", "2")
    passing = ("--probe", "Passing", "--seconds", "18")
    assert accepts(*passing) is not True
    assert accepts(*passing, "--passage", "reload") is not True
    assert accepts(*passing, "--passage", "reload", "--cold") is True
    assert accepts(*passing, "--passage", "baker") is not True
    assert accepts(*passing, "--passage", "baker", "--cold") is True
    assert accepts("--probe", "Reserve", "--passage", "ordinary") is not True
    checks += 6
    for mode in ("ordinary", "changed", "cancel", "lost", "ring", "tired"):
        assert accepts(*passing, "--passage", mode) is True
        assert accepts(*passing, "--passage", mode, "--cold") is not True
        checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "19"), ("--people", "1"), ("--periods", "2"),
                  ("--source", "4a549cf5"), ("--overlay", "invalid"), ("--arch", "x64"), ("--cpu", "dual"),
                  ("--slots",), ("--skill-locks",)):
        assert accepts(*passing, "--passage", "ordinary", *flags) is not True
        checks += 1
    leases = ("--probe", "Leases", "--seconds", "32")
    assert accepts(*leases) is not True
    assert accepts(*leases, "--cold") is True
    checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "31"), ("--people", "1"), ("--periods", "2"),
                  ("--source", "4a549cf5"), ("--overlay", "invalid"), ("--arch", "x64"), ("--cpu", "dual"),
                  ("--slots",), ("--skill-locks",)):
        assert accepts(*leases, "--cold", *flags) is not True
        checks += 1
    census = ("--probe", "Census", "--cold")
    assert accepts(*census) is True
    assert accepts(*census, "--overlay", "Data/Scripts/System/Misc/Statistics.cs") is True
    checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "10"), ("--people", "1"), ("--periods", "2"),
                  ("--source", "4a549cf5"), ("--overlay", "invalid"), ("--arch", "x64"), ("--slots",)):
        assert accepts(*census, *flags) is not True
        checks += 1
    assert accepts(*progress) is True
    assert accepts(*progress, "--skill-locks") is True
    identity = ("--overlay", "Data/Scripts/Custom/Shardfolk/ResidentMobile.cs",
                "--overlay", "Data/Scripts/System/Misc/CharacterCreation.cs")
    assert accepts(*progress, *identity) is True
    assert accepts(*progress, *identity[:2]) is not True
    assert accepts(*progress, *identity, "--overlay", "invalid") is not True
    assert accepts(*progress, *identity, "--world", "frozen") is not True
    checks += 4
    assert accepts("--probe", "Reserve", "--skill-locks") == "Sterile lock controls only"
    checks += 2
    timing = ("--probe", "Regeneration")
    claims = tuple(("--world frozen --cold --probe Scale --seconds 75 --slots --ladder "
                    "--cpu dual --layout distributed --claim-audit").split())
    for count in ("0", "1", "10"):
        assert accepts(*claims, "--people", count) is True
        checks += 1
    queue = (*claims, "--queue-audit")
    assert accepts("--queue-audit") is not True
    assert accepts(*queue) is True and accepts(*queue, "--people", "1", "--layout", "town") is True
    assert accepts(*queue, "--people", "10") is True
    checks += 4
    for flags in (("--people", "25"), ("--color-audit", "tracked"), ("--drain",), ("--other-reader",),
                  ("--profile",), ("--turns",)):
        assert accepts(*queue, *flags) is not True
        checks += 1
    for mode in ("omitted", "tracked"):
        colors = (*claims, "--color-audit", mode)
        assert accepts(*colors) is True
        assert accepts("--color-audit", mode) is not True
        checks += 2
        for flags in (("--layout", "town"), ("--people", "1"), ("--drain",), ("--other-reader",)):
            assert accepts(*colors, *flags) is not True
            checks += 1
    for flags in (("--people", "25"), ("--cpu", "six"), ("--arch", "x64"), ("--periods", "2"),
                  ("--source", "4a549cf5"), ("--layout", "control"), ("--layout", "paused"),
                  ("--seconds", "74"), ("--compare", "replay"), ("--custody",), ("--overlay", "invalid")):
        assert accepts(*claims, *flags) is not True
        checks += 1
    cadence = ("--probe", "Cadence", "--seconds", "675", "--periods", "2")
    assert accepts(*cadence) is not True and accepts(*cadence, "--cold") is True
    checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "674"), ("--cpu", "dual"), ("--arch", "x64"),
                  ("--slots",), ("--overlay", "invalid"), ("--periods", "1"), ("--skill-locks",),
                  ("--source", "4a549cf5"), ("--profile",), ("--people", "1"), ("--visit-report",)):
        assert accepts(*cadence, "--cold", *flags) is not True
        checks += 1
    practice = ("--probe", "Practice", "--seconds", "10")
    assert accepts(*practice) is not True and accepts(*practice, "--cold") is True
    checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "8"), ("--cpu", "dual"), ("--arch", "x64"),
                  ("--slots",), ("--overlay", "invalid"), ("--periods", "2"), ("--skill-locks",),
                  ("--source", "4a549cf5"), ("--profile",), ("--people", "4")):
        assert accepts(*practice, "--cold", *flags) is not True
        checks += 1
    client = ("--probe", "Visit", "--cold", "--seconds", "300")
    assert accepts(*client) is True
    assert accepts(*client, "--visit-report") is True
    assert accepts(*client, "--visit-practice") is True
    team = (*client[:-1], "480", "--visit-party")
    visit = (*client[:-1], "480", "--visit-market")
    trader = (*client[:-1], "480", "--visit-iron")
    armor = (*client[:-1], "480", "--visit-armor")
    tools = (*client[:-1], "480", "--visit-tool")
    choices = (*client[:-1], "480", "--visit-choices")
    assert accepts(*choices) is True and accepts("--visit-choices") is not True
    for flag in ("--visit-iron", "--visit-market", "--visit-armor", "--visit-tool", "--visit-street",
                 "--single-lot", "--deficit-only"):
        assert accepts(*choices, flag) is not True
    checks += 9
    street = (*client[:-1], "480", "--visit-street")
    assert accepts(*street) is True and accepts("--visit-street") is not True
    for flag in ("--visit-iron", "--visit-market", "--visit-armor", "--visit-tool", "--single-lot"):
        assert accepts(*street, flag) is not True
    checks += 7
    assert accepts(*tools) is True and accepts("--visit-tool") is not True
    for flag in ("--visit-iron", "--visit-market", "--visit-armor", "--single-lot"):
        assert accepts(*tools, flag) is not True
    checks += 6
    assert accepts(*armor) is True and accepts("--visit-armor") is not True
    for flag in ("--visit-iron", "--visit-market", "--single-lot"):
        assert accepts(*armor, flag) is not True
    checks += 5
    assert accepts(*trader) is True and accepts("--visit-iron") is not True
    assert accepts(*trader, "--visit-market") is not True
    checks += 3
    assert accepts(*trader, "--single-lot") is True
    assert accepts(*visit, "--single-lot") is not True
    assert accepts("--single-lot") is not True
    checks += 3
    assert accepts(*trader, "--deficit-only") is True
    for other in ((), visit, armor, tools, street, (*trader, "--single-lot")):
        assert accepts(*other, "--deficit-only") is not True
    checks += 7
    assert accepts(*visit) is True and accepts("--visit-market") is not True
    checks += 2
    for flags in (("--world", "frozen"), ("--people", "1"), ("--profile",), ("--visit-practice",),
                  ("--visit-report",), ("--visit-party",), ("--visit-company",), ("--cpu", "dual"),
                  ("--seconds", "300"), ("--seconds", "960"), ("--slots",), ("--overlay", "x")):
        assert accepts(*visit, *flags) is not True
        assert accepts(*trader, *flags) is not True
        assert accepts(*trader, "--single-lot", *flags) is not True
        assert accepts(*trader, "--deficit-only", *flags) is not True
        assert accepts(*choices, *flags) is not True
        assert accepts(*armor, *flags) is not True
        assert accepts(*tools, *flags) is not True
        assert accepts(*street, *flags) is not True
        checks += 8
    assert accepts(*team) is True
    assert accepts(*client, "--visit-party") is not True
    assert accepts(*client[:-1], "480") is not True
    assert accepts(*census, "--visit-party") is not True
    checks += 4
    for flags in (("--world", "frozen"), ("--visit-practice",), ("--visit-report",), ("--people", "1"),
                  ("--overlay", "invalid"), ("--slots",), ("--cpu", "dual"), ("--seconds", "8")):
        assert accepts(*team, *flags) is not True
        checks += 1
    company = (*team, "--visit-company")
    assert accepts(*company) is True
    assert accepts(*client, "--visit-company") is not True
    assert accepts(*census, "--visit-company") is not True
    checks += 3
    for flags in (("--visit-report",), ("--visit-practice",), ("--world", "frozen"), ("--people", "4"),
                  ("--cpu", "dual"), ("--seconds", "300"), ("--overlay", "unused")):
        assert accepts(*company, *flags) is not True
        checks += 1
    assert accepts(*client, "--visit-practice", "--visit-report") is not True
    assert accepts(*census, "--visit-practice") is not True
    assert accepts(*client, "--visit-practice", "--world", "frozen") is not True
    checks += 4
    assert accepts(*census, "--visit-report") is not True
    assert accepts(*client, "--visit-report", "--world", "frozen") is not True
    checks += 3
    assert accepts("--probe", "Visit", "--seconds", "300") is not True
    checks += 2
    for flags in (("--world", "frozen"), ("--seconds", "10"), ("--people", "1"), ("--arm", "recording"),
                  ("--periods", "2"), ("--cpu", "dual"), ("--arch", "x64"), ("--skill-locks",),
                  ("--source", "4a549cf5"), ("--overlay", "invalid"), ("--slots",)):
        assert accepts(*client, *flags) is not True
        checks += 1
    assert accepts(*timing) is True
    for flags in (("--world", "frozen"), ("--cold",), ("--seconds", "10"), ("--people", "2"),
                  ("--periods", "2"), ("--cpu", "dual"), ("--arch", "x64"), ("--skill-locks",)):
        assert accepts(*timing, *flags) is not True
        checks += 1
    checks += 1
    for flags in (("--world", "frozen"), ("--seconds", "9"), ("--people", "1"), ("--periods", "1"),
                  ("--overlay", "invalid"), ("--cpu", "dual"), ("--arch", "x64"), ("--arm", "disabled")):
        assert accepts(*progress, *flags) is not True
        checks += 1
    print("CLI boundaries", checks + 2)


if __name__ == "__main__":
    check()
