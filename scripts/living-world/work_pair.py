"""Fork an ordinary paid period, sequentially, from the exact same local generation."""
from copy import deepcopy
from pathlib import Path

from check_cycle import samples, difference
from matched import Parent


SHORT = ("defer", "paid_unit")
PERSONAL = ("ask", "lots", "remnant") + SHORT


def frames(event):
    ss = list(samples([line.split("\t") for line in event["town"]]))
    assert ss and ss[0]["mark"] == "opening" and ss[-1]["mark"] == "end"
    return ss[0], ss[-1]


def identity(frame):
    return {i: tuple(s[k] for k in ("request", "job", "specialty", "facet", "x", "y", "z", "alive", "receipts"))
            for i, s in frame["people"].items()}


def policy(options):
    if options.get("fixed_paid_unit"):
        assert options["fixed_paid_unit"] is True and options.get("paid_unit") is False
        assert options["prepared_window"] and options["iron_ask"] and options["people"] == 4
        assert options["world"] == "frozen" and options["cold"] and options["probe"] == "Town"
    if options.get("prepared_window"):
        assert options["return_window"] and options["fixed_smelt"] and options["keep_register"]
        assert options["periods"] == 2 and options["seconds"] == 480 and not options["defer_sale"]
        assert options["cpu"] == "dual" and options["arch"] == "x86"
    if options.get("defer_sale") or options.get("paid_unit"):
        assert options["fixed_smelt"] and options["iron_ask"] and not options["return_window"]
        assert options["keep_register"] and options["pair_work"] == "forward"
        assert options["arm"] == "native" and options["periods"] == 2 and options["seconds"] == 480
        if options.get("paid_unit"):
            assert not options.get("defer_sale") and options["common"] == 0
            assert options["cpu"] == "dual" and options["arch"] == "x86"
        else:
            assert options["common"] == 1
    if options.get("fixed_smelt"):
        assert options["return_window"] or options.get("defer_sale") or options.get("paid_unit")
        assert not options.get("pack_iron") and not options.get("value_smelt")
        assert not options.get("reuse_register")
    if options.get("pack_iron") or options.get("value_smelt"):
        assert not (options.get("pack_iron") and options.get("value_smelt"))
        assert options["iron_ask"] and not options["return_window"] and options["arm"] == "native"
        assert not options["reuse_register"] and options["pair_work"] in ("forward", "reverse")
    if options.get("iron_ask"):
        assert options["follow_miner"] and options["ore_banks"]
        assert options["tool_access"] and options["trade_audit"] and options["journey"]
        assert not any(options[key] for key in ("ore_pair", "refill_pair", "revisit_pair", "request_gate", "queue_audit"))
        if options.get("return_window"):
            assert options["common"] == 2 and options["pair_work"] == "forward" and options["arm"] == "native"
            return "prepared" if options.get("prepared_window") else "elapsed"
        if options.get("defer_sale"):
            return "defer"
        assert options["common"] == 0
        if options.get("paid_unit"):
            return "paid_unit"
        return "lots" if options.get("pack_iron") else "remnant" if options.get("value_smelt") else "ask"
    assert not options.get("return_window")
    if options.get("revisit_pair"):
        assert options["ore_banks"] and options["ore_pair"] and options["follow_miner"] and options["queue_audit"]
        assert options["tool_access"] and options["trade_audit"] and options["journey"] and options["common"] == 2
        return "revisit"
    if options.get("ore_pair"):
        assert options["tool_access"] and options["trade_audit"] and options["journey"]
        assert options["common"] == (2 if options.get("follow_miner") else 1)
        return "outlet"
    if options.get("refill_pair"):
        assert options["tool_access"] and options["trade_audit"] and options["common"] == 1
        return "refill"
    if options.get("request_gate"):
        assert not options.get("tool_access")
        return "care"
    return "access" if options.get("tool_access") else "recover"


def visit_mode(boot, complete):
    actual = [r.split("\t")[2:] for r in boot.get("town", []) if "\tore-policy\t" in r]
    expected = [[kind, "1:" + str(int(boot["revisit"]))] for kind in ("opening", "end")]
    return boot["outlet"] and actual == (expected if complete else expected[:len(actual)])


def return_arm(meta, flag, index, write, seconds):
    """The terminal read of a stopped common generation has no arm and no elapsed interval."""
    if flag not in ("elapsed", "prepared") or index != len(meta["boots"]):
        raise ValueError("Invalid return window")
    if index <= 2:
        if not write or "workPair" in meta or "window" in meta:
            raise ValueError("Invalid common generation")
        return False
    cut = meta["miningCut"]
    parent = meta["boots"][2]["pair"]
    if cut["parent"] != parent or parent["sequence"] != 3:
        raise ValueError("Wrong return parent")
    if "workPair" not in meta:
        # compare() still reads G3 once when follow_production declines the split.
        if (index != 3 or write or seconds != 8 or cut["continue"] is not False or
                "window" in meta or cut["reason"] not in
                ("reconcile", "no paid tool", "no extraction", "check renewal")):
            raise ValueError("Expected only the terminal cold read")
        return False
    match = meta["workPair"]
    arms = match["arms"]
    if (cut["continue"] is not True or "window" not in meta or match["parent"] != parent or
            [arm["name"] for arm in arms] not in (["control"], ["control", flag]) or
            arms[-1]["start"] != parent or "end" in arms[-1] or
            (len(arms) == 2 and ("end" not in arms[0] or arms[0]["indices"] != [3, 4, 5]))):
        raise ValueError("Invalid return arm")
    first = 3 * len(arms)
    if (not first <= index <= first+2 or arms[-1]["indices"] != list(range(first, index+1)) or
            write != (index < first+2) or seconds != (480 if write else 8)):
        raise ValueError("Invalid return period")
    return arms[-1]["name"] == flag


def paid_arm(meta, index, write, seconds):
    """Exactly G1, then two 480 s saves and one cold read per sibling."""
    if index != len(meta["boots"]) or index not in range(7):
        raise ValueError("Unexpected paid comparison index")
    if index == 0:
        if not write or seconds != 6 or "workPair" in meta:
            raise ValueError("Expected fresh admission")
        return False
    trial = index > 3
    fork = meta["workPair"]
    arms = fork["arms"]
    first = 4 if trial else 1
    if (fork["parent"] != meta["boots"][0]["pair"] or fork["parent"]["sequence"] != 1 or
            [a["name"] for a in arms] != (["control", "paid_unit"] if trial else ["control"]) or
            arms[-1]["start"] != fork["parent"] or "end" in arms[-1] or
            (trial and ("end" not in arms[0] or arms[0]["indices"] != [1, 2, 3])) or
            arms[-1]["indices"] != list(range(first, index + 1)) or
            write != (index < first + 2) or seconds != (480 if write else 8)):
        raise ValueError("Wrong paid comparison generation or clock")
    return trial


def compare(lab, args, meta, env, used):
    flag = policy(vars(args))
    setting = "LW_" + flag.upper()
    window = flag in ("elapsed", "prepared")
    audit_order = window or flag in PERSONAL and flag != "ask"
    if not window:
        env[setting] = "0"
    current = meta["boots"][0]["pair"]
    prior = frames(meta["boots"][0])[1]
    lab.require(len(prior["people"]) == args.people, "Wrong initial cohort")
    if args.follow_miner:
        from check_cycle import mining_generation
        lab.require((flag in ("outlet", "revisit", "elapsed", "prepared") and args.common == args.periods == 2) or
                    (flag == "defer" and args.common == 1 and args.periods == 2) or
                    (flag in PERSONAL and flag != "defer" and args.common == 0 and args.periods == 2),
                    "Ordinary mining fork only")
        mining_generation(meta, meta["boots"][0])
    if args.trade_audit:
        from check_trade_audit import imports, roles, rows
        _, debits = imports(rows(meta["boots"][0]), 1, roles(meta))
        lab.require(not any(x["unplaced"] for x in debits), "Unassigned mining shop debit")
        if audit_order:
            from check_trade_audit import iron_orders
            orders = iron_orders(meta["boots"][0], None)
            verified_orders = {current["manifest"]: orders["close"]}

    def child(write, parent, closed, arm=None):
        lab.require(lab.verify_pair() == parent, "Work source drift")
        index = len(meta["boots"])
        lab.launch(meta, args, env, index, write)
        event = meta["boots"][-1]
        opened, end = frames(event)
        delta = difference(closed, opened)
        lab.require(identity(closed) == identity(opened) and not any(
            n for k, n in delta.items() if k not in ("outings", "resting")), "Cold work cohort changed")
        saved = event.get("pair", parent)
        lab.require((not write or saved["sequence"] == parent["sequence"] + 1) and
                    lab.verify_pair() == saved, "Unverified work child")
        if args.trade_audit:
            previous = event["previous"] = lab.verify_pair(previous=True)
            lab.require(previous == (parent if write else meta["boots"][-2]["previous"]),
                        "Changed previous mining generation")
            if audit_order:
                # A sibling inherits its exact saved parent, never the arm run immediately before it.
                orders = iron_orders(event, verified_orders[parent["manifest"]])
                if write:
                    verified_orders[saved["manifest"]] = orders["close"]
        if args.follow_miner and write:
            history = meta if arm is None else arm_path(meta, arm)
            mining_generation(history, history["boots"][-1])
            if audit_order:
                from work_window import replay
                replay(history["boots"])
        return saved, end

    for _ in range(args.common):
        current, prior = child(True, current, prior)
    last_period = args.periods
    if args.follow_miner and flag not in PERSONAL:
        if not lab.follow_production(meta):
            # No eligible continuation. Preserve the normal cold reader and no arms.
            child(False, current, prior)
            return
        lab.continuation_room(used)
        last_period += args.periods
    origin = Parent(lab, current, expected=args.common + 1)
    match = meta["workPair"] = dict(driver=lab.sha(Path(__file__)), parent=origin.pair, arms=[],
                                    files=len(origin.hashes), bytesHeld=sum(map(len, origin.blocks.values())))
    order = ["control", flag]
    if window:
        import work_window
        basis = work_window.opportunity(meta["boots"])
        meta["window"] = dict(basis=basis, anchor=work_window.snapshot(lab), samples=[])
        print("Shared cut", basis, flush=True)
        if not basis["eligible"]:
            order = ["control"]
    if args.pair_work == "reverse":
        order.reverse()
    for i, name in enumerate(order):
        if i:
            origin.restore(lab, current)
            if args.follow_miner:
                lab.continuation_room(used)
        if name == "elapsed":
            work_window.wait(lab, meta, origin, used)
        elif name == "prepared":
            import cold_gap
            env["LW_RETURN_CUT"] = str(cold_gap.prepare(lab, meta, origin, used))
        elif not window:
            env[setting] = str(int(name == flag))
        current, last = origin.pair, prior
        arm = dict(name=name, start=current, indices=[])
        match["arms"].append(arm)
        period, end = args.common, last_period
        while period <= end:
            arm["indices"].append(len(meta["boots"]))
            current, last = child(period < end, current, last, arm)
            period += 1
            if flag in PERSONAL and period == args.periods:
                # Record both normal decisions. The short occupational comparison ends at
                # the first shared-length block even if the worker could continue.
                life = arm_path(meta, arm)
                follow = lab.follow_production(life)
                arm["miningCut"] = life["miningCut"]
                if follow and flag not in SHORT:
                    lab.continuation_room(used)
                    end += args.periods
        arm["end"] = current
        if flag == "elapsed":
            work_window.check_gap(meta)
        elif flag == "prepared":
            import cold_gap
            cold_gap.validate(meta)


def arm_path(data, arm):
    # Each arm includes a common prefix for within-person comparisons only. Never pool the prefix twice.
    events = data["boots"][:data["args"]["common"] + 1]
    events += [data["boots"][i] for i in arm["indices"] if i < len(data["boots"])]
    trial = deepcopy({k: v for k, v in data.items() if k not in ("workPair", "boots")})
    trial["boots"] = deepcopy(events)
    if "miningCut" in arm:
        trial["miningCut"] = deepcopy(arm["miningCut"])
    trial["success"] = data["success"] and "end" in arm
    for i, event in enumerate(trial["boots"]):
        event["physicalIndex"] = event["index"]
        event["index"] = i
    return trial


def paths(data):
    for arm in data["workPair"]["arms"]:
        yield arm["name"], arm_path(data, arm)
