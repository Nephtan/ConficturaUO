"""M1-51. Closed four-person receipts only. Count once per physical interval, including forced cuts."""
from collections import Counter
from pathlib import Path

from check_cycle import read
from check_work_pair import rows
from iron import trace
from work_pair import paths


def books(log):
    shops = {int(r[3]): r for r in log if r[1:3] == ['ironorder', 'read']}
    assert len(shops) == 33
    orders = [r for r in shops.values() if r[7] == 'standing']
    assert sum(int(r[9]) for r in shops.values()) == 1799
    assert len(orders) == 15 and sum(int(r[10]) for r in orders) == 850
    assert shops[65610][7:11] == ['deficit', '65', '65', '0']


def offers(data, include, recent):
    lineage = trace(data)
    output = Counter()
    training = []
    holdings = {}
    history = []

    def buy(item, n, source):
        assert item not in holdings and n > 0
        holdings[item] = (n, source)

    for j, boot in enumerate(data['boots']):
        log = rows(boot)
        if recent and j == 0:
            books(log)
        asks = {a['openedUtc']: a for a in lineage['asks'] if a['boot'] == j and a['owner'] == 521}
        assert len(asks) == sum(r[1:4] == ['market', '521', 'posted'] and r[8] == 'IronIngot' for r in log)
        count = j in include
        if count:
            output.update(f'end/{a["end"]}' for a in asks.values())
            output['postings'] += len(asks)
        attempts = iter(t for t in lineage['attempts'] if t['boot'] == j)
        active, inspected, valued, seen = None, None, None, set()
        for seq, v in enumerate(log):
            tag = v[1]
            if tag == 'stamp':
                stamp = int(v[3])
            elif tag == 'ironorder' and v[3] == '65610':
                assert v[7] == 'deficit'
                stock = int(v[8])
            elif tag == 'direct' and v[2:4] == ['530', '521'] and v[8] == 'paid':
                assert v[5] == 'IronIngot'
                buy(v[4], int(v[6]), 'peer')
                if count:
                    output.update(payments=1, units=int(v[6]), paid=int(v[7]))
            elif recent and tag == 'cash' and v[5] == '65610' and v[2] in ('521', '530'):
                assert log[seq - 1][1:5] == ['ironorder', v[3], '65610', v[2]]
                if v[3] == 'before':
                    ticket = v
                    before = stock
                    continue
                assert ticket[2] == v[2] and ticket[4:7] == v[4:7] and ticket[8:11] == v[8:11]
                is_iron = ticket[7] == 'IronIngot'
                changed = stock - before
                if not is_iron or v[3] != 'after':
                    assert changed == 0
                elif v[2] == '521':
                    assert v[4] == 'Sale' and changed == int(v[8]) == int(v[9])
                    if count:
                        output['filled'] += changed
                else:
                    assert v[4] == 'Training' and changed == -int(v[8])
                if v[2] != '530' or not is_iron:
                    continue
            if v[2] != '530':
                continue
            elif tag == 'made' and v[4] == 'IronIngot' and v[7] not in ('Lesson', 'Listing'):
                assert v[7:9] == ['Smelt', '0'], v
                buy(v[3], int(v[5]), 'own')
            elif tag == 'merge' and v[8] == 'IronIngot':
                raise AssertionError('unclassified smith merge')
            elif tag == 'recipe':
                if v[3] == 'try':
                    active = next(attempts)
                    assert int(v[0]) == active['ms']
                else:
                    assert active['endMs'] == int(v[0])
                    for key, used in active['consumed'].items():
                        n, source = holdings.pop(str(key))
                        assert 0 < used <= n
                        if n > used:
                            buy(str(key), n - used, source)
                    active = None
            elif tag == 'cash' and v[7] == 'IronIngot' and v[3] != 'before':
                assert v[4:6] == ['Training', '65610'], v
                amount = int(v[9])
                if v[3] == 'after':
                    buy(v[6], int(v[8]), 'training')
                    training.append((stamp, amount))
                    if count:
                        output['training'] += int(v[8])
                elif count and recent:
                    # Use a lower bound. Only include earlier purchases whose preceding
                    # survey is still inside two hours at the survey after refusal.
                    upper = next(int(r[3]) for r in log[seq:] if r[1] == 'stamp')
                    spent = sum(g for t, g in training if upper - t < 7200 * 10**7)
                    assert v[3] == 'refused' and stock >= int(v[8]) and int(v[11]) >= amount
                    assert spent + amount > 60
                    output['trainingRefusals'] += 1
            elif tag == 'contact' and v[6] == 'compare':
                inspected = valued = None
            elif tag == 'batchstep' and v[3] == 'unmixed' and v[4] == 'IronIngot':
                inspected = v
            elif tag == 'batchstep' and v[3] == 'valued':
                assert boot.get('remnant') and inspected[4:7] == v[4:7]
                assert holdings and {s for n, s in holdings.values()} == {'own'}
                assert int(v[7]) == 5 * sum(n for n, s in holdings.values())
                valued = v
            elif tag == 'contact' and v[3] == '521' and v[6] in ('order', 'noorder'):
                opened = int(v[4])
                ask = asks[opened]
                assert inspected[5:7] == v[9:11] and int(inspected[7]) == sum(n for n, _ in holdings.values())
                assert ask['units'] == int(v[9]) and ask['gold'] == int(v[10])
                assert int(inspected[0]) <= int(v[0])
                inspected = None
                if not count:
                    continue
                mature = int(v[5]) - opened >= 60 * 10**7
                reason = 'order' if v[6] == 'order' else 'empty'
                if valued is not None:
                    assert holdings and int(valued[0]) <= int(v[0])
                    reason = 'valued/' + v[6]
                elif holdings:
                    assert v[6] == 'noorder'
                    reason = '+'.join(sorted({s for n, s in holdings.values()}))
                label = ('mature/' if mature else 'protected/') + reason
                output[label] += 1
                seen.add(opened)
                if mature:
                    history.append((j, int(v[0]), opened, ask['item'], ask['units'], ask['gold'], reason, dict(holdings)))
        output['matureListings'] += len({r[2] for r in history if r[0] == j})
        assert next(attempts, None) is None and active is None
        output['compared'] += len(seen)
    return output, history


def workshop(data, name, life, source):
    """lw219. Prove the decision at one posting without attributing the difference between worlds."""
    from fractions import Fraction
    from check_window import orders
    from smith_inputs import allocate
    from work_window import opportunity
    trial = name == "remnant"
    boots = data["boots"]
    assert data["success"] and name in ("control", "remnant") and len(boots) == 6
    assert not boots[0]["remnant"] and all(b["remnant"] == trial for b in boots[1:])
    assert not source["gaps"] and not life["gaps"] and life["saved"] == 5
    purchases, history = offers(data, range(len(boots)), True)
    assert purchases["postings"] == 8 and purchases["matureListings"] == 2
    assert purchases["training"] == (12 if trial else 11)
    assert purchases["trainingRefusals"] == (3 if trial else 4)
    assert purchases["filled"] == (12 if trial else 10)
    assert purchases["end/expired"] == (2 if trial else 3)
    assert opportunity(boots[:3])["starts"] == (12 if trial else 11)
    material = allocate(dict(data, boots=boots[:5]), source)
    assert not material["gaps"] and not material["openIron"]
    tool, = life["tools"]
    assert tool["uses"] == 50 and tool["gold"] == 12 and not tool["earnedReplacement"]
    remaining, = source["remainingTracedIron"].values()
    stock = [t["production"] for t in source["transfers"]]
    stock += [t["production"] for t in source["receipts"] if t["actor"] == 521] + [remaining]
    charges = [c for p in stock for c in p["charged"]]
    assert len(charges) == len(set(charges)) == life["charged"] == 50 - tool["left"] == (22 if trial else 17)
    assert sum(p["wear"] for p in stock) == Fraction(12 * len(charges), 50)
    assert sum(p["lostHalfIngots"] for p in stock) == 18
    assert 2 * sum(p["units"] for p in stock) + 18 == 4 * len(charges)
    assert not any(v[1:3] == ["swing", "521"] for b in boots[2:] for v in rows(b))
    assert life["statements"][-1]["netEarned"] == (19 if trial else 0)
    assert remaining["units"] == (4 if trial else 5)
    visits = [r for r in history if r[0] == 2]
    if not trial:
        assert [r[6] for r in visits] == ["own", "empty", "empty"]
        assert {r[3:6] for r in visits} == {(1073756154, 5, 5)}
        return
    assert purchases["protected/own+peer"] == 2
    assert [r[6] for r in visits] == ["valued/noorder"] * 2 + ["valued/order"] * 2
    assert len({r[2] for r in visits}) == 1 and {r[3:6] for r in visits} == {(1073774969, 10, 10)}
    assert [r[7] for r in visits] == [{"1073756576": (2, "own")}] * 2 + [{"1073757385": (1, "own")}] * 2
    second = boots[2]
    calls = [v for v in orders(second, True)["calls"] if v["owner"] == 521 and v["buyer"] == 530]
    assert [v["result"] for v in calls] == ["alreadyHeld"] * 2 + ["noPlanAfterOwnStock"] * 2 + ["chosen"] * 3
    assert [v["steps"][-1] for v in calls[2:]] == [("valued", 10)] * 2 + [("valued", 5)] * 3
    assert all(v["opened"] == visits[0][2] for v in calls)
    assert all(v["inWindow"] and v["decision"]["recipe"] == "WoodenKiteShield" for v in calls[-3:])
    assert [v["caller"] for v in calls] == ["valuation"] * 6 + ["settlement"]
    people = second["book"]["people"]
    sale, = [r for r in people["521"]["live"] if r[3] == 1073774969]
    paid, = [r for r in people["530"]["live"] if r[3] == 1073774969]
    assert sale[1:3] == ["Sale", 530] and paid[1:3] == ["Listing", 521]
    assert sale[3:] == paid[3:] == [1073774969, 10, 10, 0, 639339103106920242]
    assert 60 * 10**7 <= sale[-1] - visits[0][2] < 300 * 10**7
    log = rows(second)
    before, after = [v for v in log if v[1] == "direct"]
    assert before[2:8] == after[2:8] == ["530", "521", "1073774969", "IronIngot", "10", "10"]
    assert before[8:] == ["before", "False", "True", "906", "988"]
    assert after[8:] == ["paid", "True", "False", "896", "998"]
    # Reverse the physical parcel through both attempts. Never add proportional allocation
    # to the full ten-gold basis that the game assigns to the first successful piece.
    shield, spike = material["attempts"][-2:]
    assert shield["product"] == "WoodenKiteShield" and shield["completed"] == 1073757444
    assert shield["settlement"]["item"] == 1073757444 and shield["settlement"]["paid"] == 17
    assert spike["product"] == "AssassinSpike" and spike["completed"] is None and spike["settlement"] is None
    assert [(x["item"], x["consumed"]) for c in (shield, spike) for x in c["inputs"]] == [
        (1073757385, 1), (1073774969, 7), (1073774969, 3)]
    assert sum(c["allocatedIronAndTools"] for c in (shield, spike)) == 10 + Fraction(12, 50) + Fraction(26, 61)
    assert [v[6:10] for v in log if v[1:3] == ["recipe", "530"] and v[7] == "1073774969"] == [
        ["51", "1073774969", "10", "10"], ["50", "1073774969", "10", "3"],
        ["50", "1073774969", "3", "3"], ["49", "1073774969", "3", "0"]]
    assert [v[10] for v in log if v[1:3] == ["recipe", "530"] and v[7] == "1073774969"] == ["10", "10", "0", "0"]
    assert [v[8] for v in log if v[1:4] == ["made", "530", "1073757444"]] == ["10"]
    print("One mixed purchase. Two refusals, two later choices, one settlement, seven plus three spent.")


def run(base):
    all_counts = Counter()
    for i in (187, 190, 191, 192, 205, 206, 212, 213):
        data = read(base / ('lw%d.json.gz' % i))
        available = set(range(len(data['boots'])))
        for n, a in (paths(data) if 'workPair' in data else [('only', data)]):
            ids = [b['start'] for b in data['boots']]
            assert len(ids) == len(set(ids))
            physical = [ids.index(b['start']) for b in a['boots']]
            include = {j for j, v in enumerate(physical) if v in available}
            available.difference_update(physical)
            summary, history = offers(a, include, i >= 205)
            print(i, n, dict(+summary))
            if i >= 205:
                all_counts.update(summary)
            for hit in history:
                if hit[6] not in ('order', 'empty'):
                    print('    ', *hit)
        assert not available
    assert all_counts == Counter({
        'postings': 24, 'compared': 11, 'matureListings': 10, 'end/settled': 5, 'end/terms': 1,
        'end/expired': 8, 'end/restartOrCutoff': 9, 'end/interrupted': 1, 'training': 51,
        'trainingRefusals': 15, 'filled': 36, 'payments': 5, 'units': 47, 'paid': 18,
        'protected/order': 28, 'protected/peer': 1, 'protected/own': 2, 'mature/order': 6,
        'mature/peer': 1, 'mature/empty': 6, 'mature/own': 8,
    })
    print('M1-44 and M1-48 physical totals', dict(+all_counts))


if __name__ == '__main__':
    run(Path('docs/living-world/evidence'))
