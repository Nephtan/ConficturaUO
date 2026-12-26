"""Fork an ordinary paid period, sequentially, from the exact same local generation."""
from copy import deepcopy
from pathlib import Path

from check_cycle import samples, difference
from matched import Parent


def frames(event):
    ss = list(samples([line.split("\t") for line in event["town"]]))
    assert ss and ss[0]["mark"] == "opening" and ss[-1]["mark"] == "end"
    return ss[0], ss[-1]


def identity(frame):
    return {i: tuple(s[k] for k in ("request", "job", "specialty", "facet", "x", "y", "z", "alive", "receipts"))
            for i, s in frame["people"].items()}


def policy(options):
    if options.get("ore_pair"):
        assert options["tool_access"] and options["trade_audit"] and options["journey"] and options["common"] == 1
        return "outlet"
    if options.get("refill_pair"):
        assert options["tool_access"] and options["trade_audit"] and options["common"] == 1
        return "refill"
    if options.get("request_gate"):
        assert not options.get("tool_access")
        return "care"
    return "access" if options.get("tool_access") else "recover"


def compare(lab, args, meta, env):
    flag = policy(vars(args))
    setting = "LW_" + flag.upper()
    env[setting] = "0"
    current = meta["boots"][0]["pair"]
    prior = frames(meta["boots"][0])[1]
    lab.require(len(prior["people"]) == args.people, "Wrong initial cohort")
    if args.trade_audit:
        from check_trade_audit import imports, roles, rows
        _, debits = imports(rows(meta["boots"][0]), 1, roles(meta))
        lab.require(not any(x["unplaced"] for x in debits), "Unassigned mining shop debit")

    def child(write, parent, closed):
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
        return saved, end

    for _ in range(args.common):
        current, prior = child(True, current, prior)
    origin = Parent(lab, current, expected=args.common + 1)
    match = meta["workPair"] = dict(driver=lab.sha(Path(__file__)), parent=origin.pair, arms=[],
                                    files=len(origin.hashes), bytesHeld=sum(map(len, origin.blocks.values())))
    order = ["control", flag]
    if args.pair_work == "reverse":
        order.reverse()
    for i, name in enumerate(order):
        if i:
            origin.restore(lab, current)
        env[setting] = str(int(name == flag))
        current, last = origin.pair, prior
        arm = dict(name=name, start=current, indices=[])
        match["arms"].append(arm)
        for period in range(args.common, args.periods + 1):
            arm["indices"].append(len(meta["boots"]))
            current, last = child(period < args.periods, current, last)
        arm["end"] = current


def paths(data):
    # Each arm includes a common prefix for within-person comparisons only. Never pool the prefix twice.
    match = data["workPair"]
    for arm in match["arms"]:
        events = data["boots"][:data["args"]["common"] + 1]
        events += [data["boots"][i] for i in arm["indices"] if i < len(data["boots"])]
        trial = deepcopy({k: v for k, v in data.items() if k not in ("workPair", "boots")})
        trial["boots"] = deepcopy(events)
        trial["success"] = data["success"] and "end" in arm
        for i, event in enumerate(trial["boots"]):
            event["physicalIndex"] = event["index"]
            event["index"] = i
        yield arm["name"], trial
