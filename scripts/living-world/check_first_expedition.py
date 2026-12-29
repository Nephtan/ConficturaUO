"""Verify the expedition cut and its cash, corpse and time records without loading a world."""
from collections import Counter
import gzip
from hashlib import sha256
import json
import subprocess
import umbra
from pathlib import Path

import check_machine
import visit_display
import visit_expedition
import visit_tailor


ROOT = Path(__file__).resolve().parents[2]


def rows(event, *names):
    return [r for r in (s.split('\t') for s in event['journey']) if r[0] in names]


def reconcile(event):
    cuts = visit_expedition.history(event)
    previous = []
    for name, cut in cuts.items():
        bills = cut.get('bill', [])
        assert bills[:len(previous)] == previous
        previous = bills
        actors = {a[0]: a for a in cut['actor']}
        hunter, = [x for x in actors.values() if x[1] != 'player']
        gear = cut['gear']
        assert len(gear) == len({i[2] for i in gear})
        funds = Counter()
        for actor, parent, serial, kind, units, *extra in gear:
            if kind == 'Gold':
                funds[parent] += int(units)
        for record in actors.values():
            assert int(record[6]) == funds[record[4]] and int(record[7]) == funds[record[5]]
            assert sum(int(r[2]) for r in cut['skill'] if r[0] == record[0]) == int(record[11])
        assert (int(hunter[-2]), int(hunter[-1])) == (len(bills), len(cut.get('lot', [])))
        for serial, source, kind, units, cost, made, origin in cut.get('lot', []):
            assert source == 'Spoils' and int(origin) > 0
            actual, = [a for a in gear if a[2] == serial]
            assert actual[:2] == [hunter[0], hunter[4]] and actual[4] == units and kind.endswith('.' + actual[3])
        pocket = bank = 0
        for i, (key, state, kind, host, item, quantity, gold, tax, utc, spawner) in enumerate(bills, 1):
            assert key == hunter[1] + '/' + str(i) and state == 'Settled'
            paid = int(gold)
            if kind == 'Grant':
                assert i == 1
                pocket += paid
            elif kind in ('Spoils', 'Sale'):
                assert int(spawner) > 0
                pocket += paid
            elif kind == 'Purchase':
                pocket -= paid
            elif kind in ('Deposit', 'Withdrawal'):
                delta = paid if kind == 'Deposit' else -paid
                pocket -= delta
                bank += delta
            else:
                raise AssertionError(kind)
        assert (pocket, bank) == tuple(map(int, hunter[6:8]))
    return cuts


def solo(e):
    cuts = reconcile(e)
    first = cuts['admission']
    person, = [r for r in first['actor'] if r[1] != 'player']
    hunter = person[0]
    camp, = rows(e, 'camp')
    shop, vault, nest = camp[10], camp[14], camp[18]
    assert camp[2] == hunter and all(r['clients'] == 0 for r in e['rows'])
    spawned = rows(e, 'spawn')
    foe = spawned[0][3]
    assert spawned[0][2] == spawned[0][10] == nest
    against = [r for r in rows(e, 'strike') if r[2] == foe and r[3] == hunter]
    taken = [r for r in rows(e, 'strike') if r[3] == foe and r[2] == hunter]
    assert against and taken and all(r[-1] == 'False' for r in against + taken)
    death, = [r for r in rows(e, 'death') if r[2] == foe]
    corpse = death[5]
    assert death[4:11] == [hunter, corpse, hunter, foe, '0', '2', '1']
    assert death[11:14] == death[14:17] and death[-2:] == ['0', '0']
    dmg, = [r for r in rows(e, 'damage') if r[2] == foe]
    assert dmg[3] == hunter and dmg[-2:] == ['False', '0'] and int(dmg[4]) >= int(spawned[0][9])
    items = {r[4]: (r[3], int(r[5])) for r in rows(e, 'corpse') if r[2] == corpse and r[-3:] == ['True'] * 3}
    assert items.keys() == {'Gold', 'DDCopper'}
    fights = rows(e, 'round')
    assert all(r[3] == foe and r[-3:] == ['0', '0', 'False'] for r in fights)
    assert [r[2] for r in fights if r[2] != 'wait-lift'] == ['selected', 'started', 'earned', 'gold', 'coins', 'finished']
    assert all(r[8] == nest for r in fights[:2])
    assert 0 < int(fights[-1][1]) - int(death[1]) < 150_000_000
    journeys = rows(e, 'road')
    begin, = [r for r in journeys if r[2] == 'outbound']
    end, = [r for r in journeys if r[2] == 'returned']
    assert int(begin[1]) < int(fights[0][1]) < int(death[1]) < int(end[1])
    assert int(end[8]) <= 6 and end[9] == end[10] and end[-2:] == ['0', '0']
    assert (begin[12], end[12]) == ('10', '8')
    assert sum(r[2] == hunter and r[3] == 'aid' for r in rows(e, 'clock')) == 2
    recovered = cuts['change5']
    coin, = recovered['lot']
    assert coin[1] == 'Spoils' and coin[-1] == nest and (coin[0], int(coin[3])) == items['DDCopper']
    trade, = rows(e, 'exchange')
    assert trade[3] == coin[0] and trade[4] == 'DDCopper' and trade[6] == 'True' and trade[-2:] == [nest, vault]
    qty, units, change, opening, closing = map(int, trade[7:12])
    assert qty == int(coin[3]) == units + change and change == qty % 10
    assert closing - opening == qty // 10
    outcomes = list(cuts.values())[-1]['bill']
    a, b = outcomes[3:5]
    assert a[2:7] == ['Spoils', corpse, items['Gold'][0], str(items['Gold'][1]), str(items['Gold'][1])]
    assert b[0] == trade[2] and b[2:7] == ['Sale', vault, coin[0], str(units), str(qty // 10)]
    assert b[-1] == a[-1] == nest and int(a[8]) < int(end[1]) < int(b[8])
    assert [r[2:4] for r in outcomes[1:3]] == [['Purchase', shop]] * 2
    assert outcomes[2][4] == begin[11] == end[11]
    grant, cloth, blade = outcomes[:3]
    assert [grant[2], grant[6], *cloth[5:7], *blade[5:7]] == ['Grant', '1000', '10', '20', '1', '35']
    assert outcomes[5][2:7:4] == ['Deposit', '3'] and len(outcomes) == 6
    assert not rows(e, 'turn', 'invite', 'consent', 'arm')
    assert (len(against), sum(int(r[4]) for r in against)) == (7, 94)
    assert (len(taken), sum(int(r[4]) for r in taken)) == (12, 92)
    assert all(int(s[11]) == -1 for s in rows(e, 'clock'))
    assert cuts['end'] == cuts['saved']
    assert all(cuts['change6'][k] == cuts['saved'][k] for k in ('gear', 'stock', 'bill'))
    assert sum(map(len, cuts['saved'].values())) == 38
    return int(a[6]) + int(b[6])


def build(data):
    rev = data['head']
    assert not data['success'] and data['stop'] == 'Growth of handles'
    assert rev == data['source'] == '09f1ad0f357ad8dd168b72975418208de4bd64d8'
    assert data['listenerPreflight'] == dict(exclusive=True, observed=1, released=True)
    assert data['args']['visit_expedition'] and data['args']['label'] == 'lw350'
    assert data['viewer']['access'] == 'Player' and not data['viewer']['originalProfiles'] and not data['viewer']['plugins']
    spec = data['expedition']
    assert spec['durations'] == [480, 480, 8]
    assert data['probes']['VisitExpedition'] == spec['observer'] == (
        '71fbd0558a17bb268120313b7050e7cd5961fe8897182e5b977249207bc98fdb')
    assert data['registryProof']['files'] == 6771 and data['registryProof']['inputs'] == (
        'b57201f02c3a03d4d77934047520e316b88ba2e4b857dce1db71aa5185b61811')
    pins_for(data)


def pins_for(data):
    rev, spec = data['head'], data['expedition']
    smith = data['smithCarry']
    assert sha256(json.dumps(smith['sources'], sort_keys=True).encode()).hexdigest() == (
        smith['digest']) == 'd3acdf25810991a12ba8cb1716a9b51bc184b8b307e4400e0fd62b46b59488bb'
    pins = {'lab.py': data['runner'], 'viewer.py': data['viewer']['driver'], 'smith_source.py': smith['driver'],
            'ExpeditionCash.cs.txt': spec['cash'], 'visit_expedition.py': spec['driver'],
            'visit_display.py': data['display']['driver'], 'visit_care.py': data['display']['careDriver'],
            'VisitEdges.cs.txt': data['visitEdges']['source'], 'VisitOwnership.cs.txt': data['visitEdges']['owners'],
            'VisitParty.cs.txt': spec['seats']}
    for name, digest in pins.items():
        raw = subprocess.check_output(['git', 'show', rev+':scripts/living-world/'+name], cwd=ROOT)
        assert digest in (sha256(raw).hexdigest(), sha256(raw.replace(b'\n', b'\r\n')).hexdigest()), name
    assert all(data['coreInputs'][name] == pair[1] for name, pair in data['visitEdges']['sites'].items())
    code = subprocess.check_output(['git', 'show', rev+':scripts/living-world/VisitExpedition.cs.txt'], cwd=ROOT)
    seats = subprocess.check_output(['git', 'show', rev+':scripts/living-world/VisitParty.cs.txt'],
                                    cwd=ROOT).decode('utf-8-sig')
    code = code.decode('utf-8-sig').replace('// Include stored seats',
                seats[seats.index('namespace Server.Custom'):seats.index('namespace LW')].rstrip())
    assert sha256(code.encode('utf-8-sig')).hexdigest() == spec['observer']


def verify(data):
    build(data)
    first, second = data['boots']
    for event in (first, second):
        assert event['audited'] and not event.get('incomplete')
        assert sha256(('\r\n'.join(event['journey']) + '\r\n').encode()).hexdigest() == event['journeySHA256']
        assert all(visit_expedition.safe.fullmatch(s) for s in event['journey'])
        visit_display.edges(event, stopped=bool(event['index']))
    visit_tailor.session(first, 0, guard=visit_display.pressure)
    assert check_machine.published(first) and first['pair']['sequence'] == 1 and data['display']['images'][0][0] == 43
    earned = solo(first)
    before = reconcile(first)['saved']
    after = reconcile(second)
    assert before == after['loaded']
    assert len(before['bill']) == 6 and len(after['change1']['bill']) == 7
    refill = after['change1']['bill'][-1]
    assert refill[2:7] == ['Purchase', '4', '1073741872', '2', '4']
    assert before['bill'][-1][2] == 'Deposit' and int(refill[6]) <= earned == 13
    for cut, count, gold, units in [(before, '20', '955', [8]), (after['change1'], '18', '951', [2, 8])]:
        assert cut['stock'][0][2:5] == ['Bandage', '2', count]
        owner, = [person for person in cut['actor'] if person[0] == '3']
        assert owner[6:8] == [gold, '3']
        coins = {r[2]: int(r[4]) for r in cut['gear'] if r[0] == '3' and r[3] == 'Gold'}
        assert coins == {'1073741862': 10, '1073741864': int(gold) - 10, '1073741955': 3}
        stacks = [r for r in cut['gear'] if r[1] == owner[4] and r[3] == 'Bandage']
        assert sorted(int(r[4]) for r in stacks) == units
        if len(stacks) > 1:
            assert [r[2] for r in stacks if r[4] == '2'] == [refill[4]]
    invite, = rows(second, 'invite')
    assert invite[2:] == ['1', '3', 'False', 'menu'] and int(invite[1]) > int(refill[8])
    assert all(s[2] == '0' and s[3] == 'none' for s in rows(second, 'seat'))
    assert rows(second, 'arm')[0][2:4] == ['6', 'True'] and not rows(second, 'consent', 'door', 'wall')
    assert [r[2] for r in rows(second, 'turn')] == ['enabled', 'test_arm_added']
    assert all(r[11] == '-1' for r in rows(second, 'clock'))
    assert not second['writeReturned'] and not second['strategies'] and not second['rows'][-1]['saves']
    assert second['client']['watchdog'] and not second['client']['clip'].get('digest')
    assert 'pair' not in second and not rows(second, 'seal')
    assert second['guard'][-1].split('\t')[-1] == 'handles'
    assert list(umbra.alarms(second)) == [dict(metric='handles', end=12, stride=3, values=[429, 454, 466, 471, 474])]
    assert second['rows'][-1]['ms'] == 61952
    windows = [sum(w*max(0, len(q)-4*s) for s in [1, 3] for w, q in [(2, e['rows']), (3, e['queues'])])
               for e in data['boots']]
    assert windows == [478, 44]
    print('lw350 | solo earned', earned, '| saved 958 | cold same | refill 2 for 4 observed only |',
          '1 declined invite | P13 handles at 61952 ms | windows', windows)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    packed = (ROOT/'docs/living-world/evidence/lw350.json.gz').read_bytes()
    data = gzip.decompress(packed)
    assert sha256(data).hexdigest() == '6f1286b4bf6492fae4fdf26858f34116b1236b6082e5cd28837515078b4b3307'
    verify(json.loads(data))
