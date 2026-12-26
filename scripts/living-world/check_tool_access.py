"""H24/H36. Follow each ordinary tool trip. Never infer a return from a route request."""
from collections import Counter
import json
import sys

from check_cycle import read
from check_work_pair import rows, report
from shop_scope import kits
from work_pair import paths
from tool_access import pin

tools = set().union(*kits.values()) | {"Scissors"}
access = {"tool-roads", "no-tool-road", "preview-start", "preview-work", "tool-boundary",
          "far-tool", "tool-return", "tool-return-blocked"}


def bit(value):
    assert value in ("True", "False")
    return value == "True"


def observe(boot, actor, limit):
    events = rows(boot)
    active = boot["access"]
    checks, purchases, starts, use, earnings = [], [], [], [], []
    local, gate, road = None, None, None
    latest = None
    for seq, v in enumerate(events):
        t = int(v[0])
        if t > limit:
            continue
        if v[1] == "direct" and int(v[3]) == actor and v[8] == "paid":
            earnings.append((seq, t, "peer", v[5], int(v[7])))
        if v[2] != str(actor):
            continue
        if v[1] in ("state", "act"):
            latest = tuple(map(int, v[8:12] if v[1] == "state" else v[4:8]))
            if road and road.get("returnRequested") and road.get("arrival") and latest == road["origin"]:
                road["returned"] = t
                road = None
        if v[1] == "cash" and v[3] == "after":
            if v[4] in ("Sale", "Recovery"):
                earnings.append((seq, t, v[4], v[7], int(v[9])))
            if v[4] in ("Purchase", "Practice", "Training") and v[7] in tools:
                assert bit(v[14]) and int(v[8]) == 1 and int(v[9]) > 0
                receipt = dict(row=seq, ms=t, vendor=int(v[5]), serial=int(v[6]), kind=v[7],
                               price=int(v[9]), uses=int(v[15]), deal=v[4], distant=False)
                if road and road.get("selected") == receipt["vendor"] and not road.get("returnRequested"):
                    assert "bought" not in road
                    receipt["distant"] = True
                    road["bought"] = receipt
                purchases.append(receipt)
        if v[1] == "swing":
            use.append((seq, t, int(v[3]), int(v[4]), int(v[5]), v[7], "miss" if bit(v[10]) else "hit"))
        if v[1] == "recipe" and v[3] == "end":
            use.append((seq, t, int(v[5]), None, int(v[6]), v[4], "attempt"))
        if v[1] == "route" and road and road.get("selected"):
            stage = "back" if road.get("returnRequested") else "out"
            if v[3] in ("arrived", "no-route", "interrupted", "passage"):
                road["travel"].append((t, stage, v[3], int(v[4])))
                if stage == "back":
                    if v[3] == "arrived":
                        road["arrival"] = t
                    if v[3] in ("interrupted", "no-route"):
                        road["stopped"] = v[3]
                        road = None
        if v[1] != "reason":
            continue
        tag, detail = v[3:5]
        fields = detail.split(":")
        if tag == "access-local":
            local = dict(ms=t, need=fields[0], finished=bit(fields[1]))
            starts.append(local)
            gate = road = None
        if tag == "access-public":
            need, first, second, *place = fields
            assert local is not None and local["need"] == need and local["finished"] == bit(first)
            assert "public" not in local and len(place) == 4
            gate = dict(ms=t, local=bit(first), public=bit(second), need=need, origin=tuple(map(int, place)),
                        preview=[], travel=[])
            local["public"] = bit(second)
            checks.append(gate)
            road = None
        if tag not in access:
            continue
        assert active and gate and gate["local"] and gate["public"], (t, tag, gate)
        if tag == "tool-roads":
            assert gate["need"] == detail and "start" not in gate and latest == gate["origin"]
            road = gate
            road["start"] = t
            continue
        assert road is gate
        if tag == "preview-work":
            host, back, expanded, status, length = fields
            assert (status == "path") == (int(length) >= 0)
            road["preview"].append((t, int(host), bit(back), int(expanded), status, int(length)))
        elif tag == "no-tool-road":
            road["unplaced"] = t
            road = None
        elif tag == "far-tool":
            host = int(detail)
            assert {x[2] for x in road["preview"] if x[1] == host and x[4] == "path"} == {True, False}
            road.update(selected=host, selectedMs=t)
        elif tag in ("tool-return", "tool-return-blocked"):
            assert road["origin"][1:] == tuple(map(int, detail.split("/"))) and road.get("selected")
            if tag == "tool-return":
                road["returnRequested"] = t
            else:
                road["blocked"] = t
                road = None
    for p in purchases:
        p["use"] = [u for u in use if u[0] > p["row"] and u[2] == p["serial"]]
        # Later receipts are independent observations. Only the lot ledger can link them to a tool.
        p["laterReceipts"] = [x for x in earnings if p["use"] and x[0] > p["use"][0][0]]
    stages = Counter(local=len(starts), completeLocal=sum(x["finished"] for x in starts),
                     checkedPublic=len(checks), completeBoth=sum(x["local"] and x["public"] for x in checks))
    for tag in ("start", "unplaced", "selected", "bought", "returnRequested", "arrival", "returned",
                "blocked", "stopped"):
        stages[tag] = sum(tag in x for x in checks)
    return dict(actor=actor, physical=boot.get("physicalIndex", boot["index"]), ms=limit,
                enabled=active, stages=stages, purchases=purchases, starts=starts, checks=checks)


def compare(data):
    assert data["args"]["tool_access"] and data["choices"]["reference"] == pin
    assert data["choices"]["policy"] == "access"
    a = data["args"]
    elapsed = a.get("return_window")
    conditional = a.get("follow_miner") and (a.get("ore_pair") or elapsed)
    personal = a.get("iron_ask")
    follow = a.get("follow_miner") and not conditional and not personal
    if personal:
        assert a["follow_miner"] and a["common"] == (2 if elapsed else 1 if a.get("defer_sale") else 0)
        assert a["pair_work"] and data["ironAsk"]
        assert not data["tradeAudit"]["pair"] and a["journey"] and a["continuity"]
    if follow:
        assert not a["pair_work"] and not a["common"] and not a["refill_pair"] and "workPair" not in data
        assert not data["tradeAudit"]["pair"] and a["journey"] and a["continuity"]
    outlet = a.get("ore_pair")
    if outlet:
        assert not follow and not a["refill_pair"] and not data["tradeAudit"]["pair"]
        assert a["journey"] and a["continuity"] and a["pair_work"] and data["outlet"]
        assert a["common"] == (2 if conditional else 1)
    if a.get("refill_pair") or follow or outlet or personal:
        if not follow and not outlet and not personal:
            assert a["common"] == 1 and data["tradeAudit"]["pair"]
        assert all(b["access"] for b in data["boots"])
        for boot in data["boots"]:
            for v in rows(boot):
                if v[1] == "bid" and v[9] == "refillLine":
                    assert (follow or outlet or personal or boot["refill"]) and v[4] == "Blacksmith" and v[6] == "IronIngot"
                    assert 0 < int(v[7]) <= int(v[8]) <= 4*int(v[7])
    if a["common"]:
        assert a["trade_audit"] and a["common"] == (2 if conditional else 1)
        assert a["periods"] == 2 and a["seconds"] == (480 if outlet or personal else 240)
        assert a["keep_register"] and not a["roster"] and data["input"]["originalAccounts"] == 0
    if follow:
        from check_window import inspect as window
        history = window(data)
        if not data["success"]:
            return dict(complete=False, stop=data.get("stop"), arms={}, saved=sum("pair" in b for b in data["boots"]))
        audited = dict(arms={"life": history["audit"]}, sameElapsed=[])
    else:
        audited = report(data)
    people = {int(v[2]): v[4:7] for v in rows(data["boots"][0]) if v[1] == "state"}
    assert len(people) == data["args"]["people"]
    result = dict(people=people, complete=data["success"], stop=data.get("stop"), arms={},
                  matching=audited["sameElapsed"])
    if not follow and "workPair" not in data:
        return result
    for name, trial in ([("life", data)] if follow else paths(data)):
        branch = audited["arms"][name]
        periods = result["arms"][name] = dict(gaps=branch["gaps"], tools=branch["tools"], work=[], reads=[])
        if (a["common"] or follow or personal) and trial["success"]:
            from check_trade_audit import inspect, roles
            clocks = {}
            for i, b in enumerate(trial["boots"]):
                stage = inspect(b, clocks, roles(data), data["flow"]["articleAfterSale"])
                assert not any(x["unplaced"] for x in stage["charges"])
                if i:
                    assert b["previous"] == trial["boots"][i-(1 if b["save"] else 2)]["pair"]
        for b in trial["boots"][1:]:
            end = max((int(v[0]) for v in rows(b)), default=0)
            part = dict(full=[observe(b, actor, end) for actor in people])
            if b["save"]:
                periods["work"].append(part)
                for item in result["matching"]:
                    if item["period"] == b["index"]:
                        limit = item["results"][name]["observedMs"]
                        part["sameTime"] = [observe(b, actor, limit) for actor in people]
            else:
                periods["reads"].append(part)
    return result


if __name__ == "__main__":
    good = True
    for file in sys.argv[1:]:
        a = compare(read(file))
        print(json.dumps(a, indent=2, default=str))
        good &= a["complete"] and not any(x["gaps"] for x in a["arms"].values())
    sys.exit(0 if good else 1)
