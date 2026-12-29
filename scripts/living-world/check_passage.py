"""Reconcile the frozen M3 contact history without reloading either camp."""
from collections import Counter
from copy import deepcopy
import gzip
from hashlib import sha256
import json

from check_first_expedition import ROOT, pins_for, reconcile, rows
import check_machine
import umbra
import visit_display
import visit_expedition
import visit_tailor


def load(number, prefix):
    raw = gzip.decompress((ROOT / 'docs/living-world/evidence' / ('lw%d.json.gz' % number)).read_bytes())
    assert sha256(raw).hexdigest() == prefix
    o = json.loads(raw)
    assert o['args']['label'] == 'lw%d' % number and o['listenerPreflight']['released']
    assert o['source'] == o['head'] and o['args']['visit_expedition']
    assert o['registryProof']['files'] == 6771
    pins_for(o)
    return o


def custody(o):
    solo, client, cold = o['boots']
    windows = []
    for i, e in enumerate(o['boots']):
        visit_tailor.session(e, i, guard=visit_display.pressure)
        visit_display.edges(e)
        assert all(visit_expedition.safe.fullmatch(row) for row in e['journey'])
        assert sha256(('\r\n'.join(e['journey']) + '\r\n').encode()).hexdigest() == e['journeySHA256']
        assert not list(umbra.alarms(e))
        windows.append(sum(k*max(0, len(data)-4*s) for s in (1, 3)
                           for k, data in ((2, e['rows']), (3, e['queues']))))
        if i < 2:
            assert check_machine.published(e) and e['pair']['sequence'] == i + 1
    assert client['previous'] == solo['pair'] and not cold.get('pair')
    x, y, z = (reconcile(e) for e in o['boots'])
    assert x['end'] == x['saved'] == y['loaded']
    assert y['end'] == y['saved'] == z['loaded']
    print('windows', windows, '| entry rows', [sum(map(len, c['loaded'].values())) for c in (y, z)])
    return x, y, z


def earned(e, x):
    rally, = rows(e, 'rally')
    assert rally[-2:] == ['True', 'True']
    birth, = [s for s in rows(e, 'spawn') if s[3] == '5']
    assert birth[2] == birth[10] == '1073741859'
    assert all(t['clients'] == 0 for t in e['rows'])
    assert not rows(e, 'turn', 'invite', 'arm')
    assert all(t[11] == '-1' for t in rows(e, 'clock'))
    death, = rows(e, 'death')
    dmg, = rows(e, 'damage')
    assert death[2:11] == ['5', 'Ratman', '3', '1073741968', '3', '5', '0', '2', '1']
    assert dmg[2:] == ['5', '3', '94', 'False', '0']
    assert sum(int(s[4]) for s in rows(e, 'strike') if s[2:4] == ['5', '3']) == 94
    coins, = [s for s in rows(e, 'corpse') if s[4] == 'DDCopper']
    assert coins[2] == death[5] and coins[5:] == ['120', 'True', 'True', 'True']
    round_log = rows(e, 'round')
    assert [s[2] for s in round_log] == ['selected', 'started', 'earned', 'coins', 'finished']
    assert 0 < int(round_log[3][1]) - int(death[1]) < 150_000_000
    leg = rows(e, 'road')
    assert leg[0][2] == 'outbound' and leg[-1][2] == 'returned'
    assert leg[0][11] == leg[-1][11] == '1073741865'
    assert leg[0][12] == '10' and leg[-1][12] == '8' and int(leg[-1][8]) <= 6
    lot, = x['change4']['lot']
    assert lot[0] == coins[3] and lot[1:5] == ['Spoils', 'Server.Items.DDCopper', '120', '0']
    assert lot[-1] == birth[2]
    exchange, = rows(e, 'exchange')
    grant, bandages, blade, sale, deposit, buy = x['saved']['bill']
    assert [r[2] for r in x['saved']['bill']] == ['Grant', 'Purchase', 'Purchase', 'Sale', 'Deposit', 'Purchase']
    assert int(blade[8]) <= int(leg[0][1]) < int(death[1]) < int(leg[-1][1]) < int(sale[8]) < int(buy[8])
    assert exchange[2:] == [sale[0], lot[0], 'DDCopper', lot[0], 'True', '120', '120', '0', '948', '960',
                            birth[2], '1073741858']
    assert sale[3:7] == [exchange[-1], coins[3], '120', '12'] and sale[-1] == lot[-1]
    assert blade[4] == leg[0][11] and [b[6] for b in x['saved']['bill']] == ['1000', '20', '32', '12', '12', '8']
    assert bandages[5] == '10' and buy[5] == '4' and bandages[3] == buy[3] == blade[3] == '4'
    inventory = {s[2]: (s[1], s[3], s[4]) for s in x['saved']['gear']}
    assert inventory[blade[4]] == ('3', 'Kryss', '1')
    assert inventory[buy[4]] == ('1073741843', 'Bandage', '4')
    assert inventory[bandages[4]] == ('1073741843', 'Bandage', '6')
    assert inventory[deposit[4]] == ('1073741848', 'Gold', '12')
    assert inventory['1073741863'] == ('1073741843', 'Gold', '940')
    assert [x[k]['stock'][0][4] for k in ('admission', 'change2', 'change5', 'saved')] == ['30', '20', '20', '16']
    assert rows(e, 'vital')[-1][6:8] == ['140', '140']


def invitation(e):
    invite, = rows(e, 'invite')
    assert invite[2:] == ['1', '3', 'True', 'menu']
    checks = rows(e, 'access')
    for answer in ('False', 'True'):
        reached = [q for q in checks if q[4] == answer]
        assert [q[5] for q in reached] == ['capability', 'leader', 'owner', 'sees-owner', 'sees-leader', 'travel'] + (
            ['decline'] if answer == 'True' else [])
        assert all(q[2:4] == ['1', '3'] and q[6] == 'False' for q in reached)
    seats = rows(e, 'seat')
    offered = next(s for s in seats if s[3] == 'offered')
    joined = next(s for s in seats if s[3] == 'joined')
    assert int(invite[1]) <= int(offered[1]) < int(checks[-1][1]) <= int(joined[1])
    assert joined[4:10] == ['True', '2', 'True', 'False', 'True', 'member']
    return joined


def contact(e, y):
    joined = invitation(e)
    assert not rows(e, 'consent') and all(s[14:16] == ['False', 'False'] for s in rows(e, 'seat'))
    door, = rows(e, 'door')
    assert door[3:] == ['1', '2656', '3310', '0', '7001', '58', '0', '3', '2656', '3309', '0', '1', 'True']
    assert int(joined[1]) < int(door[1])
    assert all(int(s[2]) < 7000 for s in rows(e, 'vital'))
    turns = rows(e, 'turn')
    started = [s for s in turns if s[2] == 'turn_started']
    assert Counter(s[3] for s in started) == {'6': 28, '1': 27}
    assert all(s[3] == s[6] and s[4] == '1' for s in started)
    for actor in ('6', '1'):
        times = [int(s[7]) for s in started if s[3] == actor]
        assert all(b - a == 50_000_000 for a, b in zip(times, times[1:]))
    tick = next(s for s in rows(e, 'clock') if s[2] == '3' and int(s[1]) > int(door[1]))
    assert int(door[1]) < int(started[0][1]) < int(tick[1]) and tick[3] == 'party-wait'
    act, = [s for s in turns if s[2:4] == ['action_committed', '1']]
    assert act[5:7] == ['1', '1'] and any(s[2:4] == ['turn_ended', '1'] for s in turns)
    exit_row, = [s.split('\t') for s in e['visit'] if s.startswith('disconnect\t')]
    assert not any(s.startswith('logout\t') for s in e['visit'])
    released = next(s for s in rows(e, 'seat') if s[3] == 'none' and int(s[1]) >= int(exit_row[1]))
    assert released[13] == '0'
    hits = rows(e, 'strike')
    death, = rows(e, 'death')
    assert int(act[1]) < int(exit_row[1]) <= int(released[1]) < int(hits[0][1]) < int(death[1])
    assert all(s[2:4] == ['1', '6'] and s[-1] == 'True' for s in hits)
    assert sum(int(s[4]) for s in hits) == 148 and death[2:5] == ['1', 'PlayerMobile', '6']
    goods = {(s[2], s[3], s[4]) for s in y['login']['gear'] if s[0] == '1' and s[3] not in ('BankBox','Backpack')}
    assert len(goods) == 5 and goods == {tuple(s[3:6]) for s in rows(e, 'corpse') if s[2] == death[5]}
    assert {s[2] for s in rows(e, 'wall') if int(s[1]) >= int(death[1])} == {'1', '6'}
    assert [s[2] for s in turns[-2:]] == ['group_dissolved', 'action_committed']
    assert turns[-1][3] == '6' and turns[-1][-2:] == ['0', '0']
    print('lw352 | elapsed ms from player crossing to first group turn', (int(started[0][1])-int(door[1]))/10000,
          '| hunter absent | player death seconds after disconnect', (int(death[1])-int(exit_row[1]))/1e7)


def run():
    failed = load(351, '181d63aa5fbace5401cbcb45d096d75bcccc425a3745e8d94025b27f5eecc6d5')
    assert not failed['success'] and failed['stop'] == 'Runtime did not reach startup'
    partial, = failed['boots']
    assert partial['incomplete'] and not partial['rows'] and not partial['writeReturned'] and 'client' not in partial
    o = load(352, 'a7540fde06c9c92b890c0f8313b259ed03f868d912e2540d492e49281c2ab4fe')
    assert o['head'] == '0743a3fa5c8321b6052b7a2b036486c53bd6c0de'
    assert not o['success'] and o['stop'] == 'Cold custody changed during read'
    x, y, z = custody(o)
    earned(o['boots'][0], x)
    contact(o['boots'][1], y)
    assert all(cut['bill'] == x['saved']['bill'] for cut in [*y.values(), *z.values()])
    # Confirm the event independently. The original final equality still failed.
    expected = deepcopy(z['loaded'])
    box = ['1', '1', '1073741870', 'BankBox', '1', '0', '29', '-1', '-1']
    assert not any(row[1] == box[2] for row in expected['gear'])
    expected['gear'].remove(box)
    human, = [a for a in expected['actor'] if a[0] == '1']
    assert human[5:8] == [box[2], '0', '0']
    human[5] = '0'
    assert z['end'] == expected != z['loaded']
    add, = [row.split('\t') for row in o['boots'][1]['property'] if row.startswith('add\t')]
    assert add[3:] == ['1', box[2], '0', 'True', 'True', 'False', 'Announce.World_Login']
    remove, = [row.split('\t') for row in o['boots'][2]['property'] if row.startswith('remove\t')]
    assert remove[3:] == ['1', box[2], '0', 'True', 'False', 'True', 'Cleanup.Run']
    assert not any(row[1] == box[2] for row in y['login']['gear'])
    print('940 + 12g | four replaced for 8g | empty player box and reference removed | original stop retained')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    run()
