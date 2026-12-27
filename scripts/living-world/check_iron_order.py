"""Bounded Blacksmith checks. Never join siblings or credit a truncated suffix."""
from collections import Counter
import sys

from check_scale import read
from check_trade_audit import audit, iron_orders
from check_work_pair import verify
from work_pair import paths


def controls():
    # Artificial rows only. Stock and the paid allowance are different even at one counter.
    def witness(stage, state, gen=-1):
        actor = 0 if stage in ("read", "end") else 521
        clock, mode, n, left = state
        return f"0 ironorder {stage} 56 {actor} {gen} {clock} {mode} {n} 16 {left} False"

    def cut(gen, start, tail, end):
        records = [f"0 opened 56 Blacksmith {4 if gen else 1} {start[0]} Local 10000",
                   witness("read", start, int(bool(gen))), *tail, witness("end", end), "0 flush 0 10000000 22 True"]
        return dict(town=[line.replace(" ", "\t") for line in records], index=gen,
                    save=True, rows=[dict(kind=k, saves=int(k == "saved")) for k in ("started", "end", "saved")],
                    strategies=["dual"])

    def receipt(kind, n, a, b, success=True):
        def moment(phase, state, paid):
            bought = kind == "Training"
            consumed = paid and not bought
            units = n if not consumed else 0
            gold = 5*n if bought else n
            cash = 130 if not paid else 130 + (-gold if bought else gold)
            return [witness(phase, state),
                    f"0 cash 521 {phase} {kind} 56 99 {'-' if consumed else 'IronIngot'} {n} {gold} "
                    f"0 {cash} 0 {units} {paid == bought} 0 Blacksmith",
                    f"0 shelf 521 {phase} 56 99 8 IronIngot 7154 0 {state[2]} 16 5 {state[0]}"]
        return moment("before", a, False) + moment("after" if success else "refused", b, success)

    a, b, c = ((10, "deficit", n, 0) for n in (16, 11, 15))
    first = cut(0, a, receipt("Training", 5, a, b) + receipt("Sale", 4, b, c), c)
    p = iron_orders(first, None)
    assert [(t["fill"], t["retail"], t["surplus"]) for t in p["receipts"]] == [(0, 5, 0), (4, 0, 0)]
    opened, used, spent = ((99, "standing", n, left) for n, left in ((13, 16), (16, 5), (16, 0)))
    service = ["0 refresh 521 56 Blacksmith 10 99", witness("refresh", opened)]
    second = cut(1, c, service + receipt("Sale", 14, opened, used), used)
    r = iron_orders(second, p["close"])
    assert len(r["refresh"]) == 1
    x, = r["receipts"]
    assert (x["fill"], x["surplus"], x["liquid"]) == (3, 11, 14)
    no_room = "0 bid 521 56 Blacksmith 101 IronIngot 6 0 insufficientRoom"
    third = cut(2, used, [no_room] + receipt("Sale", 5, used, spent), spent)
    s = iron_orders(third, r["close"])
    assert s["evaluations"][0][-2:] == ("insufficientRoom", 1) and s["receipts"][0]["surplus"] == 5
    kept = cut(3, spent, ["0 refresh 521 56 Blacksmith 99 99", witness("refresh", spent)], spent)
    assert iron_orders(kept, s["close"])["close"] == s["close"]
    branch = cut(2, used, receipt("Sale", 4, used, used, False), used)
    assert not iron_orders(branch, r["close"])["receipts"]
    short = dict(third, forced=True, town=third["town"][:-2] + ["0\tflush\t0\t10000000\t22\tFalse"])
    tail = iron_orders(short, r["close"], False)
    assert not tail["close"] and tail["receipts"] == s["receipts"]

    def rejects(boot, parent, complete=True):
        try:
            iron_orders(boot, parent, complete)
        except (AssertionError, IndexError, KeyError, ValueError):
            return
        raise AssertionError("Accepted a conflicting witness")

    rejects(branch, s["close"])
    rejects(kept, r["close"])
    rejects(short, r["close"])
    rejects(cut(1, c, service + receipt("Sale", 14, opened, spent), spent), p["close"])
    rejects(cut(1, c, service + receipt("Sale", 14, opened, (99, "standing", 15, 4)),
                (99, "standing", 15, 4)), p["close"])
    rejects(cut(1, c, ["0 refresh 521 56 Blacksmith 10 10", witness("refresh", opened)], opened), p["close"])
    rejects(cut(2, used, [no_room.replace(" 6 ", " 5 ")], used), r["close"])
    rejects(cut(2, used, receipt("Sale", 1, used, used), used), r["close"])
    rejects(cut(2, used, receipt("Sale", 1, used, spent, False), spent), r["close"])
    rejects(cut(2, used, receipt("Sale", 8, used, spent), spent), r["close"])
    ended = dict(third, forced=True, rows=third["rows"][:-1])
    observed = iron_orders(ended, r["close"], False)
    assert observed["receipts"] == s["receipts"] and not observed["close"]
    rejects(ended, r["close"])
    rejects(dict(third, forced=True), r["close"])
    rejects(dict(ended, pair={}), r["close"], False)
    rejects(dict(ended, publication={}), r["close"], False)
    rejects(dict(ended, book={}), r["close"], False)
    rejects(dict(ended, town=short["town"][:-1]+third["town"][-1:]), r["close"], False)
    rejects(dict(ended, rows=third["rows"]), r["close"], False)
    # New periods change only issuance. A previously saved, larger balance remains valid.
    start = (99, "standing", 16, 10)
    legacy = (99, "standing", 16, 16)
    probe = lambda boot: dict(boot, batchSurplus=10)
    fresh = iron_orders(probe(cut(0, start, [], start)), None)
    assert fresh["close"][56][-1] == 10
    earned = iron_orders(probe(cut(1, c, [service[0], witness("refresh", start)], start)), p["close"])
    assert earned["close"] == fresh["close"]
    before = iron_orders(cut(0, legacy, [], legacy), None)["close"]
    assert iron_orders(probe(cut(1, legacy, [], legacy)), before)["close"] == before
    rejects(probe(cut(0, legacy, [], legacy)), None)
    rejects(probe(second), p["close"])
    rejects(probe(cut(1, start, [], start)), before)
    rejects(dict(first, batchSurplus=9), None)
    count = 21
    for source, parent in [(first, None), (second, p["close"]), (kept, s["close"])]:
        for i, line in enumerate(source["town"]):
            broken = list(source["town"])
            del broken[i]
            rejects(dict(source, town=broken), parent)
            count += 1
            cells = line.split("\t")
            if cells[1] == "cash":
                for offset in (2, 5, 6, 8, 9, 11, 12):
                    wrong = list(cells)
                    wrong[offset] = str(int(wrong[offset]) + 1)
                    changed = list(source["town"])
                    changed[i] = "\t".join(wrong)
                    rejects(dict(source, town=changed), parent)
                    count += 1
    print("synthetic migration, shortage, mixed, exhausted, refusal, sibling, truncated and", count, "rejections")


def report(data):
    from work_window import records_tickets
    assert records_tickets(data["args"])
    assert "Blacksmith" in data["tradeAudit"]
    verify(data)
    for arm, life in (paths(data) if data.get("workPair", {}).get("arms") else [("prefix", data)]):
        proof = audit(life)
        assert not proof["unplaced"]
        parent = None
        for b in life["boots"]:
            index = b["index"]
            if index < len(proof["stages"]):
                state = proof["stages"][index]["ironOrder"]
                parent = state["close"]
                label = "saved" if b["save"] else "read"
            else:
                assert not life["success"] and index == len(life["boots"])-1
                state = iron_orders(b, parent, False)
                assert not state["close"]
                label = "unverified-write" if b["town"][-1].endswith("\tTrue") else "unsaved"
            n = Counter(a[1] for a in state["opening"].values())
            assert sum(n.values()) == 33
            reasons = Counter()
            for e in state["evaluations"]:
                reasons[e[-2]] += e[-1]
            print(proof["world"], arm, index, label, n, "clock changes", state["refresh"],
                  "quote calls", reasons, "grouped", len(state["evaluations"]))
            for r in state["receipts"]:
                print(label, r)


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:]:
        for path in sys.argv[1:]:
            report(read(path))
    else:
        controls()
