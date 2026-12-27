"""Reconcile both registered four-person lives. Keep each physical start and each conditional path separate."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import gzip
import json
import sys

from check_cycle import mining, samples
from check_delivery import calendar, rows
from check_local_demand import exchange
from check_provenance import renewal_tickets
from check_trade_audit import audit
from check_walks import analyze
from check_window import orders
from check_work_pair import audit_path, verify
from work_pair import paths
import work_first_town

CANDIDATE = "9a17114364a4c1da18c58cc57cc84a45095914d2"
DIGEST = {
    265: "ef8ccd1e96ceb28daba6acfc7b3e0c691097dd54b92528240a6b2d170a113a2a",
    266: "46c34f4aee78009bd8a8e5759986b5d1d08ef5abf2bac78478e012ae4c1b41e6",
    267: "4eebcf94257495c717112364368a174fdec21b9094d4302b69ecc09abdd23b57",
    268: "46943bf5d9c4f1c74c6259372ff44ad2e5a012eda7a7078e8413348ae790734c",
}


def receipt(folder, number):
    raw = gzip.decompress((folder / ("lw%d.json.gz" % number)).read_bytes())
    assert sha256(raw).hexdigest() == DIGEST[number]
    data = json.loads(raw)
    assert data["args"]["label"] == "lw%d" % number
    assert data["input"]["originalAccounts"] == 0 and data["input"]["included"] == 19
    work_first_town.verify(data)
    return data


def market(work):
    adverts, paid, decisions = [], [], []
    for b in work:
        result = orders(b, True)
        assert not result["unknown"]
        for o in calendar(b):
            ticket = exchange(b, o)
            adverts.append((b["index"], o["item"], o["quantity"], o["ask"], o["end"],
                            o["protectedMs"], o["ceilingMs"], o["calls"]))
            if not ticket:
                continue
            paid.append((ticket["boot"], ticket["serial"], ticket["units"], ticket["gold"]))
            # A valuation, approach, fresh check and actual payment may all share a tick.
            call, = [c for c in result["calls"] if c["buyer"] == 530 and c["owner"] == 521 and
                     c["opened"] == o["opened"] and c["caller"] == "settlement" and c["result"] == "chosen"]
            assert call["inWindow"] and 60000 <= ticket["ageMs"] < 300000
            assert (call["units"], call["gold"]) == (ticket["units"], ticket["gold"])
            gates, choice = dict(call["steps"]), call["decision"]["recipe"]
            held = gates["unmixed"]
            if held:
                term, = [t for t in call["terms"] if t["recipe"] == choice]
                draw = max(0, term["units"] - call["units"])
                assert gates["valued"] == 5 * held and draw <= held
                value = min(1, term["chance"]) * term["bid"] - call["gold"] - draw*5
                assert term["gain"] > 0 and abs(value - term["replacement"]/term["uses"] - term["gain"]) < 1e-9
            decisions.append((ticket["boot"], ticket["paid"], ticket["ageMs"], choice, gates["basic"], held))
    return adverts, paid, decisions


def smith(work, proof, bought):
    # Customer and downstream balance, independently from the miner's sales history.
    costs, receipts, previous, peers = Counter(), Counter(), 0, 0
    for b in work:
        for v in rows(b):
            if v[1:4] == ["cash", "530", "after"]:
                costs[v[4]] += int(v[9])
                if v[4] in ("Sale", "Recovery"):
                    receipts[b["index"], int(v[6]), int(v[5]), v[4], int(v[9])] += 1
            if v[1:4] == ["direct", "530", "521"] and v[8] == "paid":
                peers += int(v[7])
        net = costs["Sale"] + costs["Recovery"] - costs["Training"] - costs["Practice"] - peers
        assert proof["cashByCut"][b["index"]][530]["cashNet"] == net
    assert peers == sum(p[3] for p in bought)
    projects, used, revenue = Counter(), Counter(), Counter()
    for p in proof["consumedBySmith"]["attempts"]:
        used.update({q["item"]: q["consumed"] for q in p["inputs"] if q["source"] == "peer"})
        s = p["settlement"]
        projects[p["product"], "failed" if not p["completed"] else "held" if not s else s["kind"]] += 1
        if s:
            key = s["boot"], p["completed"], s["shop"], s["kind"], s["paid"]
            assert receipts[key] == 1
            receipts[key] -= 1
            revenue[p["product"], s["kind"]] += s["paid"]
            if p["boot"] <= 2 < s["boot"]:
                previous += s["paid"]
    assert not +receipts
    for k, lot in proof["consumedBySmith"]["openIron"].items():
        if lot["source"] == "peer":
            used[k] += lot["units"]
    assert used == sum((Counter({k: n}) for _, k, n, _ in bought), Counter())
    return dict(earned=net, costs=costs, inputs=peers, transferredFromG3=previous,
                results=sorted(projects.items()), proceeds=sorted(revenue.items()))


def last_ten(trial):
    """Walk the last lw267 bill backwards, independently of the forward mining reducer."""
    b = trial["boots"][4]
    log = rows(b)
    ticket = b["book"]["people"]["521"]["live"][-1]
    assert ticket[1:7] == ["Sale", 530, 1073758037, 10, 2, 0]
    code = str(ticket[3])
    # The smith used eight from a mixed ten. The trace has stack quantities, no order within it.
    assert [(v[3], v[6]) for v in log if v[1:3] == ["input", "530"] and v[4] == code] == [
        ("try", "10"), ("end", "2")]
    cold = next(samples(rows(trial["boots"][-1])))
    assert cold["assets"][int(code)][:5] == ("530", "pack", code, "IronIngot", "2")
    assert cold["assets"][1073758394][7] == "38"
    sink, ore, charges = {code: 10}, {}, Counter()
    for i in reversed(range(len(log))):
        v = log[i]
        if v[2:3] != ["521"]:
            continue
        if v[1] == "merge" and v[3] in sink:
            assert sink.pop(v[3]) == int(v[4]) + int(v[6]) == int(v[9]) and v[5] not in sink
            sink[v[3]], sink[v[5]] = int(v[4]), int(v[6])
        if v[1] != "made":
            continue
        if v[3] in sink:
            assert v[4:8] == ["IronIngot", "2", "7154", "Smelt"] and sink.pop(v[3]) == 2
            before, after = log[i-1], log[i+1]
            assert before[1:5] == ["use", "521", "ore", "before"] and before[6:9] == ["IronOre", "1", "6585"]
            assert after[1:8] == ["use", "521", "ore", "after", before[5], "IronOre", "0"]
            assert before[5] not in ore
            ore[before[5]] = 2
        elif v[3] in ore:
            assert v[4:8] == ["IronOre", "1", "6585", "Gather"]
            swing = log[i+2]
            assert log[i+1][1] == "deplete" and swing[1:3] == ["swing", "521"]
            assert int(swing[4]) == int(swing[5]) + 1
            charges[int(swing[3])] += ore.pop(v[3])
    assert not sink and not ore and charges == {1073757993: 4, 1073758394: 6}
    return charges


def shares(sale, births, tools):
    """Rejoin finished units to paid tool lifetimes. One charge need not make two ingots."""
    portions, visited = Counter(), set()
    inputs = set(sale["extraction"])
    assert len(inputs) == len(sale["extraction"]) and sale["traced"]
    for ref in inputs:
        if ref in visited:
            continue
        batch = births[ref]
        group = batch["charged"]
        assert ref in group and batch["product"] == sale["product"]
        assert set(group) <= inputs and not set(group) & visited
        assert all(births[q] is batch for q in group)
        visited.update(group)
        assert 0 < batch["units"] <= sale["units"]
        owners = set()
        for boot, line, tool, ore in group:
            lifetime, = [t for t in tools if t["item"] == tool and t["at"][0] <= boot and
                         ("breakAt" not in t or boot <= t["breakAt"][0])]
            assert lifetime["at"] < sale["at"] and (boot, line) < (batch["boot"], batch["birth"])
            assert (batch["boot"], batch["assembledMs"]) <= sale["at"]
            owners.add(lifetime["index"])
        if len(owners) == 1:
            portions[owners.pop()] += 2 * batch["units"]
        elif len(group) == 2 and batch["units"] == 1:
            # The only observed combination is two single 0x19B7 fragments.
            portions.update(owners)
        else:
            # Another smelt failure can halve a previous combination before rejoining.
            # The lost piece has no reliable source across different tool lifetimes.
            return None
    assert sum(portions.values()) == 2 * sale["units"] and set(portions) == set(sale["charges"])
    return portions


def resumed_output(trial, life, books):
    """Prospective paid-production link only. Requires caller's path, trade and cold checks."""
    from ore_inputs import extraction
    assert trial["success"] and life["saved"] == len(books) and not life["gaps"]
    verified = renewal_tickets(books, life)
    if not verified:
        return [], []
    boots = trial["boots"][:life["saved"]]
    assert len(boots) + 1 == len(trial["boots"]) and not trial["boots"][-1]["save"]
    births = {}
    for grade in {s["product"][:-5] for s in life["sales"]}:
        ore = extraction(dict(trial, boots=boots), life["miner"], grade=grade)
        assert not ore["gaps"]
        for batch in ore["ingots"].values():
            for ref in batch["charged"]:
                assert ref not in births
                births[ref] = batch
    issued = {x[0]: x for book in books for x in book["live"]}
    purchases = [k for k, x in sorted(issued.items()) if x[1] == "Purchase"]
    paid = [k for k, x in sorted(issued.items()) if x[1] == "Sale"]
    result, unresolved = [], []
    for bill, sale in zip(paid, life["sales"], strict=True):
        portions = shares(sale, births, life["tools"])
        if portions is None:
            unresolved.append(dict(sale=bill, stack=sale["item"], reason="loss across tool lifetimes"))
            continue
        # One sale is one economic event. Never multiply its gold by the number of origins.
        links = []
        for purchase, tool, funds, cost, strict in verified:
            i = purchases.index(purchase)
            if not portions[i]:
                continue
            assert bill > purchase and life["tools"][i]["earnedReplacement"] and funds >= cost
            assert life["tools"][i]["item"] == tool and life["tools"][i]["uses"] > life["tools"][i]["left"]
            assert (bill in strict) == (len(portions) == 1)
            links.append(dict(purchase=purchase, tool=tool, newHalfUnits=portions[i],
                              attributable=sale["gold"] if bill in strict else None))
        if links:
            result.append(dict(sale=bill, stack=sale["item"], units=sale["units"], sourceHalfUnits=dict(portions),
                               goldForStack=sale["gold"], replacements=links))
    return result, unresolved


def reconcile(trial):
    proof = audit_path(trial)
    trade, life = audit(trial), mining(trial)
    work = trial["boots"][:life["saved"]]
    assert not (proof["gaps"] or life["gaps"] or trade["unplaced"])
    books = [b["book"]["people"]["521"] for b in work]
    for b in work:
        assert b["publication"]["sequence"] == b["book"]["sequence"] == b["pair"]["sequence"]
    renewed = renewal_tickets(books, life)
    adverts, paid, decisions = market(work)
    assert paid == [(s["at"][0], s["item"], s["units"], s["gold"]) for s in life["sales"] if s["buyer"] == 530]
    shop = [r for s in trade["stages"][:len(work)] for r in s["ironOrder"]["receipts"] if r["actor"] == 521]
    fill, surplus = (sum(r[k] for r in shop) for k in ("fill", "surplus"))
    assert all(r["units"] == r["liquid"] == r["fill"] + r["surplus"] for r in shop)
    gross = sum(s["gold"] for s in life["sales"])
    spent = sum(t["gold"] for t in life["tools"])
    end = life["statements"][-1]
    assert gross - spent == end["netEarned"] == end["cash"] + end["bank"] - 1000
    assert proof["throughLastSave"][521]["cashNet"] == gross - spent
    closing = list(samples(rows(work[-1])))[-1]
    if trial["success"]:
        opening = next(samples(rows(trial["boots"][-1])))
        assert closing["assets"] == opening["assets"] and closing["lots"] == opening["lots"]
    held = [(k, v[3], v[4]) for k, v in closing["assets"].items() if v[0] == "521" and
            (v[3].endswith(("Ingot", "Ore")) or v[3] in ("Pickaxe", "Shovel"))]
    links, unresolved = resumed_output(trial, life, books) if trial["success"] else ([], [])
    return dict(complete=trial["success"], saved=len(work), net=end["netEarned"], pocket=end["cash"], bank=end["bank"],
                paidOutputLinks=links, unresolvedProvenance=unresolved,
                gross=gross, spent=spent, filled=fill, surplus=surplus, charges=life["charged"], renewed=renewed,
                held=held, postings=adverts, peer=paid, decisions=decisions, smith=smith(work, proof, paid))


def openings(trial):
    # Rebuild ordinary stock at comparisons, including calls where the shop list was empty.
    held, checks = 0, []
    for boot in trial["boots"][:5]:
        frames = list(samples(rows(boot)))
        def available(frame):
            return sum(int(v[4]) for v in frame["assets"].values()
                       if v[:2] == ("530", "pack") and v[3] == "IronIngot")
        assert available(frames[0]) == held
        log = rows(boot)
        for i, v in enumerate(log):
            if v[2:3] != ["530"]:
                continue
            if v[1] == "made" and v[4] == "IronIngot":
                held += int(v[5])
            elif v[1] == "recipe":
                # Follow the full native input snapshots and verify with the independent allocation.
                count, j = 0, i + 1
                while j < len(log) and log[j][1:4] == ["input", "530", v[3]]:
                    assert log[j][5] == "IronIngot"
                    count += int(log[j][6])
                    j += 1
                if v[3] == "try":
                    assert held == count
                else:
                    assert held >= count
                    held = count
            elif v[1:4] == ["contact", "530", "521"] and v[6] == "compare" and v[9] == "5":
                if 60*10**7 <= int(v[5])-int(v[4]) < 300*10**7:
                    checks.append((boot["index"], int(v[0]), held))
        assert available(frames[-1]) == held
    return checks


def challenge_shares():
    # A deleted serial may be reused. Split by paid lifetime, never by item ID alone.
    tools = [dict(index=0, item=41, at=(0, 1), breakAt=(0, 50)), dict(index=1, item=41, at=(1, 1))]
    old, other, new = (0, 9, 41, 81), (0, 10, 41, 82), (1, 10, 41, 81)
    batch = dict(product="IronIngot", units=1, boot=1, birth=19, assembledMs=104)
    sale = dict(batch, traced=True, at=(1, 140), charges={0: 1, 1: 1})

    def share(*refs):
        part = dict(batch, charged=list(refs))
        return shares(dict(sale, extraction=list(refs)), {r: part for r in refs}, tools)

    assert share(old, new) == share(new, old) == {0: 1, 1: 1}
    assert share(old, other, new) is None
    for refs in ((old, old), (new,), (old, (1, 21, 41, 81))):
        try:
            share(*refs)
        except AssertionError:
            continue
        raise AssertionError("Inconsistent provenance accepted")


def inspect(folder):
    challenge_shares()
    runs = {n: receipt(folder, n) for n in DIGEST}
    reference = runs[265]
    for n, data in runs.items():
        assert dict(data["args"], label="lw265") == reference["args"]
        for key in ("input", "dataTree", "probes", "workFirst"):
            assert data[key] == reference[key]
        if n < 267:
            assert not data["success"] and len(data["boots"]) == 1 and "pair" not in data["boots"][0]
            continue
        assert data["head"] == CANDIDATE and data["success"]
        verify(data)
        assert all(b["audited"] and not b.get("forced") and all(r["clients"] == 0 for r in b["rows"])
                   for b in data["boots"])
        branches = dict(paths(data))
        assert list(branches) == (["control", "prepared"] if n == 267 else ["control"])
        for name, trial in branches.items():
            audit = reconcile(trial)
            assert not audit["unresolvedProvenance"]
            walk = analyze(trial)
            assert len(walk) == 6 and all(w["complete"] for w in walk)
            initial = next(s for s in walk[1]["service"] if s["actor"] == 521 and s["need"] == "DiggingTool")
            leg, = [s for s in walk[1]["segments"] if s["serial"] == initial["link"]]
            assert initial["samePersonAndPlace"] and initial["at"] == leg["goal"] == (1, 2728, 3284, 0)
            assert leg["epoch"] == initial["epoch"] and leg["counts"]["traversed"] == 55
            assert initial["payments"] == [("Purchase", 12)]
            print(n, name, json.dumps(audit))
            if n == 267 and name == "prepared":
                assert audit["renewed"] == [(12, 1073758394, 33, 22, [])]
                assert audit["decisions"][3][3:] == ("WoodenKiteShield", 0, 3)
                assert audit["net"] == 15 and audit["smith"]["earned"] == 83
                reverse = last_ten(trial)
                link, = audit["paidOutputLinks"]
                replacement, = link["replacements"]
                assert replacement["purchase"] == 12 and link["stack"] == 1073758037
                assert link["goldForStack"] == 2 and replacement["attributable"] is None
                assert replacement["newHalfUnits"] == 12 and link["sourceHalfUnits"] == {
                    0: 2*reverse[1073757993], 1: 2*reverse[1073758394]}
                print("Mixed-stack control only, original strict result unchanged", reverse)
            elif n == 267:
                assert not audit["paidOutputLinks"]
                assert not audit["renewed"] and (audit["charges"], audit["net"], audit["smith"]["earned"]) == (41, 30, -26)
            else:
                assert not audit["paidOutputLinks"]
                trace = openings(trial)
                assert [held for period, _, held in trace if period == 2] == [2, 1, 1, 0, 0, 0, 0]
                assert len(trace) == 15 and max(x[2] for x in trace) == 2
                assert (audit["charges"], audit["net"], audit["smith"]["earned"]) == (24, 9, -80)
                assert not audit["renewed"] and audit["filled"] == 11 and audit["surplus"] == 0
                print("Five-unit checks", trace)
    assert runs[267]["miningCut"]["parent"]["manifest"] != runs[268]["miningCut"]["parent"]["manifest"]


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("Requires assertions")
    inspect(Path(sys.argv[1] if len(sys.argv) > 1 else "docs/living-world/evidence"))
