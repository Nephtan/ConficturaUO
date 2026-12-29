"""Reconcile lw353 through its last published pulse without opening a saved world."""
from hashlib import sha256

import check_machine
from check_first_expedition import ROOT, reconcile, rows
from check_passage import invitation, load
import umbra
import visit_display
import visit_expedition
import visit_tailor


def boundary(data):
    first, visit = data['boots']
    assert not data['success'] and data['failure'] == 'RuntimeError' and data['stop'] == 'Growth of handles'
    assert data['head'] == '22e00700f12ebe5723459385704eaeb0f1556798'
    assert data['expedition']['observer'] == '4dba2d79f83dd6a9b46f683844dc4b4ee7e036ea61164c187149b1c4547e62aa'
    windows = []
    for i, event in enumerate(data['boots']):
        assert not event.get('incomplete') and event['audited'] and event['index'] == i
        assert all(visit_expedition.safe.fullmatch(r) for r in event['journey'])
        assert sha256(('\r\n'.join(event['journey'])+'\r\n').encode()).hexdigest() == event['journeySHA256']
        visit_display.edges(event, stopped=bool(i))
        windows.append(sum(n*max(0, len(group)-4*k) for k in (1, 3)
                           for n, group in ((2, event['rows']), (3, event['queues']))))
    visit_tailor.session(first, 0, guard=visit_display.pressure)
    assert check_machine.published(first) and first['pair']['sequence'] == 1 and first['pair']['files'] == 21
    assert data['display']['images'] == [[43, 'b53a149fc440787bd867d5ac44b4e944f10e82c203b53c228d2e18287b36181c']]
    assert windows == [508, 44] and not list(umbra.alarms(first))
    assert list(umbra.alarms(visit)) == [dict(metric='handles', end=12, stride=3, values=[429, 452, 456, 468, 474])]
    assert visit['rows'][-1]['ms'] == 61904 and visit['guard'][-1].split('\t')[-1] == 'handles'
    assert [int(s.split('\t')[5]) for s in visit['guard']] == [r['handles'] for r in visit['rows']]
    owners = [s.split('\t') for s in visit['owners'] if s.startswith('owner\t')]
    assert len(owners) == 12 and len({tuple(r[3:5]) for r in owners}) == 1
    assert [int(r[1]) for r in owners] == list(range(12))
    changes = [s.split('\t') for s in visit['owners'] if s.startswith('life\t')]
    assert [int(r[1]) for r in changes] == list(range(1, 11))
    assert [r[2] for r in changes if r[3] == '1'] == 'accepted verified member dispose closed queueing retired'.split()
    assert [r[2] for r in changes if r[3] == '2'] == ['accepted', 'verified', 'member']
    assert not visit['writeReturned'] and not visit['strategies'] and 'pair' not in visit
    assert all(not r['saves'] for r in visit['rows']) and not rows(visit, 'seal')
    assert visit['client']['watchdog'] and visit['client']['clip']['uniqueClient']
    assert visit['client']['clip']['digest'] == '559d503511c305d1f14acba16cb6998e2c234e7ee78725e15291d251fbe63452'
    assert not any(s.split('\t')[0] in ('disconnect', 'logout') for s in visit['visit'])
    print('P13 handles at 61904 ms | windows', windows, '| one saved generation, no visit save')


def solo(e, cuts):
    assert not rows(e, 'arm', 'invite', 'turn') and not any(r['clients'] for r in e['rows'])
    assert all(c[11] == '-1' for c in rows(e, 'clock'))
    assert rows(e, 'approach')[0][2:] == ['7001', '58', '7001', '59', '7019', '58', '7003', '56'] + ['True']*4
    nest, bank = '1073741858', '1073741857'
    first, second = rows(e, 'spawn')
    assert [s[3] for s in (first, second)] == ['5', '6']
    assert all(s[2] == s[10] == nest and s[4:10] == ['Ratman', '7019', '58', '0', '60', '60']
               and s[-1] == '16' for s in (first, second))
    route = rows(e, 'road')
    out, home = route[0], route[-1]
    assert out[2] == 'outbound' and home[2] == 'returned' and home[8:11] == ['0', '124', '140']
    assert out[11:14] == ['1073741864', '10', '30'] and home[11:14] == [out[11], '7', '10']
    assert {r[1]: r[2] for r in cuts['admission']['skill'] if r[0] == '3'} == {
        'Healing': '500', 'Marksmanship': '500', 'Tactics': '200'}
    for tag, wear in [('change4', '39'), ('saved', '38')]:
        weapon, = [s for s in cuts[tag]['gear'] if s[2] == out[11]]
        assert weapon[:2] == ['3', '3'] and weapon[3] == 'Bow' and weapon[-2:] == [wear, '39']
    assert rows(e, 'vital')[-1][6:8] == ['140', '140']
    dead, = rows(e, 'death')
    hit, = rows(e, 'damage')
    assert dead[2:11] == ['5', 'Ratman', '3', '1073741977', '3', '5', '0', '1', '1']
    assert dead[11:14] == dead[14:17] and dead[17:] == ['0', '0']
    assert hit[2:] == ['5', '3', '106', 'False', '0']
    strikes = rows(e, 'strike')
    for target, source, n, damage in [('5', '3', 7, 106), ('3', '5', 18, 148)]:
        real = [s for s in strikes if s[2:4] == [target, source]]
        assert len(real) == n and sum(int(s[4]) for s in real) == damage
    assert len(strikes) == 25 and strikes[-1][5] == 'True'
    corpse, = rows(e, 'corpse')
    lot, = cuts['change5']['lot']
    assert corpse[2:] == [dead[5], lot[0], 'DDCopper', '180', 'True', 'True', 'True']
    assert lot[1:5] == ['Spoils', 'Server.Items.DDCopper', '180', '0'] and lot[-1] == nest
    found, = [item for item in cuts['change5']['gear'] if item[2] == lot[0]]
    assert found[:5] == ['3', '1073741843', lot[0], 'DDCopper', '180']
    rounds = rows(e, 'round')
    assert [s[2] for s in rounds] == ['selected', 'started', 'earned'] + ['toward-corpse']*4 + ['coins', 'finished']
    assert rounds[0][3:9] == ['5', '60', '60', '7019', '58', nest]
    # Source(foe) disappears after death. The Spoils lot and bank receipt must retain it.
    assert [s[8] for s in rounds] == [nest]*3 + ['0']*6
    assert all(s[3] == '5' and s[-3:] == ['0', '0', 'False'] for s in rounds)
    assert int(out[1]) < int(dead[1]) < int(rounds[-2][1]) < int(home[1])
    assert int(rounds[-2][1]) - int(dead[1]) == 17_828_273 < 150_000_000
    grant, cloth, bow, arrows, sale, deposit = cuts['saved']['bill']
    assert [row[2] for row in cuts['saved']['bill']] == ['Grant', 'Purchase', 'Purchase', 'Purchase', 'Sale', 'Deposit']
    assert [r[6] for r in (grant, cloth, bow, arrows, sale, deposit)] == ['1000', '20', '40', '60', '18', '18']
    assert [r[5] for r in (cloth, bow, arrows)] == ['10', '1', '30'] and bow[4] == out[11]
    assert [b[3] for b in (cloth, bow, arrows)] == ['4']*3
    for tag, counts in [('admission', ['30', '3', '60']), ('saved', ['20', '2', '30'])]:
        shelf = {x[2]: x for x in cuts[tag]['stock']}
        assert [shelf[name][4] for name in ('Bandage', 'Bow', 'Arrow')] == counts
    assert int(arrows[8]) < int(out[1]) and int(home[1]) < int(sale[8]) <= int(deposit[8])
    assert sale[3:6] == [bank, lot[0], '180'] and sale[-1] == nest and deposit[3] == bank
    exchange, = rows(e, 'exchange')
    assert exchange[2:] == [sale[0], lot[0], 'DDCopper', lot[0], 'True', '180', '180', '0', '880', '898', nest, bank]
    assert not cuts['saved'].get('lot')
    print('solo | 180 copper redeemed once for 18g | returned with 10 arrows | earned deposit', deposit[4])


def refill_and_passage(e, saved, cuts):
    assert saved == cuts['loaded'] and sum(map(len, saved.values())) == 38
    assert list(cuts) == ['loaded', 'login', 'change1']
    after = cuts['change1']
    assert after['bill'][:-1] == saved['bill']
    purchase = after['bill'][-1]
    assert purchase[2:7] == ['Purchase', '4', '1073741871', '4', '8']
    assert saved['stock'][1:] == after['stock'][1:] and saved['stock'][0][:4] == after['stock'][0][:4]
    for cut, count, gold, held in [(saved, '20', '880', {}), (after, '16', '872', {purchase[4]: '4'})]:
        assert cut['stock'][0][2:] == ['Bandage', '2', count, '30']
        hunter, = [p for p in cut['actor'] if p[0] == '3']
        assert hunter[6:8] == [gold, '18'] and hunter[:6] == saved['actor'][1][:6]
        gear = {g[2]: g for g in cut['gear'] if g[0] == hunter[0]}
        assert gear['1073741864'][1] == '3' and gear['1073741864'][3] == 'Bow'
        assert gear['1073741865'][3:5] == ['Arrow', '10']
        assert {k: v[4] for k, v in gear.items() if v[3] == 'Bandage'} == {'1073741863': '6', **held}
        assert {k: (v[1], v[4]) for k, v in gear.items() if v[3] == 'Gold'} == {
            '1073741862': (hunter[4], gold), '1073741980': (hunter[5], '18')}
    joined = invitation(e)
    assert not rows(e, 'consent') and all(r[14:16] == ['False', 'False'] for r in rows(e, 'seat'))
    player, companion = rows(e, 'door')
    assert int(purchase[8]) < int(rows(e, 'invite')[0][1]) < int(joined[1]) < int(player[1]) < int(companion[1])
    assert player[3] == '1' and companion[3] == '3'
    assert all(r[2] == '1073741849' and r[7:10] == ['7001', '58', '0'] and r[-2:] == ['1', 'True']
               for r in (player, companion))
    positions = rows(e, 'position')
    for p in positions:
        assert p[7] == '6' and p[11] == '16'
        assert max(abs(int(p[4])-int(p[8])), abs(int(p[5])-int(p[9]))) == int(p[12])
    cross, = [p for p in positions if p[2:4] == ['cross', '1']]
    clear = next(p for p in positions if p[2:4] == ['move', '1'] and int(p[1]) > int(cross[1]))
    arrival, = [p for p in positions if p[2] == 'arrived']
    assert [p[12] for p in (cross, clear, arrival)] == ['18', '17', '19']
    assert clear[4:7] == ['7002', '58', '0'] and arrival[3:7] == ['3', '7001', '58', '0']
    assert int(player[1]) <= int(cross[1]) < int(clear[1]) < int(companion[1]) <= int(arrival[1])
    assert int(companion[1]) - int(player[1]) == 5_763_888
    assert all(p[13:16] == ['False', '0', '1'] for p in (cross, clear, arrival))
    last = rows(e, 'vital')[-1]
    assert last[2:5] == ['7004', '56', '0'] and last[21:24] == ['7004', '58', '0']
    assert last[14:17] == ['10', '10', '872'] and last[19:21] == ['18', '1073741864']
    assert last[-3:] == ['True', 'True', '1'] and last[10:13] == ['0', '0', '0']
    assert rows(e, 'seat')[-1][3] == 'joined'
    assert rows(e, 'arm')[0][2:5] == ['6', 'True', '1073741858']
    turns = rows(e, 'turn')
    assert [r[2:4] for r in turns[2:]] == [['initiative', '6'], ['initiative', '3'], ['turn_started', '3'],
        ['combatant_intent_opened', '6'], ['turn_exhausted', '3'], ['turn_started', '6']]
    assert all(r[4] == '1' for r in turns[2:]) and int(turns[4][7]) > 0 and int(turns[7][7]) > 0
    assert all(r[11] == '-1' for r in rows(e, 'clock'))
    assert not rows(e, 'strike', 'wall', 'death', 'rights')
    # DateTime ticks in the clock rows are local game time. Compare with logical time, never with UTC.
    previous = [p for p in rows(e, 'clock') if p[2] == '3'][-1]
    assert previous[3] == 'party-wait' and previous[9] == previous[10]
    assert int(previous[10]) + 4_000_000 - int(turns[4][7]) == 1_774_797
    print('38 rows reopened | 8g purchase from purse | passage gap ms', (int(companion[1])-int(player[1]))/10000)
    print('party turns started, no committed action or handback observed | no post-visit custody')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    archive = ROOT/'docs/living-world/evidence/lw353.json.gz'
    assert sha256(archive.read_bytes()).hexdigest() == 'd6170e3ab73baf614fdf1c839f8d4aa814546d8004e626a5fedbe81ad90c439d'
    case = load(353, '5af89e783b64edc64ecfe3e804532db6dfc7bdff0e82fe7f6aaa5a15dee8dacf')
    earlier = load(352, 'a7540fde06c9c92b890c0f8313b259ed03f868d912e2540d492e49281c2ab4fe')
    assert case['dataTree'] == earlier['dataTree'] and case['coreInputs'] == earlier['coreInputs']
    assert case['expedition']['cash'] == earlier['expedition']['cash']
    prior = earlier['display']['sources']
    current = case['display']['sources']
    assert current.keys() == prior.keys()
    assert {key for key in current if current[key] != prior[key]} == {
        'LWVisitExpedition.cs', 'Mobiles/Base/PlayerMobile.cs', 'Custom/Shardfolk/CompanionPassage.cs'}
    boundary(case)
    first, second = case['boots']
    before, visit = reconcile(first), reconcile(second)
    assert before['saved'] == before['end']
    solo(first, before)
    refill_and_passage(second, before['saved'], visit)
