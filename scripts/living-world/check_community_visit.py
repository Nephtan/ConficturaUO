"""Reconstruct M2's linked customer choices from lw349 only. No world or client."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import check_machine
from check_tool_return import OFFSET, inventory, money, shift, tools
import visit_care
import visit_community
import visit_display
import visit_tailor

ROOT = Path(__file__).resolve().parents[2]
BANK, PLAYER, SHOP, NEW = '1073741873', '1073741875', '1073741886', '1073741890'
KIT, IRON = '1073741871', '1073741889'


def rows(e, name, source='toolRows'):
    return [s.split('\t')[1:] for s in e[source] if s.startswith(name + '\t')]


def build(data):
    rev = data['head']
    assert data['success'] and rev == data['source'] == '3de5950fb47c4b5e35924391d24fc8e9b96ce7a9'
    assert data['listenerPreflight'] == dict(exclusive=True, observed=1, released=True)
    assert data['args']['visit_community'] and data['args']['label'] == 'lw349'
    assert data['viewer']['access'] == 'Player' and not data['viewer']['originalProfiles'] and not data['viewer']['plugins']
    assert subprocess.check_output(['git', 'rev-parse', rev+':Data'], cwd=ROOT).decode().strip() == data['dataTree']
    spec = data['community']
    assert spec['durations'] == [18, 480, 36, 8]
    assert data['probes']['VisitCommunity'] == spec['staged'] == (
        '262f25657762fbbb6d90e6b10a66c2f39391743b32c68b4db25c77dbc8df3b18')
    assert data['registryProof']['files'] == 6770 and data['registryProof']['inputs'] == (
        '2f00c67a2de50bf4ce831e52235b38d9cbf3a8851c0d222baeb1456f4fb30982')
    smith = data['smithCarry']
    assert sha256(json.dumps(smith['sources'], sort_keys=True).encode()).hexdigest() == smith['digest'] == (
        'd3acdf25810991a12ba8cb1716a9b51bc184b8b307e4400e0fd62b46b59488bb')
    pins = {'lab.py': data['runner'], 'viewer.py': data['viewer']['driver'], 'smith_source.py': smith['driver'],
            'VisitCommunity.cs.txt': spec['fixture'], 'visit_community.py': spec['driver'],
            'visit_display.py': data['display']['driver'], 'visit_care.py': data['display']['careDriver'],
            'VisitEdges.cs.txt': data['visitEdges']['source'], 'VisitOwnership.cs.txt': data['visitEdges']['owners']}
    pins.update({name+'.cs.txt': value for name, value in spec['fragments'].items()})
    for name, digest in pins.items():
        raw = subprocess.check_output(['git', 'show', rev+':scripts/living-world/'+name], cwd=ROOT)
        assert digest in (sha256(raw).hexdigest(), sha256(raw.replace(b'\n', b'\r\n')).hexdigest()), name
    assert all(data['coreInputs'][name] == pair[1] for name, pair in data['visitEdges']['sites'].items())
    assert check_machine.check(data)


def continuity(data):
    seen, history = set(), []
    samples = windows = 0
    for i, boot in enumerate(data['boots']):
        visit_tailor.session(boot, i, last=3, guard=lambda e: visit_display.pressure(e, 3))
        visit_display.edges(boot)
        counts = boot['rows']
        assert [int(e[4]) for e in rows(boot, 'edgecut', 'edges')] == [r['handles'] for r in counts]
        samples += len(counts)
        for gap in (1, 3):
            windows += 2*max(0, len(counts)-4*gap) + 3*max(0, len(boot['queues'])-4*gap)
        owner = visit_care.ledger(boot)
        assert dict(owner, process=list(owner['process'])) == boot['ownership']
        assert owner['closed'].count('accepted verified member dispose closed queueing retired') == (2 if i == 1 else 0)
        seen.add(owner['process'])
        if i < 3:
            assert check_machine.published(boot) and boot['pair']['sequence'] == i+1
            assert owner['closed'].count('start joined') == owner['closed'].count('opened shut') == 6
            if i:
                assert boot['previous'] == data['boots'][i-1]['pair']
        state = visit_community.history(boot)
        if i:
            assert state['start'] == history[-1]['saved']
        history.append(state)
        for cut in state.values():
            money(cut)  # Includes ordered per-actor ticket IDs, reserves, physical pack and bank balances.
            assert cut['shop'][5:8] == (7, 5, 13)
            assert len({b[1] for b in cut['bill']}) == len(cut['bill'])
    assert (len(seen), samples, windows) == (4, 27, 68)
    images = data['display']['images']
    assert [n for n, digest in images] == [43, 66, 66, 66] and images[-1] == images[-2]
    print(samples, 'sample pairs,', windows, 'clear windows, three matched writes and unchanged cold image')
    return history


def ledger(image, who):
    return [r for r in image['bill'] if r[0] == who]


def funded(image, item, raw):
    lot, = [r for r in image['lot'] if r[:2] == ('3', item)]
    payment, = [b for b in ledger(image, '3') if b[5] == raw]
    assert lot[2:6] == ('Craft', 'Server.Items.Tongs', '1', '5')
    assert lot[7:] == ('Practice', raw, '1', '5', payment[9], '0', '1', 'False')
    assert payment[2:9] == ('Practice', 'Settled', '6', raw, '1', '5', '0')
    assert int(payment[9]) < int(lot[6])
    return lot


def choice(event, state, smith, item, uses, stock):
    post, sold = rows(event, 'public')
    interest, = rows(event, 'choice')
    assert post[1:7] == ['3', 'posted', '3', item, str(uses), '6'] and post[9] == '6'
    assert sold[3:7] == post[3:7] and sold[9:] == post[9:]
    assert post[11:] == ['1' if smith == '4' else '0', 'True']
    assert interest[2:9] == [smith, item, post[10], post[7], '6', 'False', 'True']
    assert interest[9:17] == ['1000', str(stock), '13', 'True', post[11], str(smith == '5'), '0', 'True']
    assert int(post[7]) <= int(post[8]) <= int(interest[1])
    assert any(x[1:] == [smith, 'market', 'compare|WorkshopSupply'] for x in rows(event, 'intent'))
    assert tools(state['interested'])[item] == ('3', uses)
    assert not any(owner == smith for owner, _ in tools(state['interested']).values())
    assert state['interested']['shop'][4] == state['paid']['shop'][4] == stock
    sale, = [b for b in state['paid']['bill'] if b[1] == post[10]]
    buyer = '1' if smith == '4' else smith
    assert sale[0] == '3' and sale[2:9] == ('Sale', 'Settled', buyer, item, '1', '6', '0')
    assert tools(state['paid'])[item] == (buyer, uses)
    assert int(interest[1]) < int(sale[9]) <= int(sold[8])
    return post, sold, sale


def visitor(event, visit):
    post, sold, sale = choice(event, visit, '4', PLAYER, 28, 8)
    assert sold[1:3] == ['3', 'human-bought'] and sold[7] == post[7] and not rows(event, 'boundary')
    menu = rows(event, 'menu')
    assert [r[0] for r in menu] == ['entry', 'quote', 'reply'] and [r[9] for r in menu] == ['0', '0', '1']
    for r in menu:
        assert r[2:9] == ['1', '3', post[7], PLAYER, '28', '1', '6']
        assert r[10:] == ['3003', '973', '3001', '971', post[10], 'True', 'True']
    times = {row[0]: int(row[2]) for row in rows(event, 'cut')}
    entry, quote, reply = (int(r[1]) for r in menu)
    assert times['interested'] < entry <= quote < reply <= times['accept'] <= int(sale[9]) <= times['paid']
    age = int(sale[9])-int(post[7])
    assert 0 < age < 600_000_000
    assert visit['accept']['person'][2] == '100' and visit['paid']['person'][2] == '94'
    assert set(visit['paid']['bill']) - set(visit['accept']['bill']) == {sale}
    assert [visit[k]['shop'][8:12] for k in ['accept', 'paid', 'alone', 'target', 'saved']] == [
        (2, 1, 0, 0), (1, 1, 0, 1), (1, 1, 0, 1), (1, 1, 6, 1), (2, 1, 6, 1)]
    assert any(x[1:] == ['4', 'market', 'missed'] for x in rows(event, 'intent'))
    _, fallback, lesson = ledger(visit['saved'], '4')
    assert fallback[2:8] == ('Practice', 'Settled', '6', SHOP, '1', '13')
    assert times['paid'] < int(fallback[9]) <= times['disconnect'] < times['alone'] <= int(lesson[9])
    assert visit['disconnect']['shop'][4] == 7 and tools(visit['disconnect'])[SHOP] == ('4', 64)
    assert lesson[2:8] == ('Training', 'Settled', '6', '1073741888', '5', '25')
    assert tools(visit['saved'])[SHOP] == ('4', 63)
    assert not any(x[0] == '4' for x in visit['saved']['lot'])
    presence = {r[0]: r[4:7] for r in rows(event, 'visitor')}
    assert presence['paid'] == ['1', 'True', 'False'] and presence['disconnect'] == ['1', 'False', 'False']
    assert presence['alone'] == presence['saved'] == ['0', 'False', 'False']
    assert not rows(event, 'logout', 'visit')
    deposit, paid = ledger(visit['saved'], '3')[-2:]
    assert (deposit[2], deposit[7]) == ('Deposit', '6')
    raw, = [r for r in visit['target']['lot'] if r[1] == IRON]
    assert raw[:6] == ('3', IRON, 'Supply', 'Server.Items.IronIngot', '1', '5')
    made = funded(visit['saved'], NEW, IRON)
    assert raw[7:] == made[7:] and NEW not in inventory(visit['target'])
    last = max(int(t) for who, t in visit['saved']['start'] if who == '3')
    assert times['alone'] < int(deposit[9]) <= int(paid[9]) <= times['target'] < last < int(made[6])
    print('Player tongs', hex(int(PLAYER)), 'aged', age/1e7, 's, smith missed and paid shop', fallback[7])
    print('Replacement born', (int(made[6])-times['alone'])/1e7, 's after zero-client cut, banked', deposit[7])


def unattended(event, state):
    post, sold, sale = choice(event, state, '5', NEW, 26, 7)
    assert all(r[4:7] == ['0', 'False', 'True'] for r in rows(event, 'visitor'))
    assert sold[1:3] == ['5', 'settled'] and int(post[7])-int(sold[7]) == OFFSET
    assert shift(state['interested']) == state['mature']
    boundary, = rows(event, 'boundary')
    assert boundary[1:4] == ['5', NEW, sold[7]]
    assert int(sold[7])+600_000_000 <= int(boundary[4]) <= int(sale[9]) < int(boundary[5])
    _, receipt, lesson = ledger(state['saved'], '5')
    assert receipt[2:5] == ('Listing', 'Settled', '3') and receipt[5:] == sale[5:]
    assert lesson[2:8] == ('Training', 'Settled', '6', '1073741891', '5', '25')
    started, = [int(v) for who, v in state['saved']['start'] if who == '5']
    sample, = [v for v in state['saved']['lot'] if v[2] == 'Sample']
    assert int(receipt[9]) < int(lesson[9]) <= started < int(sample[6])
    assert sample[:6] == ('5', '1073741892', 'Sample', 'Server.Items.Leafblade', '1', '25')
    assert inventory(state['saved'])[sample[1]][3] == 'Leafblade'
    steps = [r for r in rows(event, 'turn') if r[1] == '5' and r[2:4] != r[4:6]]
    assert [r[0] for r in steps] == ['2', '3', '8', '9', '10'] and sold[0] == '5'
    print('Resident paid in', (int(sale[9])-int(post[7]))/1e7, 's wall,',
          (int(sale[9])-int(sold[7]))/1e7, 's prepared age, then used', NEW, '26 to 25')


def check(data):
    build(data)
    admission, visit, town, read = continuity(data)
    a, b, c = admission['saved'], visit['saved'], read['end']
    funded(a, BANK, '1073741872')
    funded(a, PLAYER, '1073741874')
    assert tools(a) == {BANK: ('3', 70), PLAYER: ('3', 28)}
    assert [inventory(cut)[KIT][-1] for cut in (admission['start'], a, b, c)] == ['44', '42', '41', '41']
    assert [cut['shop'][2:5] for cut in (admission['start'], a, b, c)] == [
        (2, 24, 8), (2, 22, 8), (2, 16, 7), (2, 11, 7)]
    visitor(data['boots'][1], visit)
    unattended(data['boots'][2], town)
    assert tools(c) == {BANK: ('3', 70), PLAYER: ('1', 28), SHOP: ('4', 63), NEW: ('5', 25)}
    assert c['shop'][8:12] == (1, 1, 6, 2)
    assert inventory(a)[BANK] == inventory(c)[BANK] and inventory(b)[NEW][0] == '3'
    assert inventory(a)[BANK][1] == next(r[10] for r in c['actor'] if r[1] == '3')
    # Follow the original paid raw birth. A later pile of coins reuses that number.
    assert inventory(c)[IRON][3] == 'Gold' and inventory(c)[IRON][4] == '6'
    for who in ('3', '4', '5'):
        before = ledger(shift(b), who)
        assert before == ledger(c, who)[:len(before)]
    assert money(c) == {'3': 990, '4': 962, '5': 969}
    assert sum(money(c).values()) + int(c['person'][2]) == 3100-7-13-13*5 == 3015
    assert (len(c['bill']), len(c['asset']), len(c['lot'])) == (14, 13, 3)
    print('Cold match, 14 ordered resident bills, 13 direct assets, three lots, 3015g including the player')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    zipped = (ROOT/'docs/living-world/evidence/lw349.json.gz').read_bytes()
    assert sha256(zipped).hexdigest() == 'd62418f2edca5062aa032f984a14fb769945bcfe669a39f72c188169eed36871'
    raw = gzip.decompress(zipped)
    assert sha256(raw).hexdigest() == 'e7541b00ecf23c84669b5ef775ed175edbfea65f088eee96668fb9ddd6430ba0'
    check(json.loads(raw))
